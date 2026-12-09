import uuid
from datetime import datetime
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from sqlalchemy import desc

from app.core.database import get_db
from app.core.permissions import get_current_user, require_roles, verify_lab_access
from app.models.models import (
    Asset, AssetStatus, User, UserRole, FaultReport, RepairJob, Laboratory,
    InventoryHistory, TransferRequest, EWasteItem,
    RepairPurchaseComparison, FundingProposal, EquipmentMovement, EquipmentMovementUpdate,
)
from app.schemas.schemas import (
    ComparisonCreate, FundingProposalCreate, FundingPrincipalDecision,
    FundingExecutePayload, MovementHandoverCreate, MovementStageUpdate, MovementConfirmReturn,
)
from app.services.audit_service import log_audit
from app.services.notification_service import create_notification

router = APIRouter(prefix="/lifecycle", tags=["Equipment Lifecycle, Tracking & Proposals"])


def _deny_external_hod(user: User):
    if user.role == UserRole.EXTERNAL_HOD:
        raise HTTPException(status_code=403, detail="External HOD access is restricted to External Lab Exchange")


def _comparison_to_dict(c: RepairPurchaseComparison) -> dict:
    return {
        "id": c.id,
        "comparison_number": c.comparison_number,
        "asset_id": c.asset_id,
        "asset_code": c.asset.asset_id if c.asset else None,
        "asset_name": c.asset.name if c.asset else None,
        "fault_id": c.fault_id,
        "prepared_by_id": c.prepared_by_id,
        "prepared_by_name": c.prepared_by.full_name if c.prepared_by else "Store In-charge",
        "current_condition": c.current_condition,
        "original_purchase_price": c.original_purchase_price,
        "purchase_date_str": c.purchase_date_str,
        "equipment_age_str": c.equipment_age_str,
        "warranty_status_str": c.warranty_status_str,
        "previous_repair_expenses": c.previous_repair_expenses or 0.0,
        "current_repair_quotation": c.current_repair_quotation or 0.0,
        "spare_parts_cost": c.spare_parts_cost or 0.0,
        "service_charges": c.service_charges or 0.0,
        "transport_charges": c.transport_charges or 0.0,
        "total_repair_cost": c.total_repair_cost or 0.0,
        "estimated_repair_days": c.estimated_repair_days,
        "expected_usable_life_repair": c.expected_usable_life_repair,
        "repair_warranty": c.repair_warranty,
        "repair_notes": c.repair_notes,
        "new_equipment_name": c.new_equipment_name,
        "new_brand_model": c.new_brand_model,
        "new_supplier_name": c.new_supplier_name,
        "new_supplier_contact": c.new_supplier_contact,
        "new_quotation_amount": c.new_quotation_amount or 0.0,
        "new_additional_costs": c.new_additional_costs or 0.0,
        "new_installation_cost": c.new_installation_cost or 0.0,
        "total_new_cost": c.total_new_cost or 0.0,
        "expected_delivery_days": c.expected_delivery_days,
        "new_warranty_duration": c.new_warranty_duration,
        "new_guarantee_duration": c.new_guarantee_duration,
        "new_specs": c.new_specs,
        "new_benefits": c.new_benefits,
        "expected_usable_life_new": c.expected_usable_life_new,
        "new_quotes_json": c.new_quotes_json,
        "quotation_doc_url": c.quotation_doc_url,
        "cost_difference": c.cost_difference or 0.0,
        "recommended_option": c.recommended_option,
        "reason_for_recommendation": c.reason_for_recommendation,
        "technical_justification": c.technical_justification,
        "financial_justification": c.financial_justification,
        "risk_of_continued_repair": c.risk_of_continued_repair,
        "benefits_of_new": c.benefits_of_new,
        "supporting_doc_url": c.supporting_doc_url,
        "created_at": c.created_at,
        "updated_at": c.updated_at,
    }


