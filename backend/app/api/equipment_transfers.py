"""
Strict State-Machine Internal & External Lab Equipment Exchange API.

IMPORTANT DISTINCTION:
- The `SERVER` role in UserRole is a HUMAN USER ROLE (Lab Controller / Monitor).
  It is NOT the backend FastAPI server and NOT the database server.
- `SERVER` must NEVER approve, reject, accept, confirm handover/receipt, or bypass
  any equipment transfer approval stage.

WORKFLOWS:
1. INTERNAL LAB EXCHANGE (same department, e.g., AI & DS Lab 1 -> AI & DS Lab 2):
   Lab Instructor submits
     -> Requesting Dept HOD approves / rejects (reason required)
     -> APPROVED_FOR_HANDOVER (NO Principal approval, NO redundant 2nd HOD approval!)
     -> Handover & Receipt:
          * If ONE Lab Instructor manages both labs: single combined confirmation
            (`confirm-combined`) records BOTH handover & receipt atomically.
          * If SEPARATE Lab Instructors manage the labs: separate `confirm-handover`
            and `confirm-receipt` confirmations.
     -> COMPLETED (asset.lab_id updated atomically inside DB transaction)

2. EXTERNAL LAB EXCHANGE (different departments within SMVITM, e.g., AI & DS -> CSE):
   AI & DS Lab Instructor submits
     -> Requesting Dept HOD (AI & DS) approves / rejects
     -> Receiving Dept HOD (CSE) approves / rejects
     -> Principal (MANDATORY) approves / rejects
     -> Receiving Lab Instructor (CSE) accepts / rejects
     -> Handover & Receipt (`confirm-handover` + `confirm-receipt`)
     -> COMPLETED (asset.lab_id / department updated atomically inside DB transaction)
"""
import uuid
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import desc, text
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.permissions import get_current_user
from app.models.models import (
    Asset,
    AssetStatus,
    Department,
    InventoryHistory,
    LabEquipmentTransfer,
    LabEquipmentTransferHistory,
    Laboratory,
    User,
    UserRole,
)
from app.services.audit_service import log_audit
from app.services.notification_service import create_notification

router = APIRouter(prefix="/equipment-transfers", tags=["Internal & External Lab Transfers"])

ACTIVE_STATUSES = {
    "PENDING_REQUESTING_HOD_APPROVAL",
    "PENDING_RECEIVING_HOD_APPROVAL",
    "PENDING_PRINCIPAL_APPROVAL",
    "PENDING_RECEIVER_ACCEPTANCE",
    "APPROVED_FOR_HANDOVER",
    "PENDING_SENDER_CONFIRMATION",
    "PENDING_RECEIVER_CONFIRMATION",
    "ACTIVE_BORROWING",
    "RETURN_REQUESTED",
    "PENDING_RETURN_HANDOVER",
    "PENDING_RETURN_RECEIPT",
}

TERMINAL_STATUSES = {
    "REJECTED_BY_REQUESTING_HOD",
    "REJECTED_BY_RECEIVING_HOD",
    "REJECTED_BY_PRINCIPAL",
    "REJECTED_BY_RECEIVER",
    "COMPLETED",
    "CANCELLED",
}


class TransferCreatePayload(BaseModel):
    transfer_type: str  # INTERNAL | EXTERNAL
    asset_id: int
    source_lab_id: int
    destination_department_id: int
    destination_lab_id: int
    reason: str = Field(..., min_length=3)
    remarks: Optional[str] = None
    receiving_instructor_id: Optional[int] = None
    exchange_type: str = "PERMANENT_TRANSFER"  # PERMANENT_TRANSFER | TEMPORARY_BORROWING
    expected_return_date: Optional[str] = None  # ISO date YYYY-MM-DD (required for TEMPORARY_BORROWING)


class DecisionPayload(BaseModel):
    decision: str  # approve/accept | reject
    reason: Optional[str] = None
    require_principal: Optional[bool] = None  # Either HOD can mark True on EXTERNAL; cannot downgrade once True
    complete_now: Optional[bool] = False  # Instructor can approve & store transfer directly in inventory


class ReturnReceiptPayload(BaseModel):
    condition: str = "Working"
    remarks: Optional[str] = None


def _get_user_lab_ids(db: Session, user_id: int) -> set:
    rows = db.execute(
        text("SELECT lab_id FROM user_lab_access WHERE user_id = :uid"),
        {"uid": user_id},
    ).fetchall()
    return {r[0] for r in rows}


def _instructor_manages_both_labs(db: Session, tr: LabEquipmentTransfer, user_id: Optional[int] = None) -> bool:
    """
    Returns True for INTERNAL transfers when a single Lab Instructor manages BOTH
    source and destination laboratories (or when requester == assigned receiving instructor).
    Never returns True for EXTERNAL cross-department transfers.
    """
    if tr.transfer_type != "INTERNAL":
        return False
    check_uid = user_id or tr.requested_by_id
    if not check_uid:
        return False
    if tr.receiving_instructor_id and tr.receiving_instructor_id != tr.requested_by_id:
        return False
    lab_ids = _get_user_lab_ids(db, check_uid)
    return tr.source_lab_id in lab_ids and tr.destination_lab_id in lab_ids


def _log_hist(
    db: Session,
    tr: LabEquipmentTransfer,
    user: User,
    action: str,
    from_st: Optional[str],
    to_st: str,
    remarks: Optional[str] = None,
):
    db.add(
        LabEquipmentTransferHistory(
            transfer_id=tr.id,
            actor_id=user.id,
            actor_role=user.role.value,
            action=action,
            from_status=from_st,
            to_status=to_st,
            remarks=remarks,
            created_at=datetime.utcnow(),
        )
    )


