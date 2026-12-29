from datetime import datetime
from typing import List, Optional
import uuid
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.permissions import get_current_user, require_roles, is_admin_or_server
from app.models.models import (
    LabExchangeRequest, ExchangeMessage, ExchangeStatusHistory,
    ExchangeType, ExchangeStatus, Laboratory, User, UserRole
)
from app.schemas.schemas import (
    InternalExchangeCreate, ExternalExchangeCreate, ExchangeUpdateRequest, InternalExchangeRespond,
    ExchangeForwardToPrincipal, ExchangeHodExternalAction, ExchangePrincipalDecision,
    ExchangeForwardToInstructor, ExchangeInstructorAction, ExchangeMessageCreate,
    ExchangeCancelRequest, LabExchangeResponse, ExchangeMessageResponse,
    ExchangeStatusHistoryResponse, ExchangePrincipalPermissionChoice
)
from app.services.audit_service import log_audit
from app.services.notification_service import create_notification

router = APIRouter(prefix="/exchanges", tags=["Lab Equipment Exchange"])


def _add_message(
    db: Session,
    exchange: LabExchangeRequest,
    sender: User,
    message_text: str,
    action_tag: Optional[str] = None,
    recipient_role: Optional[str] = None,
):
    msg = ExchangeMessage(
        exchange_id=exchange.id,
        sender_id=sender.id,
        sender_name=sender.full_name,
        sender_role=sender.role.value,
        recipient_role=recipient_role,
        action_tag=action_tag,
        message=message_text.strip(),
        created_at=datetime.utcnow(),
    )
    db.add(msg)


def _add_history(
    db: Session,
    exchange: LabExchangeRequest,
    user: Optional[User],
    prev_status: Optional[str],
    new_status: str,
    action: str,
    remarks: Optional[str] = None,
):
    entry = ExchangeStatusHistory(
        exchange_id=exchange.id,
        user_id=user.id if user else None,
        user_name=user.full_name if user else "System",
        user_role=user.role.value if user else None,
        previous_status=prev_status,
        new_status=new_status,
        action=action,
        remarks=remarks,
        created_at=datetime.utcnow(),
    )
    db.add(entry)


def _format_exchange(ex: LabExchangeRequest) -> LabExchangeResponse:
    msgs = [
        ExchangeMessageResponse(
            id=m.id,
            exchange_id=m.exchange_id,
            sender_id=m.sender_id,
            sender_name=m.sender_name,
            sender_role=m.sender_role,
            recipient_role=m.recipient_role,
            action_tag=m.action_tag,
            message=m.message,
            created_at=m.created_at,
        )
        for m in sorted(ex.messages, key=lambda x: x.created_at)
    ]
    hist = [
        ExchangeStatusHistoryResponse(
            id=h.id,
            exchange_id=h.exchange_id,
            user_id=h.user_id,
            user_name=h.user_name,
            user_role=h.user_role,
            previous_status=h.previous_status,
            new_status=h.new_status,
            action=h.action,
            remarks=h.remarks,
            created_at=h.created_at,
        )
        for h in sorted(ex.status_history, key=lambda x: x.created_at)
    ]
    return LabExchangeResponse(
        id=ex.id,
        request_number=ex.request_number,
        exchange_type=ex.exchange_type,
        sender_hod_id=ex.sender_hod_id,
        sender_hod_name=ex.sender_hod_name,
        sending_lab_id=ex.sending_lab_id,
        sending_lab_name=ex.sending_lab.name if ex.sending_lab else None,
        receiving_lab_id=ex.receiving_lab_id,
        receiving_lab_name=ex.receiving_lab.name if ex.receiving_lab else None,
        receiving_hod_id=ex.receiving_hod_id,
        receiving_hod_name=ex.receiving_hod.full_name if ex.receiving_hod else None,
        receiving_hod_decision=ex.receiving_hod_decision,
        receiving_hod_remarks=ex.receiving_hod_remarks,
        requires_principal_approval=ex.requires_principal_approval,
        external_institution_name=ex.external_institution_name,
        external_department_or_lab=ex.external_department_or_lab,
        external_hod_name=ex.external_hod_name,
        external_contact_info=ex.external_contact_info,
        our_hod_id=ex.our_hod_id,
        our_hod_name=ex.our_hod.full_name if ex.our_hod else None,
        purpose=ex.purpose,
        origin_scope=ex.origin_scope,
        equipment_name=ex.equipment_name,
        quantity=ex.quantity,
        reason=ex.reason,
        additional_message=ex.additional_message,
        required_date=ex.required_date,
        status=ex.status,
        forwarded_to_principal_by_id=ex.forwarded_to_principal_by_id,
        forwarded_to_principal_by_name=ex.forwarded_to_principal_by.full_name if ex.forwarded_to_principal_by else None,
        forwarded_to_principal_at=ex.forwarded_to_principal_at,
        hod_recommendation=ex.hod_recommendation,
        principal_id=ex.principal_id,
        principal_name=ex.principal.full_name if ex.principal else None,
        principal_decision=ex.principal_decision,
        principal_decision_message=ex.principal_decision_message,
        principal_decided_at=ex.principal_decided_at,
        decision_communicated_at=ex.decision_communicated_at,
        assigned_instructor_id=ex.assigned_instructor_id,
        assigned_instructor_name=ex.assigned_instructor.full_name if ex.assigned_instructor else None,
        forwarded_to_instructor_by_id=ex.forwarded_to_instructor_by_id,
        forwarded_to_instructor_at=ex.forwarded_to_instructor_at,
        hod_instructions=ex.hod_instructions,
        instructor_availability=ex.instructor_availability,
        instructor_notes=ex.instructor_notes,
        instructor_confirmed_at=ex.instructor_confirmed_at,
        completed_at=ex.completed_at,
        rejection_reason=ex.rejection_reason,
        cancellation_reason=ex.cancellation_reason,
        created_at=ex.created_at,
        updated_at=ex.updated_at,
        messages=msgs,
        status_history=hist,
    )


def _user_can_view_exchange(user: User, ex: LabExchangeRequest) -> bool:
    if is_admin_or_server(user):
        return True
    if user.role == UserRole.EXTERNAL_HOD:
        return ex.exchange_type == ExchangeType.EXTERNAL and ex.sender_hod_id == user.id
    if user.role == UserRole.HOD:
        if ex.exchange_type == ExchangeType.INTERNAL:
            return ex.sender_hod_id == user.id or ex.receiving_hod_id == user.id
        return ex.our_hod_id is None or ex.our_hod_id == user.id
    if user.role == UserRole.PRINCIPAL:
        return ex.forwarded_to_principal_at is not None
    if user.role == UserRole.LAB_INSTRUCTOR:
        return ex.assigned_instructor_id == user.id or ex.sender_hod_id == user.id
    return False