def _proposal_to_dict(p: FundingProposal) -> dict:
    return {
        "id": p.id,
        "proposal_number": p.proposal_number,
        "comparison_id": p.comparison_id,
        "asset_id": p.asset_id,
        "asset_code": p.asset.asset_id if p.asset else None,
        "fault_id": p.fault_id,
        "department_id": p.department_id,
        "lab_id": p.lab_id,
        "lab_name": p.laboratory.name if p.laboratory else None,
        "prepared_by_id": p.prepared_by_id,
        "prepared_by_name": p.prepared_by.full_name if p.prepared_by else "Store In-charge",
        "equipment_name": p.equipment_name,
        "reason": p.reason,
        "existing_condition": p.existing_condition,
        "original_purchase_info": p.original_purchase_info,
        "supplier_manufacturer_info": p.supplier_manufacturer_info,
        "warranty_guarantee_status": p.warranty_guarantee_status,
        "repair_cost_estimate": p.repair_cost_estimate,
        "new_purchase_estimate": p.new_purchase_estimate,
        "recommended_option": p.recommended_option,
        "amount_requested": p.amount_requested,
        "store_recommendation": p.store_recommendation,
        "hod_comments": p.hod_comments,
        "supporting_doc_url": p.supporting_doc_url,
        "status": p.status,
        "principal_id": p.principal_id,
        "principal_name": p.principal.full_name if p.principal else None,
        "approved_option": p.approved_option,
        "approved_amount": p.approved_amount,
        "principal_remarks": p.principal_remarks,
        "decided_at": p.decided_at,
        "executed_by_id": p.executed_by_id,
        "executed_by_name": p.executed_by.full_name if p.executed_by else None,
        "actual_expenditure": p.actual_expenditure,
        "final_invoice_url": p.final_invoice_url,
        "execution_notes": p.execution_notes,
        "executed_at": p.executed_at,
        "created_at": p.created_at,
        "updated_at": p.updated_at,
    }


def _movement_to_dict(m: EquipmentMovement) -> dict:
    now = datetime.utcnow()
    is_overdue = bool(
        not m.return_confirmed
        and m.expected_return_date is not None
        and m.expected_return_date < now
    )
    overdue_days = (now - m.expected_return_date).days if is_overdue and m.expected_return_date else 0
    return {
        "id": m.id,
        "tracking_id": m.tracking_id,
        "asset_id": m.asset_id,
        "asset_code": m.asset.asset_id if m.asset else None,
        "asset_name": m.asset.name if m.asset else None,
        "serial_number": m.asset.serial_number if m.asset else None,
        "lab_id": m.asset.lab_id if m.asset else m.from_lab_id,
        "movement_type": m.movement_type,
        "from_location": m.from_location,
        "to_location": m.to_location,
        "from_lab_id": m.from_lab_id,
        "to_lab_id": m.to_lab_id,
        "responsible_person": m.responsible_person,
        "handed_over_by_id": m.handed_over_by_id,
        "handed_over_by_name": m.handed_over_by_name,
        "received_by_id": m.received_by_id,
        "received_by_name": m.received_by_name,
        "fault_id": m.fault_id,
        "technician_name": m.technician_name,
        "service_centre_name": m.service_centre_name,
        "service_contact_person": m.service_contact_person,
        "service_address": m.service_address,
        "service_phone": m.service_phone,
        "handover_reason": m.handover_reason,
        "fault_description": m.fault_description,
        "quotation_ref": m.quotation_ref,
        "approval_ref": m.approval_ref,
        "condition_at_handover": m.condition_at_handover,
        "handover_doc_url": m.handover_doc_url,
        "handover_notes": m.handover_notes,
        "handover_at": m.handover_at,
        "expected_return_date": m.expected_return_date,
        "original_expected_return_date": m.original_expected_return_date,
        "return_date_revision_reason": m.return_date_revision_reason,
        "actual_return_at": m.actual_return_at,
        "service_stage": m.service_stage,
        "condition_after_return": m.condition_after_return,
        "work_completed": m.work_completed,
        "actual_repair_cost": m.actual_repair_cost,
        "service_report_url": m.service_report_url,
        "repair_warranty": m.repair_warranty,
        "is_working_confirmed": m.is_working_confirmed,
        "return_confirmed": m.return_confirmed,
        "status": m.status,
        "is_overdue": is_overdue,
        "overdue_days": overdue_days,
        "updates": [
            {
                "id": u.id,
                "user_name": u.user_name,
                "stage": u.stage,
                "notes": u.notes,
                "attachment_url": u.attachment_url,
                "created_at": u.created_at,
            }
            for u in sorted(m.updates, key=lambda x: x.created_at)
        ],
        "created_at": m.created_at,
        "updated_at": m.updated_at,
    }