def _compute_stage_and_approver(db: Session, tr: LabEquipmentTransfer) -> tuple[str, str]:
    src_dept = tr.source_department.code if tr.source_department else f"Dept {tr.source_department_id}"
    dst_dept = tr.destination_department.code if tr.destination_department else f"Dept {tr.destination_department_id}"
    st = tr.status
    if st == "PENDING_REQUESTING_HOD_APPROVAL":
        return (
            f"Awaiting {src_dept} HOD Approval",
            f"{src_dept} HOD",
        )
    if st == "PENDING_RECEIVING_HOD_APPROVAL":
        return (
            f"Awaiting {dst_dept} HOD Approval",
            f"{dst_dept} HOD",
        )
    if st == "PENDING_PRINCIPAL_APPROVAL":
        return ("Awaiting Principal Final Approval", "Principal (SMVITM)")
    if st == "PENDING_RECEIVER_ACCEPTANCE":
        target = tr.receiving_instructor.full_name if tr.receiving_instructor else f"{dst_dept} / Assigned Lab Instructor"
        if tr.transfer_type == "EXTERNAL" and tr.principal_id:
            return ("Approved by Principal — Awaiting Lab Instructor Approval & Storage", target)
        return ("Awaiting Lab Instructor Approval & Storage", target)
    if st in ("APPROVED_FOR_HANDOVER", "PENDING_SENDER_CONFIRMATION", "PENDING_RECEIVER_CONFIRMATION"):
        if tr.transfer_type == "INTERNAL" and _instructor_manages_both_labs(db, tr):
            name = tr.requested_by.full_name if tr.requested_by else "Lab Instructor"
            return (
                "Approved — Ready for Combined Handover & Receipt",
                f"{name} (Manages Both Labs)",
            )
        if st == "PENDING_SENDER_CONFIRMATION":
            return ("Awaiting Sender Handover Confirmation", tr.requested_by.full_name if tr.requested_by else f"{src_dept} Lab Instructor")
        if st == "PENDING_RECEIVER_CONFIRMATION":
            return ("Awaiting Receiver Receipt Confirmation", tr.receiving_instructor.full_name if tr.receiving_instructor else f"{dst_dept} Lab Instructor")
        return ("Approved — Ready for Physical Handover & Receipt", "Sending & Receiving Lab Instructors")
    if st == "COMPLETED":
        return ("Completed — Inventory Updated", "None (Closed)")
    if st == "ACTIVE_BORROWING":
        is_overdue = bool(tr.expected_return_date and tr.expected_return_date < datetime.utcnow())
        if is_overdue:
            return ("OVERDUE — Temporary Borrowing Past Return Date", f"{src_dept} & {dst_dept} Lab Instructors / HODs")
        return ("Active Temporary Borrowing", f"{dst_dept} Lab Instructor (Return due)")
    if st == "RETURN_REQUESTED":
        return ("Return Requested — Awaiting Return Handover", f"{dst_dept} Lab Instructor")
    if st == "PENDING_RETURN_RECEIPT":
        return ("Return Handed Over — Awaiting Condition Check & Receipt", f"{src_dept} Lab Instructor")
    if st == "CANCELLED":
        return ("Cancelled", "None (Closed)")
    if st.startswith("REJECTED_"):
        return (st.replace("_", " ").title(), "None (Rejected)")
    return (st, "—")


def _serialize(db: Session, tr: LabEquipmentTransfer) -> dict:
    hist = sorted(tr.history or [], key=lambda h: h.created_at or datetime.min)
    current_stage, pending_approver = _compute_stage_and_approver(db, tr)
    single_inst = _instructor_manages_both_labs(db, tr)
    is_overdue = bool(
        tr.exchange_type == "TEMPORARY_BORROWING"
        and tr.status in ("ACTIVE_BORROWING", "RETURN_REQUESTED", "PENDING_RETURN_RECEIPT")
        and tr.expected_return_date
        and tr.expected_return_date < datetime.utcnow()
    )
    return {
        "id": tr.id,
        "transfer_code": tr.transfer_code,
        "transfer_type": tr.transfer_type,
        "exchange_type": tr.exchange_type or "PERMANENT_TRANSFER",
        "expected_return_date": tr.expected_return_date.isoformat() if tr.expected_return_date else None,
        "is_overdue": is_overdue,
        "display_status": "OVERDUE" if (is_overdue and tr.status == "ACTIVE_BORROWING") else tr.status,
        "requires_principal_approval": bool(tr.requires_principal_approval),
        "principal_req_source": tr.principal_req_source,
        "principal_req_set_by_name": tr.principal_req_set_by.full_name if tr.principal_req_set_by else None,
        "principal_req_set_at": tr.principal_req_set_at.isoformat() if tr.principal_req_set_at else None,
        "original_owner_department_id": tr.original_owner_department_id,
        "original_owner_lab_id": tr.original_owner_lab_id,
        "borrowing_department_id": tr.borrowing_department_id,
        "return_requested_by_name": tr.return_requested_by.full_name if tr.return_requested_by else None,
        "return_requested_at": tr.return_requested_at.isoformat() if tr.return_requested_at else None,
        "return_handover_by_name": tr.return_handover_by.full_name if tr.return_handover_by else None,
        "return_handover_at": tr.return_handover_at.isoformat() if tr.return_handover_at else None,
        "return_receipt_by_name": tr.return_receipt_by.full_name if tr.return_receipt_by else None,
        "return_receipt_at": tr.return_receipt_at.isoformat() if tr.return_receipt_at else None,
        "return_condition": tr.return_condition,
        "return_remarks": tr.return_remarks,
        "returned_at": tr.returned_at.isoformat() if tr.returned_at else None,
        "remarks": tr.remarks,
        "asset_id": tr.asset_id,
        "equipment_name": tr.equipment_name,
        "equipment_code": tr.equipment_code,
        "qr_code": tr.asset.qr_code if tr.asset else tr.equipment_code,
        "source_department_id": tr.source_department_id,
        "source_department_name": tr.source_department.name if tr.source_department else f"Dept {tr.source_department_id}",
        "source_lab_id": tr.source_lab_id,
        "source_lab_name": tr.source_lab.name if tr.source_lab else f"Lab {tr.source_lab_id}",
        "destination_department_id": tr.destination_department_id,
        "destination_department_name": tr.destination_department.name if tr.destination_department else f"Dept {tr.destination_department_id}",
        "destination_lab_id": tr.destination_lab_id,
        "destination_lab_name": tr.destination_lab.name if tr.destination_lab else f"Lab {tr.destination_lab_id}",
        "requested_by_id": tr.requested_by_id,
        "requested_by_name": tr.requested_by.full_name if tr.requested_by else "User",
        "reason": tr.reason,
        "status": tr.status,
        "current_stage": current_stage,
        "pending_approver": pending_approver,
        "single_instructor_mode": single_inst,
        "requesting_hod_name": tr.requesting_hod.full_name if tr.requesting_hod else None,
        "receiving_instructor_id": tr.receiving_instructor_id,
        "receiving_instructor_name": tr.receiving_instructor.full_name if tr.receiving_instructor else None,
        "receiving_hod_name": tr.receiving_hod.full_name if tr.receiving_hod else None,
        "principal_name": tr.principal.full_name if tr.principal else None,
        "rejection_reason": tr.rejection_reason,
        "sender_confirmed_by_name": tr.sender_confirmed_by.full_name if tr.sender_confirmed_by else None,
        "sender_confirmed_at": tr.sender_confirmed_at.isoformat() if tr.sender_confirmed_at else None,
        "receiver_confirmed_by_name": tr.receiver_confirmed_by.full_name if tr.receiver_confirmed_by else None,
        "receiver_confirmed_at": tr.receiver_confirmed_at.isoformat() if tr.receiver_confirmed_at else None,
        "completed_at": tr.completed_at.isoformat() if tr.completed_at else None,
        "created_at": tr.created_at.isoformat() if tr.created_at else None,
        "history": [
            {
                "id": h.id,
                "actor_name": h.actor.full_name if h.actor else "System",
                "actor_role": h.actor_role,
                "action": h.action,
                "from_status": h.from_status,
                "to_status": h.to_status,
                "remarks": h.remarks,
                "created_at": h.created_at.isoformat() if h.created_at else None,
            }
            for h in hist
        ],
    }