def _get_own_department_hod(user: User, db: Session) -> Optional[User]:
    """Finds the active HOD belonging to the same department as the given Lab Instructor."""
    if user.department_id is not None:
        hod = (
            db.query(User)
            .filter(
                User.role == UserRole.HOD,
                User.is_active == True,
                User.department_id == user.department_id,
            )
            .order_by(User.id.asc())
            .first()
        )
        if hod:
            return hod
    # Fallback: match HOD via shared assigned laboratories if department_id wasn't set
    user_lab_ids = {l.id for l in user.assigned_labs}
    if user_lab_ids:
        for hod in db.query(User).filter(User.role == UserRole.HOD, User.is_active == True).all():
            hod_lab_ids = {l.id for l in hod.assigned_labs}
            if user_lab_ids & hod_lab_ids:
                return hod
    return None


def _user_is_involved_hod(user: User, ex: LabExchangeRequest) -> bool:
    if user.role == UserRole.ADMIN:
        return True
    if user.role != UserRole.HOD:
        return False
    if ex.exchange_type == ExchangeType.INTERNAL:
        return ex.sender_hod_id == user.id or ex.receiving_hod_id == user.id
    return ex.our_hod_id is None or ex.our_hod_id == user.id


@router.get("/directory")
def get_exchange_directory(
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles([
            UserRole.ADMIN, UserRole.SERVER, UserRole.HOD,
            UserRole.PRINCIPAL, UserRole.LAB_INSTRUCTOR, UserRole.EXTERNAL_HOD
        ])
    )
):
    """Returns active labs, HODs, and Lab Instructors needed to route exchange requests."""
    labs = db.query(Laboratory).filter(Laboratory.is_active == True).all()
    hods_query = db.query(User).filter(User.role == UserRole.HOD, User.is_active == True)
    own_hod = _get_own_department_hod(current_user, db) if current_user.role == UserRole.LAB_INSTRUCTOR else None

    if current_user.role == UserRole.LAB_INSTRUCTOR:
        hods = [own_hod] if own_hod else []
    else:
        hods = hods_query.all()

    instructors = db.query(User).filter(User.role == UserRole.LAB_INSTRUCTOR, User.is_active == True).all()

    def _serialize_hod(u: User):
        return {
            "id": u.id,
            "full_name": u.full_name,
            "email": u.email,
            "department_id": u.department_id,
            "department_name": u.department.name if u.department else None,
        }

    return {
        "labs": [
            {
                "id": l.id,
                "name": l.name,
                "code": l.code,
                "room_number": l.room_number,
                "department_id": l.department_id,
            }
            for l in labs
        ],
        "hods": [_serialize_hod(u) for u in hods],
        "own_hod": _serialize_hod(own_hod) if own_hod else None,
        "instructors": [{"id": u.id, "full_name": u.full_name, "email": u.email} for u in instructors],
    }


@router.get("", response_model=List[LabExchangeResponse])
def list_exchanges(
    exchange_type: Optional[str] = Query(None),
    status_filter: Optional[str] = Query(None, alias="status"),
    search: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles([
            UserRole.ADMIN, UserRole.SERVER, UserRole.HOD,
            UserRole.PRINCIPAL, UserRole.LAB_INSTRUCTOR, UserRole.EXTERNAL_HOD
        ])
    )
):
    query = db.query(LabExchangeRequest)
    if exchange_type:
        try:
            et = ExchangeType(exchange_type.upper())
            query = query.filter(LabExchangeRequest.exchange_type == et)
        except ValueError:
            pass
    if status_filter:
        query = query.filter(LabExchangeRequest.status == status_filter)

    rows = query.order_by(LabExchangeRequest.created_at.desc()).all()
    visible = [r for r in rows if _user_can_view_exchange(current_user, r)]

    if search and search.strip():
        q = search.strip().lower()
        visible = [
            r for r in visible
            if q in r.request_number.lower()
            or q in r.equipment_name.lower()
            or q in r.sender_hod_name.lower()
            or (r.external_institution_name and q in r.external_institution_name.lower())
            or (r.external_department_or_lab and q in r.external_department_or_lab.lower())
        ]

    return [_format_exchange(r) for r in visible]


@router.get("/{exchange_id}", response_model=LabExchangeResponse)
def get_exchange_detail(
    exchange_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles([
            UserRole.ADMIN, UserRole.SERVER, UserRole.HOD,
            UserRole.PRINCIPAL, UserRole.LAB_INSTRUCTOR, UserRole.EXTERNAL_HOD
        ])
    )
):
    ex = db.query(LabExchangeRequest).filter(LabExchangeRequest.id == exchange_id).first()
    if not ex:
        raise HTTPException(status_code=404, detail="Exchange request not found")
    if not _user_can_view_exchange(current_user, ex):
        raise HTTPException(status_code=403, detail="You are not authorized to view this exchange request")
    return _format_exchange(ex)