# ==============================================================================
# PART 8: REPAIR VS NEW EQUIPMENT COST COMPARISON
# ==============================================================================
@router.get("/comparisons")
def list_comparisons(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    _deny_external_hod(current_user)
    rows = db.query(RepairPurchaseComparison).order_by(desc(RepairPurchaseComparison.created_at)).all()
    return [_comparison_to_dict(c) for c in rows]


@router.get("/comparisons/{comp_id}")
def get_comparison(
    comp_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    _deny_external_hod(current_user)
    comp = db.query(RepairPurchaseComparison).filter(RepairPurchaseComparison.id == comp_id).first()
    if not comp:
        raise HTTPException(status_code=404, detail="Cost comparison record not found")
    return _comparison_to_dict(comp)


@router.post("/comparisons")
def create_comparison(
    payload: ComparisonCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([UserRole.SERVER])),
):
    if current_user.role != UserRole.SERVER:
        raise HTTPException(status_code=403, detail="Only Store In-charge (Server) can prepare cost comparisons.")

    asset = None
    if payload.asset_id:
        asset = db.query(Asset).filter(Asset.id == payload.asset_id).first()
        if not asset:
            raise HTTPException(status_code=404, detail="Referenced asset not found")

    total_repair_cost = round(
        (payload.current_repair_quotation or 0.0)
        + (payload.spare_parts_cost or 0.0)
        + (payload.service_charges or 0.0)
        + (payload.transport_charges or 0.0),
        2,
    )
    total_new_cost = round(
        (payload.new_quotation_amount or 0.0)
        + (payload.new_additional_costs or 0.0)
        + (payload.new_installation_cost or 0.0),
        2,
    )
    cost_difference = round(total_new_cost - total_repair_cost, 2)

    comp_num = f"CMP-{datetime.utcnow().strftime('%Y%m')}-{uuid.uuid4().hex[:5].upper()}"
    comp = RepairPurchaseComparison(
        comparison_number=comp_num,
        asset_id=payload.asset_id,
        fault_id=payload.fault_id,
        prepared_by_id=current_user.id,
        current_condition=payload.current_condition or (asset.condition or asset.status.value if asset else None),
        original_purchase_price=payload.original_purchase_price if payload.original_purchase_price is not None else (asset.purchase_cost if asset else None),
        purchase_date_str=payload.purchase_date_str or (asset.purchase_date.strftime("%Y-%m-%d") if asset and asset.purchase_date else None),
        equipment_age_str=payload.equipment_age_str,
        warranty_status_str=payload.warranty_status_str,
        previous_repair_expenses=payload.previous_repair_expenses or 0.0,
        current_repair_quotation=payload.current_repair_quotation or 0.0,
        spare_parts_cost=payload.spare_parts_cost or 0.0,
        service_charges=payload.service_charges or 0.0,
        transport_charges=payload.transport_charges or 0.0,
        total_repair_cost=total_repair_cost,
        estimated_repair_days=payload.estimated_repair_days,
        expected_usable_life_repair=payload.expected_usable_life_repair,
        repair_warranty=payload.repair_warranty,
        repair_notes=payload.repair_notes,
        new_equipment_name=payload.new_equipment_name.strip(),
        new_brand_model=payload.new_brand_model,
        new_supplier_name=payload.new_supplier_name,
        new_supplier_contact=payload.new_supplier_contact,
        new_quotation_amount=payload.new_quotation_amount or 0.0,
        new_additional_costs=payload.new_additional_costs or 0.0,
        new_installation_cost=payload.new_installation_cost or 0.0,
        total_new_cost=total_new_cost,
        expected_delivery_days=payload.expected_delivery_days,
        new_warranty_duration=payload.new_warranty_duration,
        new_guarantee_duration=payload.new_guarantee_duration,
        new_specs=payload.new_specs,
        new_benefits=payload.new_benefits,
        expected_usable_life_new=payload.expected_usable_life_new,
        new_quotes_json=payload.new_quotes_json,
        quotation_doc_url=payload.quotation_doc_url,
        cost_difference=cost_difference,
        recommended_option=payload.recommended_option,
        reason_for_recommendation=payload.reason_for_recommendation.strip(),
        technical_justification=payload.technical_justification,
        financial_justification=payload.financial_justification,
        risk_of_continued_repair=payload.risk_of_continued_repair,
        benefits_of_new=payload.benefits_of_new,
        supporting_doc_url=payload.supporting_doc_url,
    )
    db.add(comp)
    db.commit()
    db.refresh(comp)

    log_audit(db, "CREATE_COST_COMPARISON", "RepairPurchaseComparison", str(comp.id), current_user, f"Prepared comparison {comp_num}: {comp.recommended_option}")
    return _comparison_to_dict(comp)


# ==============================================================================
# PART 9: PRINCIPAL FUNDING & PURCHASE/REPAIR PROPOSALS
# ==============================================================================
@router.get("/proposals")
def list_proposals(
    status_filter: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    _deny_external_hod(current_user)
    query = db.query(FundingProposal)
    if status_filter:
        query = query.filter(FundingProposal.status == status_filter)
    rows = query.order_by(desc(FundingProposal.created_at)).all()
    return [_proposal_to_dict(p) for p in rows]


@router.post("/proposals")
def create_funding_proposal(
    payload: FundingProposalCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([UserRole.SERVER])),
):
    if current_user.role != UserRole.SERVER:
        raise HTTPException(status_code=403, detail="Only Store In-charge (Server) can submit funding proposals.")

    comp = None
    if payload.comparison_id:
        comp = db.query(RepairPurchaseComparison).filter(RepairPurchaseComparison.id == payload.comparison_id).first()
    asset = None
    if payload.asset_id:
        asset = db.query(Asset).filter(Asset.id == payload.asset_id).first()

    prop_num = f"PROP-{datetime.utcnow().strftime('%Y%m')}-{uuid.uuid4().hex[:5].upper()}"
    proposal = FundingProposal(
        proposal_number=prop_num,
        comparison_id=payload.comparison_id,
        asset_id=payload.asset_id or (comp.asset_id if comp else None),
        fault_id=payload.fault_id or (comp.fault_id if comp else None),
        department_id=payload.department_id or (asset.department_id if asset else 1),
        lab_id=payload.lab_id or (asset.lab_id if asset else None),
        prepared_by_id=current_user.id,
        equipment_name=payload.equipment_name.strip(),
        reason=payload.reason.strip(),
        existing_condition=payload.existing_condition or (comp.current_condition if comp else (asset.condition if asset else None)),
        original_purchase_info=payload.original_purchase_info or (
            f"INR {asset.purchase_cost} on {asset.purchase_date.strftime('%Y-%m-%d')}" if asset and asset.purchase_date else None
        ),
        supplier_manufacturer_info=payload.supplier_manufacturer_info or (
            f"{asset.supplier_name or asset.manufacturer or 'N/A'}" if asset else None
        ),
        warranty_guarantee_status=payload.warranty_guarantee_status or (comp.warranty_status_str if comp else None),
        repair_cost_estimate=payload.repair_cost_estimate if payload.repair_cost_estimate is not None else (comp.total_repair_cost if comp else None),
        new_purchase_estimate=payload.new_purchase_estimate if payload.new_purchase_estimate is not None else (comp.total_new_cost if comp else None),
        recommended_option=payload.recommended_option,
        amount_requested=payload.amount_requested,
        store_recommendation=payload.store_recommendation.strip(),
        hod_comments=payload.hod_comments,
        supporting_doc_url=payload.supporting_doc_url or (comp.supporting_doc_url if comp else None),
        status="Pending Principal Approval",
    )
    db.add(proposal)
    db.commit()
    db.refresh(proposal)

    create_notification(
        db,
        title=f"Funding Proposal {prop_num} Awaiting Approval",
        message=f"Store In-charge submitted proposal for {proposal.equipment_name} (INR {proposal.amount_requested:,.2f} - {proposal.recommended_option}).",
        role=UserRole.PRINCIPAL,
        link="/lifecycle",
    )
    create_notification(
        db,
        title=f"Funding Proposal {prop_num} Submitted",
        message=f"Proposal for {proposal.equipment_name} sent to Principal for financial sanction.",
        role=UserRole.HOD,
        link="/lifecycle",
    )
    log_audit(db, "CREATE_FUNDING_PROPOSAL", "FundingProposal", str(proposal.id), current_user, f"Submitted proposal {prop_num}")
    return _proposal_to_dict(proposal)


@router.post("/proposals/{prop_id}/principal-decision")
def principal_decide_proposal(
    prop_id: int,
    payload: FundingPrincipalDecision,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([UserRole.PRINCIPAL])),
):
    if current_user.role != UserRole.PRINCIPAL:
        raise HTTPException(status_code=403, detail="Only Principal can approve or reject funding proposals.")

    proposal = db.query(FundingProposal).filter(FundingProposal.id == prop_id).first()
    if not proposal:
        raise HTTPException(status_code=404, detail="Funding proposal not found")

    proposal.status = payload.decision.strip()
    proposal.principal_id = current_user.id
    proposal.approved_option = payload.approved_option or payload.decision.strip()
    proposal.approved_amount = payload.approved_amount if payload.approved_amount is not None else (
        proposal.amount_requested if "Approved" in payload.decision else 0.0
    )
    proposal.principal_remarks = payload.principal_remarks
    proposal.decided_at = datetime.utcnow()
    db.commit()
    db.refresh(proposal)

    create_notification(
        db,
        title=f"Principal Decision on {proposal.proposal_number}: {proposal.status}",
        message=f"Proposal for {proposal.equipment_name} updated to '{proposal.status}' (Approved INR {(proposal.approved_amount or 0):,.2f}).",
        role=UserRole.SERVER,
        link="/lifecycle",
    )
    create_notification(
        db,
        title=f"Proposal {proposal.proposal_number} {proposal.status}",
        message=f"Principal decision recorded for {proposal.equipment_name}.",
        role=UserRole.HOD,
        link="/lifecycle",
    )
    log_audit(db, "PRINCIPAL_FUNDING_DECISION", "FundingProposal", str(proposal.id), current_user, f"{proposal.proposal_number} -> {proposal.status}")
    return _proposal_to_dict(proposal)