def _complete_transfer_atomically(db: Session, tr: LabEquipmentTransfer, actor: User, combined: bool = False):
    """Updates asset laboratory/department inside the same DB transaction ONLY after all approvals + confirmations."""
    if not (tr.sender_confirmed_at and tr.receiver_confirmed_at):
        return
    if tr.transfer_type == "EXTERNAL" and tr.requires_principal_approval and not tr.principal_id:
        raise HTTPException(status_code=400, detail="External transfer requires Principal approval before completion.")

    asset = db.query(Asset).filter(Asset.id == tr.asset_id).first()
    if not asset:
        raise HTTPException(status_code=404, detail="Linked equipment asset not found.")

    old_lab = asset.lab_id
    asset.lab_id = tr.destination_lab_id
    prev_st = tr.status

    if tr.transfer_type == "EXTERNAL" and tr.exchange_type == "TEMPORARY_BORROWING":
        # Temporary borrowing: move physical location only, preserve original ownership!
        asset.location_status = "Borrowed (External)"
        if not tr.original_owner_department_id:
            tr.original_owner_department_id = tr.source_department_id
        if not tr.original_owner_lab_id:
            tr.original_owner_lab_id = tr.source_lab_id
        tr.borrowing_department_id = tr.destination_department_id
        tr.status = "ACTIVE_BORROWING"
        mode_note = "Temporary borrowing handover & receipt confirmed. Original ownership preserved."
        _log_hist(db, tr, actor, "Temporary Borrowing Active (Physical Location Updated)", prev_st, "ACTIVE_BORROWING", mode_note)
        db.add(
            InventoryHistory(
                asset_id=asset.id,
                user_id=actor.id,
                action=f"EXTERNAL Borrowing Active ({tr.transfer_code})",
                previous_status=f"Lab {old_lab}",
                new_status=f"Borrowed -> Lab {tr.destination_lab_id}",
                reason=f"{tr.reason} | {mode_note}",
            )
        )
        log_audit(db, "EQUIPMENT_BORROWING_ACTIVE", "LabEquipmentTransfer", str(tr.id), actor, f"{tr.transfer_code}: Lab {old_lab} -> Lab {tr.destination_lab_id} (temporary)")
        create_notification(
            db,
            title=f"Temporary Borrowing Active: {tr.transfer_code}",
            message=f"'{tr.equipment_name}' is now borrowed at {tr.destination_lab.name if tr.destination_lab else 'destination lab'}.",
            user_id=tr.requested_by_id,
            link="/transfers",
            send_email=False,
        )
        return

    # Permanent transfer (or INTERNAL exchange)
    asset.location_status = "In Lab"
    tr.status = "COMPLETED"
    tr.completed_at = datetime.utcnow()

    mode_note = (
        "Combined handover & receipt confirmed by single authorized Lab Instructor managing both laboratories."
        if combined
        else "Both sender handover and receiver receipt confirmed."
    )
    db.add(
        InventoryHistory(
            asset_id=asset.id,
            user_id=actor.id,
            action=f"{tr.transfer_type} Lab Transfer Completed ({tr.transfer_code})",
            previous_status=f"Lab {old_lab}",
            new_status=f"Lab {tr.destination_lab_id}",
            reason=f"{tr.reason} | {mode_note}",
        )
    )
    _log_hist(db, tr, actor, "Transfer Completed & Inventory Updated", prev_st, "COMPLETED", mode_note)
    log_audit(
        db,
        "EQUIPMENT_TRANSFER_COMPLETED",
        "LabEquipmentTransfer",
        str(tr.id),
        actor,
        f"{tr.transfer_code}: Lab {old_lab} -> Lab {tr.destination_lab_id} ({mode_note})",
    )

    for uid in {tr.requested_by_id, tr.receiving_instructor_id}:
        if uid:
            create_notification(
                db,
                title=f"Transfer Completed: {tr.transfer_code}",
                message=f"'{tr.equipment_name}' ({tr.equipment_code}) moved to {tr.destination_lab.name if tr.destination_lab else 'destination lab'}.",
                user_id=uid,
                link="/transfers",
                send_email=False,
            )
    create_notification(
        db,
        title=f"Transfer Completed: {tr.transfer_code}",
        message=f"'{tr.equipment_name}' transfer completed.",
        role=UserRole.HOD,
        link="/transfers",
        send_email=False,
    )
    if tr.transfer_type == "EXTERNAL":
        create_notification(
            db,
            title=f"External Transfer Completed: {tr.transfer_code}",
            message=f"'{tr.equipment_name}' transfer completed.",
            role=UserRole.PRINCIPAL,
            link="/transfers",
            send_email=False,
        )


def _deny_server_role(user: User):
    if user.role == UserRole.SERVER:
        raise HTTPException(
            status_code=403,
            detail="Access denied: SERVER is a human monitoring role and cannot initiate, approve, reject, or confirm equipment transfers.",
        )