# ==============================================================================
# OPTION 1: INTERNAL LAB EXCHANGE (HOD -> HOD -> optional Principal -> Instructor)
# ==============================================================================
@router.post("/internal", response_model=LabExchangeResponse, status_code=status.HTTP_201_CREATED)
def create_internal_exchange(
    payload: InternalExchangeCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([UserRole.HOD, UserRole.LAB_INSTRUCTOR, UserRole.ADMIN, UserRole.SERVER]))
):
    if payload.sending_lab_id == payload.receiving_lab_id:
        raise HTTPException(status_code=400, detail="Sending and receiving laboratories must be different.")

    sending_lab = db.query(Laboratory).filter(Laboratory.id == payload.sending_lab_id, Laboratory.is_active == True).first()
    receiving_lab = db.query(Laboratory).filter(Laboratory.id == payload.receiving_lab_id, Laboratory.is_active == True).first()
    if not sending_lab or not receiving_lab:
        raise HTTPException(status_code=404, detail="Selected sending or receiving laboratory not found.")

    if not payload.equipment_name or not payload.equipment_name.strip():
        raise HTTPException(status_code=400, detail="Please specify the equipment to transfer.")
    if not payload.reason or not payload.reason.strip():
        raise HTTPException(status_code=400, detail="Please provide a reason for the internal lab exchange.")

    if current_user.role == UserRole.LAB_INSTRUCTOR:
        own_hod = _get_own_department_hod(current_user, db)
        if not own_hod:
            raise HTTPException(
                status_code=400,
                detail="No active HOD is configured for your department. Please contact the Administrator.",
            )
        if payload.receiving_hod_id and payload.receiving_hod_id != own_hod.id:
            raise HTTPException(
                status_code=403,
                detail="Lab Instructors can only send internal lab exchange requests to their own department HOD.",
            )
        if not payload.additional_message or not payload.additional_message.strip():
            raise HTTPException(
                status_code=400,
                detail="Please enter a request message for your HOD.",
            )
        receiving_hod = own_hod
        requires_principal = False
    else:
        receiving_hod = db.query(User).filter(
            User.id == payload.receiving_hod_id, User.role == UserRole.HOD, User.is_active == True
        ).first()
        if not receiving_hod:
            raise HTTPException(status_code=400, detail="Selected receiving user must be an active HOD.")
        requires_principal = payload.requires_principal_approval

    req_num = f"EXCH-INT-{datetime.utcnow().strftime('%Y%m%d')}-{uuid.uuid4().hex[:4].upper()}"
    ex = LabExchangeRequest(
        request_number=req_num,
        exchange_type=ExchangeType.INTERNAL,
        sender_hod_id=current_user.id,
        sender_hod_name=current_user.full_name,
        sending_lab_id=sending_lab.id,
        receiving_lab_id=receiving_lab.id,
        receiving_hod_id=receiving_hod.id,
        receiving_hod_decision="Pending",
        requires_principal_approval=requires_principal,
        equipment_name=payload.equipment_name.strip(),
        quantity=payload.quantity,
        reason=payload.reason.strip(),
        additional_message=payload.additional_message.strip() if payload.additional_message else None,
        required_date=payload.required_date.strip(),
        status=ExchangeStatus.UNDER_HOD_REVIEW,
    )
    db.add(ex)
    db.flush()

    sender_label = "Lab Instructor" if current_user.role == UserRole.LAB_INSTRUCTOR else "Sender HOD"
    initial_msg = (
        f"[Internal Lab Exchange Request]\n"
        f"{sender_label}: {current_user.full_name}\n"
        f"To HOD: {receiving_hod.full_name}\n"
        f"Transfer From: {sending_lab.name} -> To: {receiving_lab.name}\n"
        f"Equipment: {ex.equipment_name} (Qty: {ex.quantity})\n"
        f"Required Date: {ex.required_date}\n"
        f"Reason: {ex.reason}"
        + (f"\nRequest Message: {ex.additional_message}" if ex.additional_message else "")
    )
    _add_message(
        db,
        ex,
        current_user,
        initial_msg,
        action_tag="Lab Instructor Request to Own HOD" if current_user.role == UserRole.LAB_INSTRUCTOR else "Original Internal Request",
        recipient_role="HOD",
    )
    _add_history(
        db,
        ex,
        current_user,
        None,
        ExchangeStatus.UNDER_HOD_REVIEW.value,
        f"Internal Exchange Request Sent to {receiving_hod.full_name}"
        if current_user.role == UserRole.LAB_INSTRUCTOR
        else "Internal Exchange Sent to Receiving HOD",
        ex.additional_message or ex.reason,
    )
    db.commit()
    db.refresh(ex)

    create_notification(
        db,
        title=f"Internal Exchange Request: {ex.equipment_name}",
        message=(
            f"{current_user.full_name} ({sender_label}) requested to transfer {ex.quantity}x {ex.equipment_name} "
            f"from {sending_lab.name} to {receiving_lab.name} by {ex.required_date}."
        ),
        user_id=receiving_hod.id,
        link="/exchange",
    )
    log_audit(db, "CREATE_INTERNAL_EXCHANGE", "LabExchangeRequest", str(ex.id), current_user, f"Created {ex.request_number}")
    return _format_exchange(ex)


@router.post("/{exchange_id}/internal-respond", response_model=LabExchangeResponse)
def respond_internal_exchange(
    exchange_id: int,
    payload: InternalExchangeRespond,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([UserRole.HOD, UserRole.ADMIN]))
):
    ex = db.query(LabExchangeRequest).filter(LabExchangeRequest.id == exchange_id).first()
    if not ex:
        raise HTTPException(status_code=404, detail="Exchange request not found")
    if ex.exchange_type != ExchangeType.INTERNAL:
        raise HTTPException(status_code=400, detail="This action is only valid for Internal Lab Exchange requests")
    if ex.receiving_hod_id != current_user.id and current_user.role != UserRole.ADMIN:
        raise HTTPException(status_code=403, detail="Only the receiving laboratory HOD can respond to this internal request")
    if ex.status in [ExchangeStatus.COMPLETED, ExchangeStatus.CANCELLED, ExchangeStatus.REJECTED_BY_HOD, ExchangeStatus.REJECTED_BY_PRINCIPAL]:
        raise HTTPException(status_code=400, detail=f"Cannot respond when status is '{ex.status.value}'")

    action = payload.action.strip().lower()
    prev = ex.status.value
    note = (payload.message or "").strip()

    if action == "accept":
        ex.receiving_hod_decision = "Accepted"
        ex.receiving_hod_remarks = note or "Accepted by receiving HOD"
        if ex.requires_principal_approval:
            ex.status = ExchangeStatus.UNDER_HOD_REVIEW
            action_label = "Receiving HOD Accepted (Awaiting Principal Forwarding)"
        else:
            ex.status = ExchangeStatus.EXCHANGE_CONFIRMED
            action_label = "Receiving HOD Accepted (Direct Internal Exchange)"
        tag = "Receiving HOD Accepted"
    elif action == "reject":
        if len(note) < 3:
            raise HTTPException(status_code=400, detail="Please provide a rejection reason")
        ex.receiving_hod_decision = "Rejected"
        ex.receiving_hod_remarks = note
        ex.rejection_reason = note
        ex.status = ExchangeStatus.REJECTED_BY_HOD
        action_label = "Rejected by Receiving HOD"
        tag = "Receiving HOD Rejected"
    elif action == "clarify":
        if len(note) < 3:
            raise HTTPException(status_code=400, detail="Please enter clarification questions")
        ex.receiving_hod_decision = "Clarification Requested"
        ex.receiving_hod_remarks = note
        ex.status = ExchangeStatus.ADDITIONAL_INFO_REQUIRED
        action_label = "Receiving HOD Requested Clarification"
        tag = "Clarification Requested"
    else:
        raise HTTPException(status_code=400, detail="Invalid action. Must be accept, reject, or clarify")

    _add_message(db, ex, current_user, note or action_label, action_tag=tag, recipient_role="HOD")
    _add_history(db, ex, current_user, prev, ex.status.value, action_label, note or None)
    db.commit()
    db.refresh(ex)

    create_notification(
        db,
        title=f"Internal Exchange Update ({ex.request_number}): {ex.status.value}",
        message=f"Receiving HOD {current_user.full_name} responded ({action}): {note or action_label}",
        user_id=ex.sender_hod_id,
        link="/exchange",
    )
    log_audit(db, "RESPOND_INTERNAL_EXCHANGE", "LabExchangeRequest", str(ex.id), current_user, f"{action_label} on {ex.request_number}")
    return _format_exchange(ex)