@router.post("/proposals/{prop_id}/execute")
def execute_approved_proposal(
    prop_id: int,
    payload: FundingExecutePayload,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([UserRole.SERVER])),
):
    if current_user.role != UserRole.SERVER:
        raise HTTPException(status_code=403, detail="Only Store In-charge (Server) can execute approved funding proposals.")

    proposal = db.query(FundingProposal).filter(FundingProposal.id == prop_id).first()
    if not proposal:
        raise HTTPException(status_code=404, detail="Funding proposal not found")

    if "Approved" not in (proposal.status or ""):
        raise HTTPException(status_code=400, detail="Execution is blocked until Principal approval is granted.")

    proposal.executed_by_id = current_user.id
    proposal.actual_expenditure = payload.actual_expenditure
    proposal.final_invoice_url = payload.final_invoice_url
    proposal.execution_notes = payload.execution_notes
    proposal.executed_at = datetime.utcnow()
    proposal.status = "Executed"
    db.commit()
    db.refresh(proposal)

    create_notification(
        db,
        title=f"Funding Proposal {proposal.proposal_number} Executed",
        message=f"Store In-charge recorded execution & final invoice for {proposal.equipment_name}.",
        role=UserRole.PRINCIPAL,
        link="/lifecycle",
    )
    log_audit(db, "EXECUTE_FUNDING_PROPOSAL", "FundingProposal", str(proposal.id), current_user, f"Executed {proposal.proposal_number}")
    return _proposal_to_dict(proposal)