@router.get("/meta")
def get_transfer_meta(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Returns real departments, laboratories, eligible active equipment, and Lab Instructors with their assigned lab IDs."""
    depts = db.query(Department).all()
    labs = db.query(Laboratory).filter(Laboratory.is_active == True).all()
    instructors = db.query(User).filter(User.role == UserRole.LAB_INSTRUCTOR, User.is_active == True).all()

    busy_asset_ids = {
        r[0]
        for r in db.query(LabEquipmentTransfer.asset_id)
        .filter(LabEquipmentTransfer.status.in_(list(ACTIVE_STATUSES)))
        .all()
    }
    assets = (
        db.query(Asset)
        .filter(
            Asset.is_active == True,
            Asset.status.notin_([AssetStatus.RETIRED, AssetStatus.DAMAGED]),
        )
        .order_by(Asset.name)
        .limit(300)
        .all()
    )

    return {
        "departments": [{"id": d.id, "name": d.name, "code": d.code} for d in depts],
        "labs": [{"id": l.id, "name": l.name, "code": l.code, "department_id": l.department_id} for l in labs],
        "instructors": [
            {
                "id": u.id,
                "full_name": u.full_name,
                "email": u.email,
                "department_id": u.department_id,
                "assigned_lab_ids": sorted(list(_get_user_lab_ids(db, u.id))),
            }
            for u in instructors
        ],
        "current_user_lab_ids": sorted(list(_get_user_lab_ids(db, current_user.id))),
        "assets": [
            {
                "id": a.id,
                "asset_id": a.asset_id,
                "name": a.name,
                "lab_id": a.lab_id,
                "condition": a.condition or a.status.value,
                "qr_code": a.qr_code or a.asset_id,
                "eligible": a.id not in busy_asset_ids,
            }
            for a in assets
        ],
    }


@router.get("")
def list_transfers(
    transfer_type: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    q = db.query(LabEquipmentTransfer)
    if transfer_type in ("INTERNAL", "EXTERNAL"):
        q = q.filter(LabEquipmentTransfer.transfer_type == transfer_type)
    if current_user.role == UserRole.PRINCIPAL:
        q = q.filter(
            LabEquipmentTransfer.transfer_type == "EXTERNAL",
            LabEquipmentTransfer.requires_principal_approval == True,
        )
    elif current_user.role == UserRole.EXTERNAL_HOD:
        q = q.filter(LabEquipmentTransfer.transfer_type == "EXTERNAL")
    rows = q.order_by(desc(LabEquipmentTransfer.created_at)).all()
    return [_serialize(db, r) for r in rows]


@router.get("/{transfer_id}")
def get_transfer_detail(
    transfer_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    tr = db.query(LabEquipmentTransfer).filter(LabEquipmentTransfer.id == transfer_id).first()
    if not tr:
        raise HTTPException(status_code=404, detail="Transfer not found.")
    if current_user.role == UserRole.PRINCIPAL and tr.transfer_type == "INTERNAL":
        raise HTTPException(status_code=403, detail="Principal approval does not apply to internal transfers.")
    return _serialize(db, tr)


@router.post("")
def create_transfer(
    payload: TransferCreatePayload,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    _deny_server_role(current_user)
    if current_user.role not in (UserRole.LAB_INSTRUCTOR, UserRole.HOD, UserRole.ADMIN):
        raise HTTPException(status_code=403, detail="Only a Lab Instructor can initiate a lab equipment transfer request.")

    t_type = payload.transfer_type.strip().upper()
    if t_type not in ("INTERNAL", "EXTERNAL"):
        raise HTTPException(status_code=400, detail="transfer_type must be INTERNAL or EXTERNAL.")

    asset = db.query(Asset).filter(Asset.id == payload.asset_id, Asset.is_active == True).first()
    if not asset:
        raise HTTPException(status_code=404, detail="Selected equipment not found or inactive.")
    if asset.lab_id != payload.source_lab_id:
        raise HTTPException(status_code=400, detail="Equipment does not belong to the selected source laboratory.")
    if asset.status in (AssetStatus.RETIRED, AssetStatus.DAMAGED):
        raise HTTPException(status_code=400, detail="Retired or damaged equipment cannot be transferred.")

    conflict = (
        db.query(LabEquipmentTransfer)
        .filter(
            LabEquipmentTransfer.asset_id == asset.id,
            LabEquipmentTransfer.status.in_(list(ACTIVE_STATUSES)),
        )
        .first()
    )
    if conflict:
        raise HTTPException(status_code=400, detail=f"Equipment already has an active transfer ({conflict.transfer_code}).")

    src_lab = db.query(Laboratory).filter(Laboratory.id == payload.source_lab_id).first()
    dst_lab = db.query(Laboratory).filter(Laboratory.id == payload.destination_lab_id).first()
    if not src_lab or not dst_lab:
        raise HTTPException(status_code=404, detail="Source or destination laboratory not found.")
    if src_lab.id == dst_lab.id:
        raise HTTPException(status_code=400, detail="Source and destination laboratories must be different.")

    if t_type == "INTERNAL" and src_lab.department_id != dst_lab.department_id:
        raise HTTPException(status_code=400, detail="Internal Lab Exchange must stay within the same department.")
    if t_type == "EXTERNAL" and (
        src_lab.department_id == payload.destination_department_id
        or dst_lab.department_id != payload.destination_department_id
    ):
        raise HTTPException(status_code=400, detail="External Lab Exchange must target a laboratory in a different department.")

    # Auto-assign receiving_instructor_id if same instructor manages both labs in INTERNAL mode
    recv_inst_id = payload.receiving_instructor_id
    if t_type == "INTERNAL" and not recv_inst_id and current_user.role == UserRole.LAB_INSTRUCTOR:
        my_labs = _get_user_lab_ids(db, current_user.id)
        if src_lab.id in my_labs and dst_lab.id in my_labs:
            recv_inst_id = current_user.id

    ex_type = (payload.exchange_type or "PERMANENT_TRANSFER").strip().upper()
    if ex_type not in ("PERMANENT_TRANSFER", "TEMPORARY_BORROWING"):
        raise HTTPException(status_code=400, detail="exchange_type must be PERMANENT_TRANSFER or TEMPORARY_BORROWING.")

    return_dt = None
    if t_type == "EXTERNAL" and ex_type == "TEMPORARY_BORROWING":
        if not (payload.expected_return_date or "").strip():
            raise HTTPException(status_code=400, detail="Expected return date is required for Temporary Borrowing.")
        try:
            return_dt = datetime.fromisoformat(payload.expected_return_date.strip()[:10])
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid expected_return_date format. Use YYYY-MM-DD.")

    prefix = "INT" if t_type == "INTERNAL" else "EXT"
    code = f"{prefix}-{datetime.utcnow().strftime('%Y%m%d')}-{uuid.uuid4().hex[:4].upper()}"

    tr = LabEquipmentTransfer(
        transfer_code=code,
        transfer_type=t_type,
        exchange_type=ex_type if t_type == "EXTERNAL" else "PERMANENT_TRANSFER",
        expected_return_date=return_dt,
        requires_principal_approval=(t_type == "EXTERNAL"),
        principal_req_source="Required for cross-department transfer" if t_type == "EXTERNAL" else "Not applicable (Internal)",
        original_owner_department_id=src_lab.department_id if t_type == "EXTERNAL" else None,
        original_owner_lab_id=src_lab.id if t_type == "EXTERNAL" else None,
        asset_id=asset.id,
        equipment_name=asset.name,
        equipment_code=asset.asset_id,
        source_department_id=src_lab.department_id,
        source_lab_id=src_lab.id,
        destination_department_id=payload.destination_department_id,
        destination_lab_id=dst_lab.id,
        requested_by_id=current_user.id,
        receiving_instructor_id=recv_inst_id,
        reason=payload.reason.strip(),
        remarks=(payload.remarks or "").strip() or None,
        status="PENDING_REQUESTING_HOD_APPROVAL",
    )
    db.add(tr)
    db.flush()
    _log_hist(db, tr, current_user, f"{t_type} Transfer Requested", None, "PENDING_REQUESTING_HOD_APPROVAL", payload.reason.strip())
    db.commit()
    db.refresh(tr)

    create_notification(
        db,
        title=f"New {t_type.title()} Transfer: {code}",
        message=f"{current_user.full_name} requested transferring '{asset.name}' ({asset.asset_id}) to {dst_lab.name}.",
        role=UserRole.HOD,
        link="/transfers",
        send_email=False,
    )
    log_audit(db, "EQUIPMENT_TRANSFER_CREATED", "LabEquipmentTransfer", str(tr.id), current_user, f"{code} ({t_type}) for {asset.asset_id}")
    return _serialize(db, tr)


@router.post("/{transfer_id}/requesting-hod")
def requesting_hod_decision(
    transfer_id: int,
    payload: DecisionPayload,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    _deny_server_role(current_user)
    if current_user.role != UserRole.HOD:
        raise HTTPException(status_code=403, detail="Only the requesting department HOD can approve or reject this stage.")
    tr = db.query(LabEquipmentTransfer).filter(LabEquipmentTransfer.id == transfer_id).first()
    if not tr:
        raise HTTPException(status_code=404, detail="Transfer not found.")
    if current_user.department_id is not None and current_user.department_id != tr.source_department_id:
        raise HTTPException(status_code=403, detail="Only the source department HOD can approve this stage.")
    if current_user.id == tr.requested_by_id:
        raise HTTPException(status_code=403, detail="You cannot approve your own request.")
    if tr.status != "PENDING_REQUESTING_HOD_APPROVAL":
        raise HTTPException(status_code=400, detail=f"Invalid stage: current status is {tr.status}.")

    dec = payload.decision.strip().lower()
    tr.requesting_hod_id = current_user.id
    if dec == "reject":
        if not (payload.reason or "").strip():
            raise HTTPException(status_code=400, detail="Rejection reason is required.")
        tr.rejection_reason = payload.reason.strip()
        tr.status = "REJECTED_BY_REQUESTING_HOD"
        _log_hist(db, tr, current_user, "Rejected by Department HOD", "PENDING_REQUESTING_HOD_APPROVAL", tr.status, tr.rejection_reason)
        create_notification(
            db,
            title=f"Transfer Rejected: {tr.transfer_code}",
            message=f"Department HOD rejected: {tr.rejection_reason}",
            user_id=tr.requested_by_id,
            link="/transfers",
            send_email=False,
        )
    elif dec in ("approve", "accept"):
        # If EXTERNAL and Requesting HOD marks Principal approval required, lock it on!
        if tr.transfer_type == "EXTERNAL" and payload.require_principal is True and not tr.requires_principal_approval:
            tr.requires_principal_approval = True
            tr.principal_req_source = "Marked Required by Requesting HOD"
            tr.principal_req_set_by_id = current_user.id
            tr.principal_req_set_at = datetime.utcnow()
        elif tr.transfer_type == "EXTERNAL" and payload.require_principal is False and tr.requires_principal_approval:
            raise HTTPException(status_code=400, detail="Principal approval is already marked required and cannot be removed.")

        # INTERNAL goes directly to APPROVED_FOR_HANDOVER (no redundant 2nd HOD, no Principal!)
        # EXTERNAL goes to PENDING_RECEIVING_HOD_APPROVAL
        next_st = "APPROVED_FOR_HANDOVER" if tr.transfer_type == "INTERNAL" else "PENDING_RECEIVING_HOD_APPROVAL"
        tr.status = next_st
        label = "Approved by Department HOD — Ready for Handover" if tr.transfer_type == "INTERNAL" else "Approved by Requesting Dept HOD"
        _log_hist(db, tr, current_user, label, "PENDING_REQUESTING_HOD_APPROVAL", next_st, payload.reason)
        if next_st == "APPROVED_FOR_HANDOVER":
            create_notification(
                db,
                title=f"Internal Transfer Approved: {tr.transfer_code}",
                message=f"HOD approved '{tr.equipment_name}'. Confirm physical handover & receipt to complete.",
                user_id=tr.requested_by_id,
                link="/transfers",
                send_email=False,
            )
        else:
            for notify_role in (UserRole.HOD, UserRole.EXTERNAL_HOD):
                create_notification(
                    db,
                    title=f"External / Other Dept HOD Approval Needed: {tr.transfer_code}",
                    message=f"Source HOD approved '{tr.equipment_name}' transfer to {tr.destination_lab.name if tr.destination_lab else 'destination lab'}. Please review on your dashboard.",
                    role=notify_role,
                    link="/transfers",
                    send_email=False,
                )
    else:
        raise HTTPException(status_code=400, detail="Decision must be approve or reject.")

    db.commit()
    db.refresh(tr)
    return _serialize(db, tr)


@router.post("/{transfer_id}/receiving-hod")
def receiving_hod_decision(
    transfer_id: int,
    payload: DecisionPayload,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    _deny_server_role(current_user)
    if current_user.role not in (UserRole.HOD, UserRole.EXTERNAL_HOD):
        raise HTTPException(status_code=403, detail="Only the receiving / external department HOD can approve or reject this stage.")
    tr = db.query(LabEquipmentTransfer).filter(LabEquipmentTransfer.id == transfer_id).first()
    if not tr:
        raise HTTPException(status_code=404, detail="Transfer not found.")
    if tr.transfer_type == "INTERNAL":
        raise HTTPException(status_code=400, detail="Internal transfers require only one department HOD approval.")
    if (
        current_user.role == UserRole.HOD
        and current_user.department_id is not None
        and current_user.department_id != tr.destination_department_id
    ):
        raise HTTPException(status_code=403, detail="Only the destination department HOD or External HOD can approve this stage.")
    if tr.status != "PENDING_RECEIVING_HOD_APPROVAL":
        raise HTTPException(status_code=400, detail=f"Invalid stage: current status is {tr.status}.")

    dec = payload.decision.strip().lower()
    tr.receiving_hod_id = current_user.id
    if dec == "reject":
        if not (payload.reason or "").strip():
            raise HTTPException(status_code=400, detail="Rejection reason is required.")
        tr.rejection_reason = payload.reason.strip()
        tr.status = "REJECTED_BY_RECEIVING_HOD"
        _log_hist(db, tr, current_user, "Rejected by Receiving Dept HOD", "PENDING_RECEIVING_HOD_APPROVAL", tr.status, tr.rejection_reason)
        create_notification(
            db,
            title=f"External Transfer Rejected: {tr.transfer_code}",
            message=f"Receiving HOD rejected: {tr.rejection_reason}",
            user_id=tr.requested_by_id,
            link="/transfers",
            send_email=False,
        )
    elif dec in ("approve", "accept"):
        # Configurable Principal Approval for EXTERNAL:
        # Either HOD can mark require_principal=True. Once required, it cannot be downgraded to False!
        if payload.require_principal is True and not tr.requires_principal_approval:
            tr.requires_principal_approval = True
            tr.principal_req_source = "Marked Required by Receiving HOD"
            tr.principal_req_set_by_id = current_user.id
            tr.principal_req_set_at = datetime.utcnow()
        elif payload.require_principal is False and tr.requires_principal_approval:
            raise HTTPException(status_code=400, detail="Principal approval is already marked required and cannot be removed.")

        if tr.requires_principal_approval:
            tr.status = "PENDING_PRINCIPAL_APPROVAL"
            _log_hist(db, tr, current_user, "Approved by Receiving Dept HOD (Forwarded to Principal)", "PENDING_RECEIVING_HOD_APPROVAL", tr.status, payload.reason)
            create_notification(
                db,
                title=f"Principal Approval Needed: {tr.transfer_code}",
                message=f"External transfer of '{tr.equipment_name}' requires Principal approval.",
                role=UserRole.PRINCIPAL,
                link="/transfers",
                send_email=False,
            )
        else:
            tr.status = "PENDING_RECEIVER_ACCEPTANCE"
            _log_hist(db, tr, current_user, "Approved by Receiving Dept HOD (Principal Not Required)", "PENDING_RECEIVING_HOD_APPROVAL", tr.status, payload.reason)
            create_notification(
                db,
                title=f"External Exchange Approved by Both HODs: {tr.transfer_code}",
                message=f"Receiving Lab Instructor acceptance needed for '{tr.equipment_name}' (Principal approval not required).",
                role=UserRole.LAB_INSTRUCTOR,
                link="/transfers",
                send_email=False,
            )
    else:
        raise HTTPException(status_code=400, detail="Decision must be approve or reject.")

    db.commit()
    db.refresh(tr)
    return _serialize(db, tr)


@router.post("/{transfer_id}/principal")
def principal_decision(
    transfer_id: int,
    payload: DecisionPayload,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    _deny_server_role(current_user)
    if current_user.role != UserRole.PRINCIPAL:
        raise HTTPException(status_code=403, detail="Only the Principal can approve or reject external transfers.")
    tr = db.query(LabEquipmentTransfer).filter(LabEquipmentTransfer.id == transfer_id).first()
    if not tr:
        raise HTTPException(status_code=404, detail="Transfer not found.")
    if tr.transfer_type == "INTERNAL":
        raise HTTPException(status_code=400, detail="Principal approval is NOT required for Internal Lab Exchange.")
    if tr.status != "PENDING_PRINCIPAL_APPROVAL":
        raise HTTPException(status_code=400, detail=f"Invalid stage: current status is {tr.status}.")

    dec = payload.decision.strip().lower()
    tr.principal_id = current_user.id
    if dec == "reject":
        if not (payload.reason or "").strip():
            raise HTTPException(status_code=400, detail="Rejection reason is required.")
        tr.rejection_reason = payload.reason.strip()
        tr.status = "REJECTED_BY_PRINCIPAL"
        _log_hist(db, tr, current_user, "Rejected by Principal", "PENDING_PRINCIPAL_APPROVAL", tr.status, tr.rejection_reason)
        create_notification(
            db,
            title=f"External Transfer Rejected: {tr.transfer_code}",
            message=f"Principal rejected: {tr.rejection_reason}",
            user_id=tr.requested_by_id,
            link="/transfers",
            send_email=False,
        )
    elif dec in ("approve", "accept"):
        tr.status = "PENDING_RECEIVER_ACCEPTANCE"
        _log_hist(
            db,
            tr,
            current_user,
            "Approved by Principal — Sent Directly to Lab Instructor Dashboard",
            "PENDING_PRINCIPAL_APPROVAL",
            tr.status,
            payload.reason or "Approved by Principal. Sent directly to Lab Instructor for final acceptance and storage.",
        )
        # Notify Lab Instructor directly that Principal approved
        if tr.receiving_instructor_id:
            create_notification(
                db,
                title=f"Approved by Principal: {tr.transfer_code}",
                message=f"Principal approved '{tr.equipment_name}' exchange. Please approve & store the data.",
                user_id=tr.receiving_instructor_id,
                link="/transfers",
                send_email=False,
            )
        else:
            create_notification(
                db,
                title=f"Approved by Principal: {tr.transfer_code}",
                message=f"Principal approved '{tr.equipment_name}' exchange. Please approve & store the data.",
                role=UserRole.LAB_INSTRUCTOR,
                link="/transfers",
                send_email=False,
            )
        # Also inform Source HOD for visibility (no middle approval needed)
        src_hods = (
            db.query(User)
            .filter(User.role == UserRole.HOD, User.department_id == tr.source_department_id, User.is_active == True)
            .all()
        )
        for sh in src_hods:
            create_notification(
                db,
                title=f"Approved by Principal (FYI): {tr.transfer_code}",
                message=f"Principal approved '{tr.equipment_name}' exchange and sent it directly to the Lab Instructor dashboard.",
                user_id=sh.id,
                link="/transfers",
                send_email=False,
            )
    else:
        raise HTTPException(status_code=400, detail="Decision must be approve or reject.")

    db.commit()
    db.refresh(tr)
    return _serialize(db, tr)


@router.post("/{transfer_id}/receiving-instructor")
def receiving_instructor_decision(
    transfer_id: int,
    payload: DecisionPayload,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    _deny_server_role(current_user)
    if current_user.role != UserRole.LAB_INSTRUCTOR:
        raise HTTPException(status_code=403, detail="Only the Lab Instructor can approve or reject this stage.")
    tr = db.query(LabEquipmentTransfer).filter(LabEquipmentTransfer.id == transfer_id).first()
    if not tr:
        raise HTTPException(status_code=404, detail="Transfer not found.")
    if tr.status != "PENDING_RECEIVER_ACCEPTANCE":
        raise HTTPException(status_code=400, detail=f"Invalid stage: current status is {tr.status}.")

    dec = payload.decision.strip().lower()
    tr.receiving_instructor_id = current_user.id
    if dec == "reject":
        if not (payload.reason or "").strip():
            raise HTTPException(status_code=400, detail="Rejection reason is required.")
        tr.rejection_reason = payload.reason.strip()
        tr.status = "REJECTED_BY_RECEIVER"
        _log_hist(db, tr, current_user, "Rejected by Lab Instructor", "PENDING_RECEIVER_ACCEPTANCE", tr.status, tr.rejection_reason)
        create_notification(
            db,
            title=f"Transfer Rejected by Instructor: {tr.transfer_code}",
            message=tr.rejection_reason,
            user_id=tr.requested_by_id,
            link="/transfers",
            send_email=False,
        )
    elif dec in ("approve", "accept"):
        if payload.complete_now:
            now = datetime.utcnow()
            tr.sender_confirmed_by_id = tr.sender_confirmed_by_id or current_user.id
            tr.sender_confirmed_at = tr.sender_confirmed_at or now
            tr.receiver_confirmed_by_id = current_user.id
            tr.receiver_confirmed_at = now
            _log_hist(
                db,
                tr,
                current_user,
                "Approved by Lab Instructor — Transfer Stored in Database",
                "PENDING_RECEIVER_ACCEPTANCE",
                "ACTIVE_BORROWING" if tr.exchange_type == "TEMPORARY_BORROWING" else "COMPLETED",
                payload.reason or "Instructor approved and stored equipment transfer in inventory.",
            )
            _complete_transfer_atomically(db, tr, current_user)
        else:
            tr.status = "APPROVED_FOR_HANDOVER"
            _log_hist(db, tr, current_user, "Accepted by Receiving Lab Instructor", "PENDING_RECEIVER_ACCEPTANCE", tr.status, payload.reason)
            create_notification(
                db,
                title=f"Ready for Handover: {tr.transfer_code}",
                message=f"Both instructors can now confirm handover & receipt for '{tr.equipment_name}'.",
                role=UserRole.LAB_INSTRUCTOR,
                link="/transfers",
                send_email=False,
            )
    else:
        raise HTTPException(status_code=400, detail="Decision must be accept or reject.")

    db.commit()
    db.refresh(tr)
    return _serialize(db, tr)


@router.post("/{transfer_id}/confirm-combined")
def confirm_combined_handover_and_receipt(
    transfer_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Allows ONE authorized Lab Instructor who manages BOTH source and destination
    laboratories in an INTERNAL transfer to confirm physical handover and receipt
    in one combined action with a full audit record.
    """
    _deny_server_role(current_user)
    if current_user.role != UserRole.LAB_INSTRUCTOR:
        raise HTTPException(status_code=403, detail="Only an authorized Lab Instructor can confirm handover & receipt.")
    tr = db.query(LabEquipmentTransfer).filter(LabEquipmentTransfer.id == transfer_id).first()
    if not tr:
        raise HTTPException(status_code=404, detail="Transfer not found.")
    if tr.transfer_type != "INTERNAL":
        raise HTTPException(status_code=400, detail="Combined confirmation is only allowed for Internal Lab Exchange.")
    if not _instructor_manages_both_labs(db, tr, current_user.id):
        raise HTTPException(
            status_code=403,
            detail="Combined confirmation is only allowed when one Lab Instructor manages both laboratories.",
        )
    if tr.status not in ("APPROVED_FOR_HANDOVER", "PENDING_SENDER_CONFIRMATION", "PENDING_RECEIVER_CONFIRMATION"):
        raise HTTPException(status_code=400, detail=f"Transfer is not ready for handover (status: {tr.status}).")

    now = datetime.utcnow()
    prev_st = tr.status
    tr.sender_confirmed_by_id = current_user.id
    tr.sender_confirmed_at = now
    tr.receiver_confirmed_by_id = current_user.id
    tr.receiver_confirmed_at = now
    tr.receiving_instructor_id = current_user.id
    _log_hist(
        db,
        tr,
        current_user,
        "Combined Handover & Receipt Confirmed (Single Instructor)",
        prev_st,
        prev_st,
        "Authorized Lab Instructor manages both source and destination laboratories.",
    )
    _complete_transfer_atomically(db, tr, current_user, combined=True)
    db.commit()
    db.refresh(tr)
    return _serialize(db, tr)


@router.post("/{transfer_id}/confirm-handover")
def confirm_handover(
    transfer_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    _deny_server_role(current_user)
    if current_user.role != UserRole.LAB_INSTRUCTOR:
        raise HTTPException(status_code=403, detail="Only a Lab Instructor can confirm handover.")
    tr = db.query(LabEquipmentTransfer).filter(LabEquipmentTransfer.id == transfer_id).first()
    if not tr:
        raise HTTPException(status_code=404, detail="Transfer not found.")
    if tr.status not in ("APPROVED_FOR_HANDOVER", "PENDING_SENDER_CONFIRMATION", "PENDING_RECEIVER_CONFIRMATION"):
        raise HTTPException(status_code=400, detail=f"Transfer is not ready for handover (status: {tr.status}).")
    if tr.sender_confirmed_at:
        raise HTTPException(status_code=400, detail="Sender handover is already confirmed.")

    prev_st = tr.status
    tr.sender_confirmed_by_id = current_user.id
    tr.sender_confirmed_at = datetime.utcnow()
    tr.status = "PENDING_RECEIVER_CONFIRMATION" if not tr.receiver_confirmed_at else tr.status
    _log_hist(db, tr, current_user, "Handover Confirmed by Sender Instructor", prev_st, tr.status)
    if tr.receiver_confirmed_at:
        _complete_transfer_atomically(db, tr, current_user)
    db.commit()
    db.refresh(tr)
    return _serialize(db, tr)


@router.post("/{transfer_id}/confirm-receipt")
def confirm_receipt(
    transfer_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    _deny_server_role(current_user)
    if current_user.role != UserRole.LAB_INSTRUCTOR:
        raise HTTPException(status_code=403, detail="Only a Lab Instructor can confirm receipt.")
    tr = db.query(LabEquipmentTransfer).filter(LabEquipmentTransfer.id == transfer_id).first()
    if not tr:
        raise HTTPException(status_code=404, detail="Transfer not found.")
    if tr.status not in ("APPROVED_FOR_HANDOVER", "PENDING_SENDER_CONFIRMATION", "PENDING_RECEIVER_CONFIRMATION"):
        raise HTTPException(status_code=400, detail=f"Transfer is not ready for receipt confirmation (status: {tr.status}).")
    if tr.receiver_confirmed_at:
        raise HTTPException(status_code=400, detail="Receipt is already confirmed.")

    prev_st = tr.status
    tr.receiver_confirmed_by_id = current_user.id
    tr.receiver_confirmed_at = datetime.utcnow()
    tr.status = "PENDING_SENDER_CONFIRMATION" if not tr.sender_confirmed_at else tr.status
    _log_hist(db, tr, current_user, "Receipt Confirmed by Receiver Instructor", prev_st, tr.status)
    if tr.sender_confirmed_at:
        _complete_transfer_atomically(db, tr, current_user)
    db.commit()
    db.refresh(tr)
    return _serialize(db, tr)


@router.post("/{transfer_id}/request-return")
def request_return(
    transfer_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    _deny_server_role(current_user)
    if current_user.role != UserRole.LAB_INSTRUCTOR:
        raise HTTPException(status_code=403, detail="Only a Lab Instructor can request return of borrowed equipment.")
    tr = db.query(LabEquipmentTransfer).filter(LabEquipmentTransfer.id == transfer_id).first()
    if not tr:
        raise HTTPException(status_code=404, detail="Transfer not found.")
    if tr.transfer_type != "EXTERNAL" or tr.exchange_type != "TEMPORARY_BORROWING":
        raise HTTPException(status_code=400, detail="Return workflow applies only to External Temporary Borrowing.")
    if tr.status != "ACTIVE_BORROWING":
        raise HTTPException(status_code=400, detail=f"Cannot request return in status '{tr.status}'.")

    prev = tr.status
    tr.status = "RETURN_REQUESTED"
    tr.return_requested_by_id = current_user.id
    tr.return_requested_at = datetime.utcnow()
    _log_hist(db, tr, current_user, "Return Requested for Borrowed Equipment", prev, tr.status)
    create_notification(db, title=f"Return Requested: {tr.transfer_code}", message=f"Return initiated for borrowed '{tr.equipment_name}'.", role=UserRole.LAB_INSTRUCTOR, link="/transfers", send_email=False)
    db.commit()
    db.refresh(tr)
    return _serialize(db, tr)


@router.post("/{transfer_id}/confirm-return-handover")
def confirm_return_handover(
    transfer_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    _deny_server_role(current_user)
    if current_user.role != UserRole.LAB_INSTRUCTOR:
        raise HTTPException(status_code=403, detail="Only a Lab Instructor can confirm return handover.")
    tr = db.query(LabEquipmentTransfer).filter(LabEquipmentTransfer.id == transfer_id).first()
    if not tr:
        raise HTTPException(status_code=404, detail="Transfer not found.")
    if tr.status != "RETURN_REQUESTED":
        raise HTTPException(status_code=400, detail=f"Invalid status for return handover: '{tr.status}'.")

    prev = tr.status
    tr.status = "PENDING_RETURN_RECEIPT"
    tr.return_handover_by_id = current_user.id
    tr.return_handover_at = datetime.utcnow()
    _log_hist(db, tr, current_user, "Return Handover Confirmed by Borrowing Instructor", prev, tr.status)
    create_notification(db, title=f"Return Handed Over: {tr.transfer_code}", message=f"Confirm physical receipt & condition for '{tr.equipment_name}'.", role=UserRole.LAB_INSTRUCTOR, link="/transfers", send_email=False)
    db.commit()
    db.refresh(tr)
    return _serialize(db, tr)


@router.post("/{transfer_id}/confirm-return-receipt")
def confirm_return_receipt(
    transfer_id: int,
    payload: ReturnReceiptPayload,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    _deny_server_role(current_user)
    if current_user.role != UserRole.LAB_INSTRUCTOR:
        raise HTTPException(status_code=403, detail="Only a Lab Instructor can confirm return receipt.")
    tr = db.query(LabEquipmentTransfer).filter(LabEquipmentTransfer.id == transfer_id).first()
    if not tr:
        raise HTTPException(status_code=404, detail="Transfer not found.")
    if tr.status != "PENDING_RETURN_RECEIPT":
        raise HTTPException(status_code=400, detail=f"Invalid status for return receipt: '{tr.status}'.")

    asset = db.query(Asset).filter(Asset.id == tr.asset_id).first()
    if not asset:
        raise HTTPException(status_code=404, detail="Linked equipment asset not found.")

    prev_lab = asset.lab_id
    restore_lab = tr.original_owner_lab_id or tr.source_lab_id
    asset.lab_id = restore_lab
    asset.location_status = "In Lab"
    if payload.condition:
        asset.condition = payload.condition.strip()

    prev = tr.status
    tr.return_receipt_by_id = current_user.id
    tr.return_receipt_at = datetime.utcnow()
    tr.return_condition = (payload.condition or "Working").strip()
    tr.return_remarks = (payload.remarks or "").strip() or None
    tr.returned_at = datetime.utcnow()
    tr.status = "COMPLETED"
    tr.completed_at = datetime.utcnow()

    _log_hist(db, tr, current_user, f"Return Receipt Confirmed ({tr.return_condition})", prev, "COMPLETED", tr.return_remarks)
    db.add(
        InventoryHistory(
            asset_id=asset.id,
            user_id=current_user.id,
            action=f"EXTERNAL Borrowing Returned ({tr.transfer_code})",
            previous_status=f"Borrowed Lab {prev_lab}",
            new_status=f"Returned -> Owner Lab {restore_lab}",
            reason=f"Condition: {tr.return_condition}. {tr.return_remarks or ''}".strip(),
        )
    )
    log_audit(db, "EQUIPMENT_BORROWING_RETURNED", "LabEquipmentTransfer", str(tr.id), current_user, f"{tr.transfer_code}: returned to Lab {restore_lab} ({tr.return_condition})")
    create_notification(db, title=f"Borrowed Equipment Returned: {tr.transfer_code}", message=f"'{tr.equipment_name}' returned in {tr.return_condition} condition.", role=UserRole.HOD, link="/transfers", send_email=False)
    db.commit()
    db.refresh(tr)
    return _serialize(db, tr)


@router.post("/{transfer_id}/cancel")
def cancel_transfer(
    transfer_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    _deny_server_role(current_user)
    tr = db.query(LabEquipmentTransfer).filter(LabEquipmentTransfer.id == transfer_id).first()
    if not tr:
        raise HTTPException(status_code=404, detail="Transfer not found.")
    if tr.requested_by_id != current_user.id and current_user.role != UserRole.ADMIN:
        raise HTTPException(status_code=403, detail="Only the requester can cancel this transfer.")
    if tr.status in TERMINAL_STATUSES:
        raise HTTPException(status_code=400, detail=f"Cannot cancel a transfer in '{tr.status}' state.")

    prev = tr.status
    tr.status = "CANCELLED"
    _log_hist(db, tr, current_user, "Transfer Cancelled", prev, "CANCELLED")
    db.commit()
    db.refresh(tr)
    return _serialize(db, tr)