# ==============================================================================
# OPTION 2: EXTERNAL LAB EXCHANGE (External HOD -> Our HOD -> Principal -> Our HOD -> Instructor)
# ==============================================================================
@router.post("/external", response_model=LabExchangeResponse, status_code=status.HTTP_201_CREATED)
def create_external_exchange(
    payload: ExternalExchangeCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([UserRole.EXTERNAL_HOD, UserRole.HOD, UserRole.ADMIN, UserRole.SERVER]))
):
    # Resolve Our HOD (External HOD routes to Our HOD first; if an internal HOD creates it, assign to self)
    our_hod = None
    if payload.our_hod_id:
        our_hod = db.query(User).filter(
            User.id == payload.our_hod_id, User.role == UserRole.HOD, User.is_active == True
        ).first()
    if not our_hod and current_user.role == UserRole.HOD:
        our_hod = current_user
    if not our_hod:
        our_hod = db.query(User).filter(User.role == UserRole.HOD, User.is_active == True).order_by(User.id.asc()).first()
    if not our_hod:
        raise HTTPException(status_code=400, detail="No active internal HOD found to receive external exchange request.")

    ext_hod_name = (payload.external_hod_name or current_user.full_name).strip()
    req_num = f"EXCH-EXT-{datetime.utcnow().strftime('%Y%m%d')}-{uuid.uuid4().hex[:4].upper()}"

    ex = LabExchangeRequest(
        request_number=req_num,
        exchange_type=ExchangeType.EXTERNAL,
        sender_hod_id=current_user.id,
        sender_hod_name=ext_hod_name,
        requires_principal_approval=payload.requires_principal_approval,
        external_institution_name=payload.external_institution_name.strip(),
        external_department_or_lab=payload.external_department_or_lab.strip(),
        external_hod_name=ext_hod_name,
        external_contact_info=payload.external_contact_info.strip(),
        our_hod_id=our_hod.id,
        purpose=payload.purpose.strip(),
        origin_scope=(payload.origin_scope or "Other Dept / Lab Within College").strip(),
        equipment_name=payload.equipment_name.strip(),
        quantity=payload.quantity,
        reason=payload.reason.strip(),
        additional_message=payload.additional_message.strip() if payload.additional_message else None,
        required_date=payload.required_date.strip(),
        status=ExchangeStatus.UNDER_HOD_REVIEW if current_user.role == UserRole.HOD else ExchangeStatus.NEW_REQUEST,
    )
    db.add(ex)
    db.flush()

    original_msg = (
        f"[External Lab Exchange Request]\n"
        f"Scope: {ex.origin_scope}\n"
        f"Institution / College: {ex.external_institution_name}\n"
        f"Department / Lab: {ex.external_department_or_lab}\n"
        f"Requesting HOD: {ex.external_hod_name} ({ex.external_contact_info})\n"
        f"Equipment Required: {ex.equipment_name} (Qty: {ex.quantity})\n"
        f"Principal Permission Required: {'Yes' if ex.requires_principal_approval else 'No'}\n"
        f"Purpose: {ex.purpose}\n"
        f"Reason: {ex.reason}\n"
        f"Required Date: {ex.required_date}"
        + (f"\nAdditional Message: {ex.additional_message}" if ex.additional_message else "")
    )
    _add_message(db, ex, current_user, original_msg, action_tag="Original External HOD Request", recipient_role="HOD")
    _add_history(db, ex, current_user, None, ex.status.value, "External Request Submitted to Our HOD", ex.purpose)
    db.commit()
    db.refresh(ex)

    if our_hod.id != current_user.id:
        create_notification(
            db,
            title=f"New External Lab Exchange Request from {ex.external_institution_name}",
            message=f"HOD {ex.external_hod_name} ({ex.external_department_or_lab}) requested {ex.quantity}x {ex.equipment_name} by {ex.required_date}. Please review.",
            user_id=our_hod.id,
            link="/exchange",
        )
    log_audit(db, "CREATE_EXTERNAL_EXCHANGE", "LabExchangeRequest", str(ex.id), current_user, f"Submitted external exchange {ex.request_number}")
    return _format_exchange(ex)


@router.post("/{exchange_id}/principal-permission-choice", response_model=LabExchangeResponse)
def set_principal_permission_choice(
    exchange_id: int,
    payload: ExchangePrincipalPermissionChoice,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([UserRole.HOD, UserRole.ADMIN]))
):
    """HOD chooses whether Principal permission is required ('Yes' -> forwards & waits for Principal; 'No' -> allows direct Lab Instructor instruction on same page)."""
    ex = db.query(LabExchangeRequest).filter(LabExchangeRequest.id == exchange_id).first()
    if not ex:
        raise HTTPException(status_code=404, detail="Exchange request not found")
    if not _user_is_involved_hod(current_user, ex):
        raise HTTPException(status_code=403, detail="Only an involved HOD can decide Principal permission requirement")
    if ex.assigned_instructor_id is not None:
        raise HTTPException(status_code=400, detail="Instruction has already been sent to a Lab Instructor")

    prev = ex.status.value
    ex.requires_principal_approval = payload.requires_principal_approval

    if payload.requires_principal_approval:
        rec = (payload.hod_recommendation or "Principal permission required before instructing Lab Instructor.").strip()
        ex.forwarded_to_principal_by_id = current_user.id
        ex.forwarded_to_principal_at = datetime.utcnow()
        ex.hod_recommendation = rec
        ex.principal_decision = "Pending"
        ex.status = ExchangeStatus.PENDING_PRINCIPAL_APPROVAL
        _add_message(db, ex, current_user, f"[Permission Requested from Principal]\n{rec}", action_tag="Forwarded to Principal", recipient_role="PRINCIPAL")
        _add_history(db, ex, current_user, prev, ExchangeStatus.PENDING_PRINCIPAL_APPROVAL.value, "HOD Selected Principal Permission: YES (Waiting for Principal)", rec)
        db.commit()
        db.refresh(ex)
        create_notification(
            db,
            title=f"Principal Approval Needed: {ex.request_number} ({ex.equipment_name})",
            message=f"HOD {current_user.full_name} requested Principal permission for {ex.equipment_name} (Qty: {ex.quantity}).",
            role=UserRole.PRINCIPAL,
            link="/exchange",
        )
    else:
        ex.status = ExchangeStatus.UNDER_HOD_REVIEW
        _add_history(db, ex, current_user, prev, ExchangeStatus.UNDER_HOD_REVIEW.value, "HOD Selected Principal Permission: NO (Direct to Lab Instructor Allowed)", payload.hod_recommendation)
        db.commit()
        db.refresh(ex)

    return _format_exchange(ex)