# ==============================================================================
# PART 11: EQUIPMENT TRACKING, SERVICE HANDOVER & MOVEMENT MANAGEMENT
# ==============================================================================
@router.get("/movements")
def list_movements(
    status: Optional[str] = Query(None),
    asset_id: Optional[int] = Query(None),
    overdue_only: bool = Query(False),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    _deny_external_hod(current_user)
    query = db.query(EquipmentMovement)
    if asset_id:
        query = query.filter(EquipmentMovement.asset_id == asset_id)
    if status:
        query = query.filter(EquipmentMovement.status == status)

    rows = query.order_by(desc(EquipmentMovement.handover_at)).all()
    items = [_movement_to_dict(m) for m in rows]
    if overdue_only:
        items = [x for x in items if x["is_overdue"]]

    all_movements = db.query(EquipmentMovement).all()
    all_dicts = [_movement_to_dict(m) for m in all_movements]
    summary = {
        "total_movements": len(all_dicts),
        "sent_for_repair": sum(1 for x in all_dicts if not x["return_confirmed"] and x["status"] in ("Sent for Repair", "At Service Centre", "With Technician")),
        "under_maintenance": sum(1 for x in all_dicts if not x["return_confirmed"] and x["service_stage"] in ("Under Inspection", "Awaiting Spare Parts", "Repair in Progress")),
        "ready_for_return": sum(1 for x in all_dicts if not x["return_confirmed"] and x["service_stage"] == "Ready for Return"),
        "returned": sum(1 for x in all_dicts if x["return_confirmed"]),
        "overdue_count": sum(1 for x in all_dicts if x["is_overdue"]),
    }
    return {"summary": summary, "items": items}


@router.get("/movements/overdue-check")
def check_overdue_movements(
    notify: bool = Query(False),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    _deny_external_hod(current_user)
    open_movements = db.query(EquipmentMovement).filter(EquipmentMovement.return_confirmed == False).all()
    now = datetime.utcnow()
    overdue = []
    for m in open_movements:
        if m.expected_return_date and m.expected_return_date < now:
            d = _movement_to_dict(m)
            overdue.append(d)
            if notify:
                create_notification(
                    db,
                    title=f"Overdue Return Alert: {m.tracking_id}",
                    message=f"{m.asset.name if m.asset else 'Equipment'} handed over to {m.to_location} is overdue by {d['overdue_days']} day(s). Physical return confirmation required.",
                    role=UserRole.SERVER,
                    link="/lifecycle",
                )
    return {"overdue_count": len(overdue), "items": overdue}


@router.post("/movements/handover")
def create_movement_handover(
    payload: MovementHandoverCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([UserRole.SERVER, UserRole.ADMIN, UserRole.LAB_INSTRUCTOR, UserRole.TECHNICIAN])),
):
    asset = db.query(Asset).filter(Asset.id == payload.asset_id).first()
    if not asset:
        raise HTTPException(status_code=404, detail="Equipment not found")
    if not verify_lab_access(current_user, asset.lab_id, db):
        raise HTTPException(status_code=403, detail="Not authorized for this laboratory")

    tracking_id = f"TRK-{datetime.utcnow().strftime('%Y%m%d')}-{uuid.uuid4().hex[:4].upper()}"
    source_loc = payload.from_location or (asset.laboratory.name if asset.laboratory else f"Lab {asset.lab_id}")

    movement_status = "Sent for Repair"
    new_location_status = "At Technician / Service Centre"
    if "Warranty" in payload.movement_type:
        movement_status = "Sent for Repair"
        new_location_status = "Sent for Warranty Service"
    elif "Lab Transfer" in payload.movement_type:
        movement_status = "In Transit"
        new_location_status = "Transferred to Another Lab"
    elif "Store" in payload.movement_type:
        movement_status = "Returned to Store"
        new_location_status = "Available in Store"

    movement = EquipmentMovement(
        tracking_id=tracking_id,
        asset_id=asset.id,
        movement_type=payload.movement_type,
        from_location=source_loc,
        to_location=payload.to_location.strip(),
        from_lab_id=payload.from_lab_id or asset.lab_id,
        to_lab_id=payload.to_lab_id,
        responsible_person=payload.responsible_person or payload.technician_name or payload.service_centre_name,
        handed_over_by_id=current_user.id,
        handed_over_by_name=current_user.full_name,
        fault_id=payload.fault_id,
        technician_name=payload.technician_name,
        service_centre_name=payload.service_centre_name,
        service_contact_person=payload.service_contact_person,
        service_address=payload.service_address,
        service_phone=payload.service_phone,
        handover_reason=payload.handover_reason.strip(),
        fault_description=payload.fault_description,
        quotation_ref=payload.quotation_ref,
        approval_ref=payload.approval_ref,
        condition_at_handover=payload.condition_at_handover or asset.condition or asset.status.value,
        handover_doc_url=payload.handover_doc_url,
        handover_notes=payload.handover_notes,
        expected_return_date=payload.expected_return_date,
        original_expected_return_date=payload.expected_return_date,
        service_stage="Handed Over",
        status=movement_status,
        return_confirmed=False,
    )
    db.add(movement)
    db.flush()

    update_entry = EquipmentMovementUpdate(
        movement_id=movement.id,
        user_id=current_user.id,
        user_name=current_user.full_name,
        stage="Handed Over",
        notes=f"Handed over from {source_loc} to {payload.to_location}. Reason: {payload.handover_reason}",
    )
    db.add(update_entry)

    prev_loc = asset.location_status or source_loc
    asset.previous_location = prev_loc
    asset.location_status = new_location_status
    asset.current_custodian = movement.responsible_person or payload.to_location
    asset.last_movement_at = datetime.utcnow()
    asset.expected_return_date = payload.expected_return_date
    if "Repair" in payload.movement_type or "Service" in payload.movement_type:
        asset.status = AssetStatus.UNDER_REPAIR
        asset.condition = "Under Maintenance"
    if "Lab Transfer" in payload.movement_type and payload.to_lab_id:
        asset.lab_id = payload.to_lab_id
        asset.location_status = "Assigned to Laboratory"
        movement.return_confirmed = True
        movement.status = "Completed"
        movement.actual_return_at = datetime.utcnow()

    db.add(InventoryHistory(
        asset_id=asset.id,
        user_id=current_user.id,
        action=f"Movement: {payload.movement_type}",
        previous_status=prev_loc,
        new_status=asset.location_status,
        reason=f"[{tracking_id}] {payload.handover_reason} -> {payload.to_location}",
    ))

    db.commit()
    db.refresh(movement)

    create_notification(
        db,
        title=f"Equipment Movement {tracking_id}",
        message=f"{asset.name} ({asset.asset_id}) handed over from {source_loc} to {payload.to_location}.",
        role=UserRole.SERVER,
        link="/lifecycle",
    )
    create_notification(
        db,
        title=f"Equipment Handover Logged ({tracking_id})",
        message=f"{asset.name} moved to {payload.to_location} ({payload.movement_type}).",
        role=UserRole.HOD,
        link="/lifecycle",
    )
    log_audit(db, "CREATE_MOVEMENT", "EquipmentMovement", str(movement.id), current_user, f"{tracking_id}: {asset.asset_id} -> {payload.to_location}")
    return _movement_to_dict(movement)


@router.put("/movements/{movement_id}/update")
def update_movement_stage(
    movement_id: int,
    payload: MovementStageUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([UserRole.SERVER, UserRole.TECHNICIAN, UserRole.ADMIN])),
):
    movement = db.query(EquipmentMovement).filter(EquipmentMovement.id == movement_id).first()
    if not movement:
        raise HTTPException(status_code=404, detail="Movement tracking record not found")
    if movement.return_confirmed:
        raise HTTPException(status_code=400, detail="Return has already been physically confirmed for this movement.")

    note_parts = []
    if payload.notes:
        note_parts.append(payload.notes.strip())

    if payload.expected_return_date and payload.expected_return_date != movement.expected_return_date:
        if not movement.original_expected_return_date:
            movement.original_expected_return_date = movement.expected_return_date
        movement.expected_return_date = payload.expected_return_date
        movement.return_date_revision_reason = payload.return_date_revision_reason or "Expected return date revised"
        if movement.asset:
            movement.asset.expected_return_date = payload.expected_return_date
        note_parts.append(f"Expected return date updated to {payload.expected_return_date.strftime('%Y-%m-%d')} ({movement.return_date_revision_reason})")

    movement.service_stage = payload.service_stage.strip()
    if payload.service_stage in ("Ready for Return", "Delayed"):
        movement.status = payload.service_stage
    elif payload.service_stage != "Returned to Lab":
        movement.status = "At Service Centre"

    db.add(EquipmentMovementUpdate(
        movement_id=movement.id,
        user_id=current_user.id,
        user_name=current_user.full_name,
        stage=movement.service_stage,
        notes=" | ".join(note_parts) if note_parts else f"Stage updated to {movement.service_stage}",
        attachment_url=payload.attachment_url,
    ))
    db.commit()
    db.refresh(movement)

    create_notification(
        db,
        title=f"Repair Tracking Update: {movement.tracking_id}",
        message=f"{movement.asset.name if movement.asset else 'Equipment'} stage updated to '{movement.service_stage}'.",
        role=UserRole.SERVER,
        link="/lifecycle",
    )
    log_audit(db, "UPDATE_MOVEMENT_STAGE", "EquipmentMovement", str(movement.id), current_user, f"{movement.tracking_id} -> {movement.service_stage}")
    return _movement_to_dict(movement)