@router.post("/{exchange_id}/hod-external-action", response_model=LabExchangeResponse)
def hod_external_action(
    exchange_id: int,
    payload: ExchangeHodExternalAction,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([UserRole.HOD, UserRole.ADMIN]))
):
    ex = db.query(LabExchangeRequest).filter(LabExchangeRequest.id == exchange_id).first()
    if not ex:
        raise HTTPException(status_code=404, detail="Exchange request not found")
    if ex.exchange_type != ExchangeType.EXTERNAL:
        raise HTTPException(status_code=400, detail="Only valid for External Lab Exchange requests")
    if not _user_is_involved_hod(current_user, ex):
        raise HTTPException(status_code=403, detail="Only our reviewing HOD can perform this action")

    action = payload.action.strip().lower()
    msg_text = payload.message.strip()
    if len(msg_text) < 2:
        raise HTTPException(status_code=400, detail="Please enter a message or remarks")

    prev = ex.status.value

    if action == "start_review":
        ex.status = ExchangeStatus.UNDER_HOD_REVIEW
        act_label = "Our HOD Started Review"
        tag = "Under HOD Review"
    elif action == "request_info":
        ex.status = ExchangeStatus.ADDITIONAL_INFO_REQUIRED
        act_label = "Our HOD Requested Additional Information from External HOD"
        tag = "Additional Info Requested by Our HOD"
    elif action == "reject":
        ex.status = ExchangeStatus.REJECTED_BY_HOD
        ex.rejection_reason = msg_text
        ex.decision_communicated_at = datetime.utcnow()
        act_label = "Rejected by Our HOD (Not Forwarded)"
        tag = "Rejected by Our HOD"
    elif action == "communicate_decision":
        ex.decision_communicated_at = datetime.utcnow()
        act_label = "Our HOD Communicated Decision to External HOD"
        tag = "Decision Communicated to External HOD"
    else:
        raise HTTPException(status_code=400, detail="Invalid HOD action")

    _add_message(db, ex, current_user, msg_text, action_tag=tag, recipient_role="EXTERNAL_HOD")
    _add_history(db, ex, current_user, prev, ex.status.value, act_label, msg_text)
    db.commit()
    db.refresh(ex)

    create_notification(
        db,
        title=f"Message from Our HOD ({ex.request_number})",
        message=f"HOD {current_user.full_name} ({act_label}): {msg_text}",
        user_id=ex.sender_hod_id,
        link="/exchange",
    )
    log_audit(db, "HOD_EXTERNAL_ACTION", "LabExchangeRequest", str(ex.id), current_user, f"{act_label} on {ex.request_number}")
    return _format_exchange(ex)


# ==============================================================================
# STEP 3 & 4 & 5: FORWARD TO PRINCIPAL & PRINCIPAL REVIEW
# ==============================================================================
@router.post("/{exchange_id}/forward-to-principal", response_model=LabExchangeResponse)
def forward_to_principal(
    exchange_id: int,
    payload: ExchangeForwardToPrincipal,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    if current_user.role not in [UserRole.HOD, UserRole.ADMIN]:
        raise HTTPException(status_code=403, detail="Only an involved HOD can forward this request to the Principal. Server cannot perform HOD actions.")
    ex = db.query(LabExchangeRequest).filter(LabExchangeRequest.id == exchange_id).first()
    if not ex:
        raise HTTPException(status_code=404, detail="Exchange request not found")
    if not _user_is_involved_hod(current_user, ex):
        raise HTTPException(status_code=403, detail="Only an involved HOD may forward this request to the Principal")
    if ex.status in [ExchangeStatus.COMPLETED, ExchangeStatus.CANCELLED, ExchangeStatus.REJECTED_BY_HOD, ExchangeStatus.REJECTED_BY_PRINCIPAL]:
        raise HTTPException(status_code=400, detail=f"Cannot forward request in '{ex.status.value}' state")

    rec = payload.hod_recommendation.strip()
    if len(rec) < 3:
        raise HTTPException(status_code=400, detail="Please include HOD comments or recommendation for the Principal")

    prev = ex.status.value
    ex.requires_principal_approval = True
    ex.forwarded_to_principal_by_id = current_user.id
    ex.forwarded_to_principal_at = datetime.utcnow()
    ex.hod_recommendation = rec
    ex.principal_decision = "Pending"
    ex.status = ExchangeStatus.PENDING_PRINCIPAL_APPROVAL

    # Preserve original request details right alongside HOD recommendation in conversation log
    origin_summary = (
        f"External: {ex.external_institution_name} ({ex.external_department_or_lab}), Ext HOD: {ex.external_hod_name}"
        if ex.exchange_type == ExchangeType.EXTERNAL
        else f"Internal: {ex.sending_lab.name if ex.sending_lab else 'Lab'} -> {ex.receiving_lab.name if ex.receiving_lab else 'Lab'}"
    )
    forward_msg = (
        f"[Forwarded to Principal for Approval]\n"
        f"Origin: {origin_summary}\n"
        f"Equipment: {ex.equipment_name} (Qty: {ex.quantity}) | Required Date: {ex.required_date}\n"
        f"Original Reason: {ex.reason}\n"
        f"Our HOD Recommendation ({current_user.full_name}): {rec}"
    )
    _add_message(db, ex, current_user, forward_msg, action_tag="Forwarded to Principal", recipient_role="PRINCIPAL")
    _add_history(db, ex, current_user, prev, ExchangeStatus.FORWARDED_TO_PRINCIPAL.value, "Forwarded to Principal by HOD", rec)
    _add_history(db, ex, current_user, ExchangeStatus.FORWARDED_TO_PRINCIPAL.value, ExchangeStatus.PENDING_PRINCIPAL_APPROVAL.value, "Awaiting Principal Decision", rec)
    db.commit()
    db.refresh(ex)

    create_notification(
        db,
        title=f"Principal Approval Needed: {ex.request_number} ({ex.equipment_name})",
        message=f"HOD {current_user.full_name} forwarded {ex.exchange_type.value.lower()} exchange request ({ex.quantity}x {ex.equipment_name}). Recommendation: {rec}",
        role=UserRole.PRINCIPAL,
        link="/exchange",
    )
    log_audit(db, "FORWARD_TO_PRINCIPAL", "LabExchangeRequest", str(ex.id), current_user, f"Forwarded {ex.request_number} to Principal")
    return _format_exchange(ex)


@router.post("/{exchange_id}/principal-decision", response_model=LabExchangeResponse)
def principal_decision(
    exchange_id: int,
    payload: ExchangePrincipalDecision,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    if current_user.role not in [UserRole.PRINCIPAL, UserRole.ADMIN]:
        raise HTTPException(status_code=403, detail="Only the Principal can approve or reject this exchange request. Server cannot approve or reject.")
    ex = db.query(LabExchangeRequest).filter(LabExchangeRequest.id == exchange_id).first()
    if not ex:
        raise HTTPException(status_code=404, detail="Exchange request not found")
    if ex.forwarded_to_principal_at is None:
        raise HTTPException(status_code=400, detail="Request must first be reviewed and forwarded by Our HOD before Principal action")
    if ex.status not in [
        ExchangeStatus.FORWARDED_TO_PRINCIPAL,
        ExchangeStatus.PENDING_PRINCIPAL_APPROVAL,
        ExchangeStatus.ADDITIONAL_INFO_REQUIRED,
    ]:
        raise HTTPException(status_code=400, detail=f"Request is in '{ex.status.value}' and cannot receive a Principal decision")

    decision = payload.decision.strip().lower()
    msg_text = payload.decision_message.strip()
    if len(msg_text) < 3:
        raise HTTPException(status_code=400, detail="Please enter a Principal decision message")

    prev = ex.status.value
    ex.principal_id = current_user.id
    ex.principal_decided_at = datetime.utcnow()
    ex.principal_decision_message = msg_text

    if decision == "approve":
        ex.principal_decision = "Approved"
        ex.status = ExchangeStatus.APPROVED_BY_PRINCIPAL
        action_label = "Approved by Principal"
        tag = "Principal Approved"
    elif decision == "reject":
        ex.principal_decision = "Rejected"
        ex.rejection_reason = msg_text
        ex.status = ExchangeStatus.REJECTED_BY_PRINCIPAL
        action_label = "Rejected by Principal"
        tag = "Principal Rejected"
    elif decision == "request_info":
        ex.principal_decision = "Additional Info Required"
        ex.status = ExchangeStatus.ADDITIONAL_INFO_REQUIRED
        action_label = "Principal Requested Additional Information"
        tag = "Principal Requested Info"
    else:
        raise HTTPException(status_code=400, detail="Decision must be approve, reject, or request_info")

    _add_message(db, ex, current_user, f"[Principal Decision: {action_label}]\n{msg_text}", action_tag=tag, recipient_role="HOD")
    _add_history(db, ex, current_user, prev, ex.status.value, action_label, msg_text)
    db.commit()
    db.refresh(ex)

    # Automatically notify Our HOD (and receiving HOD for internal)
    target_hod_ids = set()
    if ex.our_hod_id:
        target_hod_ids.add(ex.our_hod_id)
    if ex.forwarded_to_principal_by_id:
        target_hod_ids.add(ex.forwarded_to_principal_by_id)
    if ex.exchange_type == ExchangeType.INTERNAL:
        target_hod_ids.add(ex.sender_hod_id)
        if ex.receiving_hod_id:
            target_hod_ids.add(ex.receiving_hod_id)

    for hid in target_hod_ids:
        create_notification(
            db,
            title=f"Principal Decision: {ex.request_number} — {ex.status.value}",
            message=f"Principal {current_user.full_name}: {msg_text}",
            user_id=hid,
            link="/exchange",
        )

    log_audit(db, "PRINCIPAL_EXCHANGE_DECISION", "LabExchangeRequest", str(ex.id), current_user, f"{action_label} on {ex.request_number}")
    return _format_exchange(ex)


# ==============================================================================
# STEP 6 & 7: FORWARD TO LAB INSTRUCTOR & INSTRUCTOR EXECUTION
# ==============================================================================
@router.post("/{exchange_id}/forward-to-instructor", response_model=LabExchangeResponse)
def forward_to_instructor(
    exchange_id: int,
    payload: ExchangeForwardToInstructor,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([UserRole.HOD, UserRole.ADMIN]))
):
    ex = db.query(LabExchangeRequest).filter(LabExchangeRequest.id == exchange_id).first()
    if not ex:
        raise HTTPException(status_code=404, detail="Exchange request not found")
    if not _user_is_involved_hod(current_user, ex):
        raise HTTPException(status_code=403, detail="Only an involved HOD can instruct a Lab Instructor")

    # Enforce Rule 11: Rejected / Cancelled requests NEVER go to Lab Instructor
    if ex.status in [ExchangeStatus.REJECTED_BY_PRINCIPAL, ExchangeStatus.REJECTED_BY_HOD, ExchangeStatus.CANCELLED, ExchangeStatus.COMPLETED]:
        raise HTTPException(
            status_code=400,
            detail=f"Cannot forward request in '{ex.status.value}' status to Lab Instructor."
        )

    # Enforce Rule: Whenever Principal approval is required (Internal OR External), MUST be Approved by Principal first
    if ex.requires_principal_approval and ex.status != ExchangeStatus.APPROVED_BY_PRINCIPAL:
        raise HTTPException(
            status_code=400,
            detail="Waiting for Principal approval. You can only send instructions to the Lab Instructor after the Principal approves."
        )

    instructor = db.query(User).filter(
        User.id == payload.instructor_id, User.role == UserRole.LAB_INSTRUCTOR, User.is_active == True
    ).first()
    if not instructor:
        raise HTTPException(status_code=400, detail="Selected user is not an active Lab Instructor")

    instructions = payload.hod_instructions.strip()
    if len(instructions) < 3:
        raise HTTPException(status_code=400, detail="Please enter clear exchange instructions for the Lab Instructor")

    prev = ex.status.value
    ex.assigned_instructor_id = instructor.id
    ex.forwarded_to_instructor_by_id = current_user.id
    ex.forwarded_to_instructor_at = datetime.utcnow()
    ex.hod_instructions = instructions
    ex.instructor_availability = "Pending"
    ex.status = ExchangeStatus.INSTRUCTOR_CONFIRMATION_PENDING

    origin_details = (
        f"External Institution: {ex.external_institution_name} ({ex.external_department_or_lab}), Ext HOD: {ex.external_hod_name}\n"
        f"Principal Approval: {ex.principal_decision_message or 'Approved by Principal'}"
        if ex.exchange_type == ExchangeType.EXTERNAL
        else f"Internal Exchange: {ex.sending_lab.name if ex.sending_lab else 'Lab'} -> {ex.receiving_lab.name if ex.receiving_lab else 'Lab'}"
    )
    instr_msg = (
        f"[Forwarded to Lab Instructor: {instructor.full_name}]\n"
        f"{origin_details}\n"
        f"Equipment: {ex.equipment_name} (Qty: {ex.quantity}) | Required Date: {ex.required_date}\n"
        f"HOD Instructions ({current_user.full_name}): {instructions}"
    )
    _add_message(db, ex, current_user, instr_msg, action_tag="Forwarded to Lab Instructor", recipient_role="LAB_INSTRUCTOR")
    _add_history(db, ex, current_user, prev, ExchangeStatus.FORWARDED_TO_LAB_INSTRUCTOR.value, f"Forwarded to Lab Instructor ({instructor.full_name})", instructions)
    _add_history(db, ex, current_user, ExchangeStatus.FORWARDED_TO_LAB_INSTRUCTOR.value, ExchangeStatus.INSTRUCTOR_CONFIRMATION_PENDING.value, "Awaiting Lab Instructor Confirmation", instructions)
    db.commit()
    db.refresh(ex)

    create_notification(
        db,
        title=f"Exchange Instruction Assigned: {ex.request_number}",
        message=f"HOD {current_user.full_name} instructed you to coordinate {ex.quantity}x {ex.equipment_name}. Instructions: {instructions}",
        user_id=instructor.id,
        link="/exchange",
    )
    log_audit(db, "FORWARD_EXCHANGE_TO_INSTRUCTOR", "LabExchangeRequest", str(ex.id), current_user, f"Assigned {ex.request_number} to {instructor.full_name}")
    return _format_exchange(ex)


@router.post("/{exchange_id}/instructor-action", response_model=LabExchangeResponse)
def instructor_action(
    exchange_id: int,
    payload: ExchangeInstructorAction,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([UserRole.LAB_INSTRUCTOR, UserRole.ADMIN, UserRole.SERVER]))
):
    ex = db.query(LabExchangeRequest).filter(LabExchangeRequest.id == exchange_id).first()
    if not ex:
        raise HTTPException(status_code=404, detail="Exchange request not found")
    if ex.assigned_instructor_id is None:
        raise HTTPException(status_code=400, detail="This exchange has not been forwarded to a Lab Instructor")
    if ex.assigned_instructor_id != current_user.id and not is_admin_or_server(current_user):
        raise HTTPException(status_code=403, detail="Only the concerned Lab Instructor assigned to this request can update it")

    action = payload.action.strip().lower()
    notes = (payload.notes or "").strip()
    prev = ex.status.value

    if action in ["confirm_available", "accept"]:
        ex.instructor_availability = "Available"
        ex.instructor_confirmed_at = datetime.utcnow()
        ex.instructor_notes = notes or "Equipment confirmed available and exchange instruction accepted."
        ex.status = ExchangeStatus.EXCHANGE_CONFIRMED
        action_label = "Lab Instructor Confirmed Availability & Accepted Exchange"
        tag = "Instructor Confirmed"
    elif action == "report_unavailable":
        if len(notes) < 3:
            raise HTTPException(status_code=400, detail="Please explain why the equipment is unavailable")
        ex.instructor_availability = "Unavailable"
        ex.instructor_notes = notes
        ex.status = ExchangeStatus.ADDITIONAL_INFO_REQUIRED
        action_label = "Lab Instructor Reported Equipment Unavailable"
        tag = "Equipment Unavailable"
    elif action == "clarify":
        if len(notes) < 3:
            raise HTTPException(status_code=400, detail="Please enter clarification details")
        ex.instructor_notes = notes
        ex.status = ExchangeStatus.ADDITIONAL_INFO_REQUIRED
        action_label = "Lab Instructor Requested Clarification"
        tag = "Instructor Clarification"
    elif action == "in_progress":
        ex.instructor_availability = "Available"
        ex.instructor_notes = notes or "Equipment preparation and exchange coordination in progress."
        ex.status = ExchangeStatus.EXCHANGE_IN_PROGRESS
        action_label = "Exchange Marked In Progress by Lab Instructor"
        tag = "Exchange In Progress"
    elif action == "complete":
        ex.instructor_availability = "Available"
        if not ex.instructor_confirmed_at:
            ex.instructor_confirmed_at = datetime.utcnow()
        ex.completed_at = datetime.utcnow()
        ex.instructor_notes = notes or "Equipment exchange completed and handed over."
        ex.status = ExchangeStatus.COMPLETED
        action_label = "Exchange Completed by Lab Instructor"
        tag = "Exchange Completed"
    else:
        raise HTTPException(status_code=400, detail="Invalid instructor action")

    _add_message(db, ex, current_user, f"[{action_label}]\n{ex.instructor_notes}", action_tag=tag, recipient_role="HOD")
    _add_history(db, ex, current_user, prev, ex.status.value, action_label, ex.instructor_notes)
    db.commit()
    db.refresh(ex)

    # Step 7: Notify BOTH HODs (Our HOD + Receiving/External HOD)
    hod_notify_ids = set()
    if ex.our_hod_id:
        hod_notify_ids.add(ex.our_hod_id)
    if ex.forwarded_to_instructor_by_id:
        hod_notify_ids.add(ex.forwarded_to_instructor_by_id)
    hod_notify_ids.add(ex.sender_hod_id)
    if ex.receiving_hod_id:
        hod_notify_ids.add(ex.receiving_hod_id)

    for uid in hod_notify_ids:
        create_notification(
            db,
            title=f"Exchange {ex.status.value}: {ex.request_number}",
            message=f"Lab Instructor {current_user.full_name} updated {ex.equipment_name} ({ex.request_number}) -> {ex.status.value}. {ex.instructor_notes}",
            user_id=uid,
            link="/exchange",
        )

    log_audit(db, "INSTRUCTOR_EXCHANGE_ACTION", "LabExchangeRequest", str(ex.id), current_user, f"{action_label} on {ex.request_number}")
    return _format_exchange(ex)