@router.post("/movements/{movement_id}/confirm-return")
def confirm_physical_return(
    movement_id: int,
    payload: MovementConfirmReturn,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([UserRole.SERVER, UserRole.LAB_INSTRUCTOR, UserRole.ADMIN])),
):
    movement = db.query(EquipmentMovement).filter(EquipmentMovement.id == movement_id).first()
    if not movement:
        raise HTTPException(status_code=404, detail="Movement tracking record not found")
    if movement.return_confirmed:
        raise HTTPException(status_code=400, detail="Return has already been physically confirmed.")

    asset = movement.asset
    movement.received_by_id = current_user.id
    movement.received_by_name = payload.received_by_name or current_user.full_name
    movement.condition_after_return = payload.condition_after_return
    movement.work_completed = payload.work_completed.strip()
    movement.actual_repair_cost = payload.actual_repair_cost
    movement.service_report_url = payload.service_report_url
    movement.repair_warranty = payload.repair_warranty
    movement.is_working_confirmed = payload.is_working_confirmed
    movement.return_confirmed = True
    movement.actual_return_at = datetime.utcnow()
    movement.service_stage = "Returned to Lab"
    movement.status = "Returned"

    if asset:
        asset.previous_location = movement.to_location
        if payload.to_lab_id:
            asset.lab_id = payload.to_lab_id
        asset.location_status = payload.destination_location or "Assigned to Laboratory"
        asset.current_custodian = movement.received_by_name
        asset.last_movement_at = datetime.utcnow()
        asset.expected_return_date = None
        asset.condition = payload.condition_after_return
        if payload.condition_after_return == "Working" and payload.is_working_confirmed:
            asset.status = AssetStatus.WORKING
        elif payload.condition_after_return == "Beyond Repair":
            asset.status = AssetStatus.DAMAGED
        elif payload.condition_after_return in ("Under Observation", "Repair Unsuccessful"):
            asset.status = AssetStatus.FAULT_REPORTED

        db.add(InventoryHistory(
            asset_id=asset.id,
            user_id=current_user.id,
            action="Physical Return Confirmed",
            previous_status=movement.to_location,
            new_status=asset.location_status,
            reason=f"[{movement.tracking_id}] Returned ({payload.condition_after_return}). Work: {payload.work_completed}",
        ))

    db.add(EquipmentMovementUpdate(
        movement_id=movement.id,
        user_id=current_user.id,
        user_name=current_user.full_name,
        stage="Returned to Lab",
        notes=f"Physical return confirmed by {movement.received_by_name}. Condition: {payload.condition_after_return}. Work: {payload.work_completed}",
        attachment_url=payload.service_report_url,
    ))
    db.commit()
    db.refresh(movement)

    create_notification(
        db,
        title=f"Equipment Returned: {movement.tracking_id}",
        message=f"{asset.name if asset else 'Equipment'} physically returned and confirmed by {movement.received_by_name} ({payload.condition_after_return}).",
        role=UserRole.SERVER,
        link="/lifecycle",
    )
    create_notification(
        db,
        title=f"Equipment Return Confirmed: {movement.tracking_id}",
        message=f"{asset.name if asset else 'Equipment'} returned to {asset.location_status if asset else 'Lab'}.",
        role=UserRole.HOD,
        link="/lifecycle",
    )
    log_audit(db, "CONFIRM_MOVEMENT_RETURN", "EquipmentMovement", str(movement.id), current_user, f"{movement.tracking_id} returned ({payload.condition_after_return})")
    return _movement_to_dict(movement)