# ==============================================================================
# SHARED CONVERSATION THREAD & CANCELLATION
# ==============================================================================
@router.post("/{exchange_id}/messages", response_model=LabExchangeResponse)
def post_exchange_message(
    exchange_id: int,
    payload: ExchangeMessageCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles([
            UserRole.ADMIN, UserRole.SERVER, UserRole.HOD,
            UserRole.PRINCIPAL, UserRole.LAB_INSTRUCTOR, UserRole.EXTERNAL_HOD
        ])
    )
):
    ex = db.query(LabExchangeRequest).filter(LabExchangeRequest.id == exchange_id).first()
    if not ex:
        raise HTTPException(status_code=404, detail="Exchange request not found")
    if not _user_can_view_exchange(current_user, ex):
        raise HTTPException(status_code=403, detail="Not authorized to message on this exchange request")
    if not payload.message.strip():
        raise HTTPException(status_code=400, detail="Message cannot be empty")

    _add_message(
        db,
        ex,
        current_user,
        payload.message.strip(),
        action_tag="Message / Reply",
        recipient_role=payload.recipient_role or "ALL",
    )
    db.commit()
    db.refresh(ex)

    # Notify other active participants on this request
    participants = set()
    for uid in [ex.sender_hod_id, ex.receiving_hod_id, ex.our_hod_id, ex.principal_id, ex.assigned_instructor_id]:
        if uid and uid != current_user.id:
            participants.add(uid)
    for uid in participants:
        create_notification(
            db,
            title=f"New Message on {ex.request_number}",
            message=f"{current_user.full_name} ({current_user.role.value}): {payload.message.strip()[:140]}",
            user_id=uid,
            link="/exchange",
        )

    log_audit(db, "EXCHANGE_MESSAGE", "LabExchangeRequest", str(ex.id), current_user, f"Posted message on {ex.request_number}")
    return _format_exchange(ex)


@router.post("/{exchange_id}/cancel", response_model=LabExchangeResponse)
def cancel_exchange(
    exchange_id: int,
    payload: ExchangeCancelRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles([
            UserRole.ADMIN, UserRole.SERVER, UserRole.HOD, UserRole.EXTERNAL_HOD, UserRole.LAB_INSTRUCTOR
        ])
    )
):
    ex = db.query(LabExchangeRequest).filter(LabExchangeRequest.id == exchange_id).first()
    if not ex:
        raise HTTPException(status_code=404, detail="Exchange request not found")
    if (
        ex.sender_hod_id != current_user.id
        and not _user_is_involved_hod(current_user, ex)
        and not is_admin_or_server(current_user)
    ):
        raise HTTPException(status_code=403, detail="Only the requester, involved HOD, or Admin/Server may cancel this exchange")
    if ex.status == ExchangeStatus.COMPLETED:
        raise HTTPException(status_code=400, detail="Completed exchanges cannot be cancelled")

    reason = payload.reason.strip()
    if len(reason) < 3:
        raise HTTPException(status_code=400, detail="Please provide a cancellation reason")

    prev = ex.status.value
    ex.status = ExchangeStatus.CANCELLED
    ex.cancellation_reason = reason
    _add_message(db, ex, current_user, f"[Exchange Cancelled]\n{reason}", action_tag="Cancelled", recipient_role="ALL")
    _add_history(db, ex, current_user, prev, ExchangeStatus.CANCELLED.value, "Exchange Cancelled", reason)
    db.commit()
    db.refresh(ex)

    for uid in [ex.sender_hod_id, ex.receiving_hod_id, ex.our_hod_id, ex.assigned_instructor_id]:
        if uid and uid != current_user.id:
            create_notification(
                db,
                title=f"Exchange Cancelled: {ex.request_number}",
                message=f"{current_user.full_name} cancelled {ex.request_number}. Reason: {reason}",
                user_id=uid,
                link="/exchange",
            )

    log_audit(db, "CANCEL_EXCHANGE", "LabExchangeRequest", str(ex.id), current_user, f"Cancelled {ex.request_number}")
    return _format_exchange(ex)


@router.put("/{exchange_id}", response_model=LabExchangeResponse)
def update_exchange_request(
    exchange_id: int,
    payload: ExchangeUpdateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles([UserRole.ADMIN, UserRole.SERVER, UserRole.HOD, UserRole.EXTERNAL_HOD, UserRole.LAB_INSTRUCTOR])
    )
):
    ex = db.query(LabExchangeRequest).filter(LabExchangeRequest.id == exchange_id).first()
    if not ex:
        raise HTTPException(status_code=404, detail="Exchange request not found")
    if (
        ex.sender_hod_id != current_user.id
        and ex.our_hod_id != current_user.id
        and ex.receiving_hod_id != current_user.id
        and not is_admin_or_server(current_user)
    ):
        raise HTTPException(status_code=403, detail="Only the requester, involved HODs, or Admin/Server may edit this exchange request")
    if ex.status in [
        ExchangeStatus.APPROVED_BY_PRINCIPAL,
        ExchangeStatus.FORWARDED_TO_LAB_INSTRUCTOR,
        ExchangeStatus.EXCHANGE_IN_PROGRESS,
        ExchangeStatus.COMPLETED,
        ExchangeStatus.REJECTED,
        ExchangeStatus.CANCELLED,
    ]:
        raise HTTPException(status_code=400, detail=f"Cannot edit exchange in '{ex.status.value}' status")

    if payload.equipment_name is not None and payload.equipment_name.strip():
        ex.equipment_name = payload.equipment_name.strip()
    if payload.quantity is not None and payload.quantity >= 1:
        ex.quantity = payload.quantity
    if payload.reason is not None and payload.reason.strip():
        ex.reason = payload.reason.strip()
    if payload.additional_message is not None:
        ex.additional_message = payload.additional_message.strip() or None
    if payload.required_date is not None and payload.required_date.strip():
        ex.required_date = payload.required_date.strip()
    if payload.purpose is not None:
        ex.purpose = payload.purpose.strip() or None

    _add_message(
        db, ex, current_user,
        f"[Exchange Details Updated]\nEquipment: {ex.equipment_name} (Qty: {ex.quantity})\nReason: {ex.reason}",
        action_tag="Edited", recipient_role="ALL"
    )
    _add_history(db, ex, current_user, ex.status.value, ex.status.value, "Updated Exchange Request Details", ex.reason)
    db.commit()
    db.refresh(ex)
    log_audit(db, "UPDATE_EXCHANGE", "LabExchangeRequest", str(ex.id), current_user, f"Edited {ex.request_number}")
    return _format_exchange(ex)