@router.get("/assets/{asset_id}/timeline")
def get_asset_chronological_timeline(
    asset_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    _deny_external_hod(current_user)
    asset = db.query(Asset).filter(Asset.id == asset_id).first()
    if not asset:
        raise HTTPException(status_code=404, detail="Asset not found")
    if not verify_lab_access(current_user, asset.lab_id, db):
        raise HTTPException(status_code=403, detail="Not authorized for this laboratory")

    events = []
    if asset.purchase_date:
        events.append({
            "timestamp": asset.purchase_date.isoformat(),
            "category": "Purchase",
            "title": "Equipment Purchased",
            "details": f"Purchased from {asset.supplier_name or asset.manufacturer or 'Supplier'} (INR {asset.purchase_cost or 0:,.2f})",
            "actor": "Central Store",
        })

    for h in db.query(InventoryHistory).filter(InventoryHistory.asset_id == asset.id).all():
        events.append({
            "timestamp": h.timestamp.isoformat() if h.timestamp else "",
            "category": "Inventory",
            "title": h.action,
            "details": h.reason,
            "actor": h.user.full_name if h.user else "System",
        })

    for f in db.query(FaultReport).filter(FaultReport.asset_id == asset.id).all():
        events.append({
            "timestamp": f.created_at.isoformat() if f.created_at else "",
            "category": "Fault / Repair",
            "title": f"Fault Reported ({f.condition_reported or (f.priority.value if f.priority else 'Medium')})",
            "details": f.description,
            "actor": f.reported_by.full_name if f.reported_by else "Staff",
        })

    for m in db.query(EquipmentMovement).filter(EquipmentMovement.asset_id == asset.id).all():
        events.append({
            "timestamp": m.handover_at.isoformat() if m.handover_at else "",
            "category": "Movement",
            "title": f"{m.movement_type} ({m.tracking_id})",
            "details": f"{m.from_location} -> {m.to_location} | Stage: {m.service_stage} | Status: {m.status}",
            "actor": m.handed_over_by_name or "Staff",
        })
        if m.actual_return_at:
            events.append({
                "timestamp": m.actual_return_at.isoformat(),
                "category": "Return",
                "title": f"Returned ({m.tracking_id})",
                "details": f"Condition: {m.condition_after_return}. Work: {m.work_completed or 'Completed'}",
                "actor": m.received_by_name or "Staff",
            })

    for ew in db.query(EWasteItem).filter(EWasteItem.asset_id == asset.id).all():
        ew_ts = ew.recommended_date or ew.created_at
        events.append({
            "timestamp": ew_ts.isoformat() if ew_ts else "",
            "category": "E-Waste",
            "title": f"E-Waste Status: {ew.status.value}",
            "details": ew.reason_for_condemnation,
            "actor": ew.recommended_by.full_name if ew.recommended_by else "Staff",
        })

    events.sort(key=lambda e: e["timestamp"] or "", reverse=True)
    return {"asset_id": asset.id, "asset_code": asset.asset_id, "asset_name": asset.name, "events": events}
