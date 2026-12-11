import uuid
from datetime import datetime
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from sqlalchemy import desc

from app.core.database import get_db
from app.core.permissions import get_current_user, require_roles, verify_lab_access
from app.models.models import (
    Asset, AssetStatus, User, UserRole, FaultReport, FaultStatus, RepairJob, RepairPartItem,
    AssetTelemetry, Laboratory, InventoryHistory, TransferRequest, EWasteItem,
    PurchaseRequest, PurchaseStatus, PurchaseRequestType, GoodsReceiptRecord,
    RepairPurchaseComparison, FundingProposal, EquipmentMovement, EquipmentMovementUpdate,
)
from app.schemas.schemas import (
    ComparisonCreate, FundingProposalCreate, FundingProposalUpdate, FundingPrincipalDecision,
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


@router.put("/comparisons/{comparison_id}")
def update_comparison(
    comparison_id: int,
    payload: ComparisonCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([UserRole.SERVER, UserRole.ADMIN])),
):
    comp = db.query(RepairPurchaseComparison).filter(RepairPurchaseComparison.id == comparison_id).first()
    if not comp:
        raise HTTPException(status_code=404, detail="Cost comparison not found")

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

    if payload.asset_id is not None:
        comp.asset_id = payload.asset_id
    comp.current_repair_quotation = payload.current_repair_quotation or 0.0
    comp.spare_parts_cost = payload.spare_parts_cost or 0.0
    comp.service_charges = payload.service_charges or 0.0
    comp.transport_charges = payload.transport_charges or 0.0
    comp.total_repair_cost = total_repair_cost
    comp.estimated_repair_days = payload.estimated_repair_days
    comp.new_equipment_name = payload.new_equipment_name.strip()
    comp.new_supplier_name = payload.new_supplier_name
    comp.new_quotation_amount = payload.new_quotation_amount or 0.0
    comp.new_additional_costs = payload.new_additional_costs or 0.0
    comp.new_installation_cost = payload.new_installation_cost or 0.0
    comp.total_new_cost = total_new_cost
    comp.cost_difference = cost_difference
    comp.recommended_option = payload.recommended_option
    comp.reason_for_recommendation = payload.reason_for_recommendation.strip()
    db.commit()
    db.refresh(comp)
    log_audit(db, "UPDATE_COST_COMPARISON", "RepairPurchaseComparison", str(comp.id), current_user, f"Edited comparison {comp.comparison_number}")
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


@router.put("/proposals/{proposal_id}")
def update_funding_proposal(
    proposal_id: int,
    payload: FundingProposalUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([UserRole.SERVER, UserRole.ADMIN])),
):
    proposal = db.query(FundingProposal).filter(FundingProposal.id == proposal_id).first()
    if not proposal:
        raise HTTPException(status_code=404, detail="Proposal not found")
    if proposal.status not in [
        "Pending Principal Approval",
        "Additional Information Required",
        "Revised Quotation Requested",
    ]:
        raise HTTPException(status_code=400, detail=f"Cannot edit proposal in '{proposal.status}' status")

    if payload.equipment_name is not None and payload.equipment_name.strip():
        proposal.equipment_name = payload.equipment_name.strip()
    if payload.reason is not None and payload.reason.strip():
        proposal.reason = payload.reason.strip()
    if payload.existing_condition is not None:
        proposal.existing_condition = payload.existing_condition
    if payload.recommended_option is not None and payload.recommended_option.strip():
        proposal.recommended_option = payload.recommended_option.strip()
    if payload.amount_requested is not None:
        proposal.amount_requested = payload.amount_requested
    if payload.store_recommendation is not None and payload.store_recommendation.strip():
        proposal.store_recommendation = payload.store_recommendation.strip()
    if payload.hod_comments is not None:
        proposal.hod_comments = payload.hod_comments.strip() or None
    proposal.status = "Pending Principal Approval"

    db.commit()
    db.refresh(proposal)
    log_audit(db, "UPDATE_FUNDING_PROPOSAL", "FundingProposal", str(proposal.id), current_user, f"Edited proposal {proposal.proposal_number}")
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


def _compute_tracker_coverage(available: Optional[bool], end_date: Optional[datetime], label: str) -> dict:
    if available is False:
        return {"status": f"No {label}", "days": None, "expiring_soon": False}
    if not end_date:
        return {"status": "Not Recorded", "days": None, "expiring_soon": False}
    delta_days = (end_date - datetime.utcnow()).days
    if delta_days < 0:
        return {"status": "Expired", "days": delta_days, "expiring_soon": False}
    if delta_days <= 30:
        return {"status": "Expiring Soon", "days": delta_days, "expiring_soon": True}
    return {"status": "Active", "days": delta_days, "expiring_soon": False}


def _is_asset_unused_in_store(asset: Asset) -> bool:
    loc = (asset.location_status or "").strip().lower()
    cust = (asset.current_custodian or "").strip().lower()
    spot = (asset.location_in_lab or "").strip().lower()
    unused_loc_keywords = (
        "available in store",
        "stored in central store",
        "central store",
        "not used",
        "unused",
        "delivered to institution",
        "awaiting inspection",
        "inspection completed",
        "installation pending",
    )
    if any(k in loc for k in unused_loc_keywords):
        return True
    if "central store" in cust or "store stock" in cust:
        return True
    if "central store" in spot or "store reserve" in spot:
        return True
    return False


@router.get("/server-item-tracker")
def get_server_item_lifecycle_tracker(
    filter_mode: Optional[str] = Query(
        "all",
        description="Filter: all | used | unused | purchased | purchased_used | purchased_unused | needs_repair | repaired | under_warranty",
    ),
    search: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles([UserRole.SERVER, UserRole.ADMIN, UserRole.HOD, UserRole.PRINCIPAL])
    ),
):
    """
    Comprehensive Server / Store In-charge Purchase Usage, Repair & Replacement Item Tracker:
    - How many items already purchased vs should purchase
    - Out of purchased items & overall items: how many used vs still not used (in store)
    - How many repaired vs still need repair
    - Per-item details: company/brand/supplier, warranty status, repair count, parts changed / replacements,
      what part was repaired, and what part is currently not working.
    """
    _deny_external_hod(current_user)

    assets = (
        db.query(Asset)
        .filter(Asset.is_active == True, Asset.status != AssetStatus.RETIRED)
        .order_by(Asset.id.asc())
        .all()
    )
    retired_assets_count = (
        db.query(Asset)
        .filter((Asset.is_active == False) | (Asset.status == AssetStatus.RETIRED))
        .count()
    )
    purchase_requests = db.query(PurchaseRequest).order_by(desc(PurchaseRequest.created_at)).all()
    all_faults = db.query(FaultReport).order_by(desc(FaultReport.created_at)).all()
    all_movements = db.query(EquipmentMovement).order_by(desc(EquipmentMovement.handover_at)).all()
    all_history = db.query(InventoryHistory).order_by(desc(InventoryHistory.timestamp)).all()
    all_transfers = db.query(TransferRequest).order_by(desc(TransferRequest.created_at)).all()
    all_telemetry = db.query(AssetTelemetry).all()

    faults_by_asset = {}
    for f in all_faults:
        if f.asset_id:
            faults_by_asset.setdefault(f.asset_id, []).append(f)

    movements_by_asset = {}
    for m in all_movements:
        if m.asset_id:
            movements_by_asset.setdefault(m.asset_id, []).append(m)

    history_by_asset = {}
    for h in all_history:
        if h.asset_id:
            history_by_asset.setdefault(h.asset_id, []).append(h)

    transfers_by_asset = {}
    for t in all_transfers:
        if t.asset_id:
            transfers_by_asset.setdefault(t.asset_id, []).append(t)

    telemetry_by_asset = {t.asset_id: t for t in all_telemetry if t.asset_id}

    purchases_by_asset = {}
    purchased_statuses = {
        PurchaseStatus.ORDERED,
        PurchaseStatus.PARTIALLY_RECEIVED,
        PurchaseStatus.RECEIVED,
        PurchaseStatus.PROCURED,
        PurchaseStatus.COMPLETED,
        PurchaseStatus.CLOSED,
    }
    to_purchase_statuses = {
        PurchaseStatus.DRAFT,
        PurchaseStatus.SUBMITTED,
        PurchaseStatus.SUBMITTED_TO_HOD,
        PurchaseStatus.PENDING_APPROVAL,
        PurchaseStatus.HOD_APPROVED,
        PurchaseStatus.SUBMITTED_TO_PRINCIPAL,
        PurchaseStatus.UNDER_REVIEW,
        PurchaseStatus.MORE_INFO_REQUESTED,
        PurchaseStatus.PRINCIPAL_APPROVED,
        PurchaseStatus.APPROVED,
        PurchaseStatus.PURCHASE_AUTHORIZED,
        PurchaseStatus.AWAITING_PROCUREMENT,
    }
    for pr in purchase_requests:
        if pr.linked_asset_id:
            purchases_by_asset.setdefault(pr.linked_asset_id, []).append(pr)

    # Pre-index assets by PO / Purchase Reference for matching PurchaseRequests -> Asset Usage
    assets_by_po = {}
    assets_by_pr_num = {}
    for a in assets:
        if a.po_or_invoice_number:
            assets_by_po.setdefault(a.po_or_invoice_number.strip(), []).append(a)
        if a.purchase_ref_number:
            assets_by_pr_num.setdefault(a.purchase_ref_number.strip(), []).append(a)

    all_tracked_items = []

    used_assets_count = 0
    unused_assets_count = 0
    purchased_assets_total = 0
    purchased_used_count = 0
    purchased_unused_count = 0
    purchased_in_repair_count = 0
    repaired_items_count = 0
    total_repairs_completed = 0
    needs_repair_count = 0
    under_warranty_count = 0
    total_parts_changed = 0
    total_replacements_changed = 0

    completed_fault_statuses = {
        FaultStatus.RESOLVED,
        FaultStatus.CLOSED,
        FaultStatus.AWAITING_VERIFICATION,
    }
    open_fault_exclusions = {
        FaultStatus.RESOLVED,
        FaultStatus.CLOSED,
        FaultStatus.REJECTED,
    }

    for asset in assets:
        asset_faults = faults_by_asset.get(asset.id, [])
        asset_movements = movements_by_asset.get(asset.id, [])
        asset_history = history_by_asset.get(asset.id, [])
        asset_transfers = transfers_by_asset.get(asset.id, [])
        asset_prs = purchases_by_asset.get(asset.id, [])
        telemetry = telemetry_by_asset.get(asset.id)

        is_unused = _is_asset_unused_in_store(asset)
        usage_status = "Not Used (In Store)" if is_unused else "Used (In Lab)"
        if is_unused:
            unused_assets_count += 1
        else:
            used_assets_count += 1

        # Determine if tied to a tracked purchase / PO / invoice
        has_po_pr_link = bool(
            asset.po_or_invoice_number
            or asset.purchase_ref_number
            or any(pr.status in purchased_statuses or (pr.quantity_received or 0) > 0 for pr in asset_prs)
        )
        purchase_ref = (
            asset.po_or_invoice_number
            or asset.purchase_ref_number
            or next(
                (pr.po_number or pr.request_number for pr in asset_prs if pr.po_number or pr.request_number),
                None,
            )
        )

        # Warranty & Guarantee calculation
        w_cov = _compute_tracker_coverage(asset.warranty_available, asset.warranty_expiry, "Warranty")
        g_cov = _compute_tracker_coverage(asset.guarantee_available, asset.guarantee_end_date, "Guarantee")
        if w_cov["status"] in ("Active", "Expiring Soon"):
            under_warranty_count += 1

        # Repairs completed & parts repaired/changed
        repair_count = 0
        counted_fault_ids = set()
        repaired_parts = []
        non_working_parts = []
        parts_changed_count = 0
        replacement_count = 0
        repair_history_entries = []

        for f in asset_faults:
            rj = f.repair_job
            f_is_done = (
                f.status in completed_fault_statuses
                or (rj is not None and (rj.is_verified or rj.completion_time is not None or rj.status in completed_fault_statuses))
            )
            f_is_open = f.status not in open_fault_exclusions

            if f_is_done:
                repair_count += 1
                counted_fault_ids.add(f.id)
                parts_for_this_repair = []
                if rj and rj.parts_used:
                    for p in rj.parts_used:
                        qty = p.quantity or 1
                        parts_changed_count += qty
                        part_entry = {
                            "part_name": p.part_name,
                            "part_number": p.part_number,
                            "quantity": qty,
                            "unit_cost": p.unit_cost or 0.0,
                            "source": f.report_number,
                            "date": (p.created_at or rj.completion_time or f.created_at).isoformat()
                            if (p.created_at or rj.completion_time or f.created_at)
                            else None,
                        }
                        repaired_parts.append(part_entry)
                        parts_for_this_repair.append(p.part_name)
                elif rj and rj.work_performed:
                    repaired_parts.append({
                        "part_name": rj.work_performed,
                        "part_number": None,
                        "quantity": 1,
                        "unit_cost": rj.repair_cost or 0.0,
                        "source": f.report_number,
                        "date": (rj.completion_time or f.created_at).isoformat()
                        if (rj.completion_time or f.created_at)
                        else None,
                    })
                    parts_for_this_repair.append(rj.work_performed)
                repair_history_entries.append({
                    "ref": f.report_number,
                    "title": f.title or f.fault_category,
                    "status": f.status.value if hasattr(f.status, "value") else str(f.status),
                    "parts": parts_for_this_repair,
                    "cost": rj.repair_cost if rj else 0.0,
                    "date": (rj.completion_time or f.created_at).isoformat()
                    if (rj and rj.completion_time) or f.created_at
                    else None,
                })

            if rj and rj.replacement_recommended:
                replacement_count += 1

            if f_is_open:
                detail_bits = [f.title or f.fault_category]
                if rj and rj.parts_requested:
                    detail_bits.append(f"Parts needed: {rj.parts_requested}")
                elif rj and rj.unable_to_repair_reason:
                    detail_bits.append(f"Blocked: {rj.unable_to_repair_reason}")
                elif rj and rj.diagnosis:
                    detail_bits.append(rj.diagnosis)
                non_working_parts.append({
                    "part_issue": f.title or f.fault_category,
                    "fault_number": f.report_number,
                    "status": f.status.value if hasattr(f.status, "value") else str(f.status),
                    "details": " | ".join(detail_bits),
                })

        for m in asset_movements:
            is_repair_mv = (
                m.movement_type in ("Service Handover", "Warranty Service", "Paid Repair")
                or m.fault_id is not None
            )
            if is_repair_mv and m.return_confirmed:
                if m.fault_id is None or m.fault_id not in counted_fault_ids:
                    repair_count += 1
                    if m.fault_id:
                        counted_fault_ids.add(m.fault_id)
                    if m.work_completed:
                        repaired_parts.append({
                            "part_name": m.work_completed,
                            "part_number": None,
                            "quantity": 1,
                            "unit_cost": m.actual_repair_cost or 0.0,
                            "source": f"{m.tracking_id} ({m.movement_type})",
                            "date": (m.actual_return_at or m.handover_at).isoformat()
                            if (m.actual_return_at or m.handover_at)
                            else None,
                        })
                        if "replac" in m.work_completed.lower():
                            parts_changed_count += 1
                    repair_history_entries.append({
                        "ref": m.tracking_id,
                        "title": m.handover_reason or m.movement_type,
                        "status": f"Returned ({m.condition_after_return or 'Working'})",
                        "parts": [m.work_completed] if m.work_completed else [],
                        "cost": m.actual_repair_cost or 0.0,
                        "date": (m.actual_return_at or m.handover_at).isoformat()
                        if (m.actual_return_at or m.handover_at)
                        else None,
                    })
            elif is_repair_mv and not m.return_confirmed:
                if m.fault_id is None:
                    non_working_parts.append({
                        "part_issue": m.fault_description or m.handover_reason,
                        "fault_number": m.tracking_id,
                        "status": m.service_stage or m.status,
                        "details": f"{m.movement_type} at {m.to_location}",
                    })

        if telemetry and telemetry.auto_detected_issue:
            if telemetry.hardware_status in ("Warning", "Critical", "Offline"):
                non_working_parts.append({
                    "part_issue": telemetry.auto_detected_issue,
                    "fault_number": "Telemetry",
                    "status": telemetry.hardware_status,
                    "details": f"Auto-detected issue ({telemetry.hardware_status})",
                })

        # Count replacements / changes
        replacement_prs = [
            pr for pr in asset_prs
            if pr.request_type == PurchaseRequestType.REPLACEMENT and pr.status != PurchaseStatus.REJECTED
        ]
        replacement_count += len(replacement_prs)
        for h in asset_history:
            act = (h.action or "").lower()
            rsn = (h.reason or "").lower()
            if "replace" in act or "replaced" in rsn:
                replacement_count += 1

        location_changes_count = (
            len(asset_transfers)
            + sum(1 for m in asset_movements if m.movement_type == "Lab Transfer")
            + sum(
                1
                for h in asset_history
                if any(k in (h.action or "").lower() for k in ("relocat", "transfer", "shift"))
            )
        )

        # Fallback if asset itself is flagged Damaged/Fault Reported/Under Repair without a detailed fault row
        active_unreturned_mv = any(
            (m.movement_type in ("Service Handover", "Warranty Service", "Paid Repair") or m.fault_id is not None)
            and not m.return_confirmed
            for m in asset_movements
        )
        asset_status_flagged = asset.status in (
            AssetStatus.FAULT_REPORTED,
            AssetStatus.DAMAGED,
            AssetStatus.UNDER_REPAIR,
            AssetStatus.REPLACEMENT_REQUESTED,
        ) or (asset.condition or "") in (
            "Not Working",
            "Repair Required",
            "Under Maintenance",
            "Beyond Repair",
        )
        needs_repair = bool(non_working_parts or active_unreturned_mv or asset_status_flagged)
        if needs_repair and not non_working_parts:
            non_working_parts.append({
                "part_issue": asset.condition or asset.status.value,
                "fault_number": "Asset Status",
                "status": asset.status.value,
                "details": f"Condition flagged as {asset.condition or asset.status.value}",
            })

        if repair_count > 0:
            repaired_items_count += 1
            total_repairs_completed += repair_count
        if needs_repair:
            needs_repair_count += 1
        total_parts_changed += parts_changed_count
        total_replacements_changed += replacement_count

        if has_po_pr_link:
            purchased_assets_total += 1
            if is_unused:
                purchased_unused_count += 1
            else:
                purchased_used_count += 1
            if needs_repair:
                purchased_in_repair_count += 1

        company_name = (
            asset.brand
            or asset.manufacturer
            or asset.supplier_name
            or "Not Recorded"
        )

        all_tracked_items.append({
            "id": asset.id,
            "asset_id": asset.asset_id,
            "name": asset.name,
            "category": asset.category,
            "model": asset.model,
            "serial_number": asset.serial_number,
            "lab_id": asset.lab_id,
            "lab_name": asset.laboratory.name if asset.laboratory else f"Lab {asset.lab_id}",
            "location_in_lab": asset.location_in_lab,
            "status": asset.status.value if hasattr(asset.status, "value") else str(asset.status),
            "condition": asset.condition or (asset.status.value if hasattr(asset.status, "value") else str(asset.status)),
            "location_status": asset.location_status or ("Available in Store" if is_unused else "Assigned to Laboratory"),
            "current_custodian": asset.current_custodian,
            "is_unused": is_unused,
            "usage_status": usage_status,
            "is_purchased_record": has_po_pr_link,
            "purchase_ref": purchase_ref,
            "purchase_date": asset.purchase_date.isoformat() if asset.purchase_date else None,
            "purchase_cost": asset.total_purchase_cost or asset.purchase_cost,
            "company": company_name,
            "brand": asset.brand,
            "manufacturer": asset.manufacturer,
            "supplier_name": asset.supplier_name or "Not Recorded",
            "supplier_contact_person": asset.supplier_contact_person,
            "supplier_phone": asset.supplier_phone,
            "service_centre_details": asset.service_centre_details,
            "warranty_available": asset.warranty_available if asset.warranty_available is not None else bool(asset.warranty_expiry),
            "warranty_status": w_cov["status"],
            "warranty_duration": asset.warranty_duration,
            "warranty_expiry": asset.warranty_expiry.isoformat() if asset.warranty_expiry else None,
            "remaining_warranty_days": w_cov["days"],
            "guarantee_available": asset.guarantee_available,
            "guarantee_status": g_cov["status"],
            "guarantee_duration": asset.guarantee_duration,
            "guarantee_end_date": asset.guarantee_end_date.isoformat() if asset.guarantee_end_date else None,
            "repair_count": repair_count,
            "needs_repair": needs_repair,
            "parts_changed_count": parts_changed_count,
            "replacement_count": replacement_count,
            "location_changes_count": location_changes_count,
            "repaired_parts": repaired_parts,
            "non_working_parts": non_working_parts,
            "repair_history": repair_history_entries,
        })

    # Purchase Pipeline Summary (Already Purchased vs Should Purchase + Per-PO Used/Not Used breakdown)
    purchased_requests = [
        pr for pr in purchase_requests
        if pr.status in purchased_statuses or (pr.quantity_received or 0) > 0
    ]
    to_purchase_requests = [
        pr for pr in purchase_requests
        if pr.status in to_purchase_statuses
    ]

    purchased_units_ordered = sum((pr.quantity or 0) for pr in purchased_requests)
    purchased_units_received = sum(
        (pr.quantity_received if (pr.quantity_received or 0) > 0 else (pr.quantity or 0 if pr.status in {PurchaseStatus.RECEIVED, PurchaseStatus.PROCURED, PurchaseStatus.CLOSED} else 0))
        for pr in purchased_requests
    )
    ordered_awaiting_delivery_units = sum(
        max(0, pr.quantity_outstanding if pr.quantity_outstanding is not None else (pr.quantity or 0) - (pr.quantity_received or 0))
        for pr in purchased_requests
        if pr.status in {PurchaseStatus.ORDERED, PurchaseStatus.PARTIALLY_RECEIVED}
    )
    to_purchase_units_count = sum(
        max(0, pr.quantity_outstanding if pr.quantity_outstanding is not None else (pr.quantity or 0))
        for pr in to_purchase_requests
    )
    replacement_needed_assets_count = sum(
        1 for a in assets
        if a.status == AssetStatus.REPLACEMENT_REQUESTED or (a.condition or "") == "Beyond Repair"
    )

    purchase_requests_summary = []
    item_by_id = {item["id"]: item for item in all_tracked_items}
    for pr in purchase_requests:
        matched_asset_ids = set()
        if pr.linked_asset_id and pr.linked_asset_id in item_by_id:
            matched_asset_ids.add(pr.linked_asset_id)
        if pr.po_number and pr.po_number.strip() in assets_by_po:
            for a in assets_by_po[pr.po_number.strip()]:
                matched_asset_ids.add(a.id)
        if pr.request_number and pr.request_number.strip() in assets_by_pr_num:
            for a in assets_by_pr_num[pr.request_number.strip()]:
                matched_asset_ids.add(a.id)

        matched_items = [item_by_id[aid] for aid in matched_asset_ids if aid in item_by_id]
        pr_used = sum(1 for it in matched_items if not it["is_unused"])
        pr_unused = sum(1 for it in matched_items if it["is_unused"])
        pr_repaired = sum(1 for it in matched_items if it["repair_count"] > 0)
        pr_needs_repair = sum(1 for it in matched_items if it["needs_repair"])

        rec_qty = pr.quantity_received or (
            pr.quantity if pr.status in {PurchaseStatus.RECEIVED, PurchaseStatus.PROCURED, PurchaseStatus.CLOSED} else 0
        )
        out_qty = (
            pr.quantity_outstanding
            if pr.quantity_outstanding is not None
            else max(0, (pr.quantity or 0) - rec_qty)
        )
        purchase_requests_summary.append({
            "id": pr.id,
            "request_number": pr.request_number,
            "request_type": pr.request_type.value if hasattr(pr.request_type, "value") else str(pr.request_type),
            "item_name": pr.item_name,
            "category": pr.category,
            "lab_name": pr.laboratory.name if pr.laboratory else f"Lab {pr.lab_id}",
            "supplier_name": pr.supplier_name or "Not Specified",
            "po_number": pr.po_number,
            "status": pr.status.value if hasattr(pr.status, "value") else str(pr.status),
            "delivery_status": pr.delivery_status,
            "quantity": pr.quantity or 0,
            "quantity_received": rec_qty,
            "quantity_outstanding": out_qty,
            "tracked_assets_count": len(matched_items),
            "used_count": pr_used,
            "unused_count": pr_unused,
            "repaired_count": pr_repaired,
            "needs_repair_count": pr_needs_repair,
            "estimated_total_cost": pr.ordered_cost or pr.estimated_total_cost or pr.estimated_cost,
            "expected_delivery_date": pr.expected_delivery_date.isoformat() if pr.expected_delivery_date else None,
        })

    # Apply requested filter & search cleanly on items list
    filtered_items = all_tracked_items
    fm = (filter_mode or "all").strip().lower()
    if fm == "used":
        filtered_items = [i for i in filtered_items if not i["is_unused"]]
    elif fm == "unused":
        filtered_items = [i for i in filtered_items if i["is_unused"]]
    elif fm == "purchased":
        filtered_items = [i for i in filtered_items if i["is_purchased_record"]]
    elif fm == "purchased_used":
        filtered_items = [i for i in filtered_items if i["is_purchased_record"] and not i["is_unused"]]
    elif fm == "purchased_unused":
        filtered_items = [i for i in filtered_items if i["is_purchased_record"] and i["is_unused"]]
    elif fm == "needs_repair":
        filtered_items = [i for i in filtered_items if i["needs_repair"]]
    elif fm == "repaired":
        filtered_items = [i for i in filtered_items if i["repair_count"] > 0]
    elif fm == "under_warranty":
        filtered_items = [i for i in filtered_items if i["warranty_status"] in ("Active", "Expiring Soon")]

    if search and search.strip():
        q = search.strip().lower()
        filtered_items = [
            i for i in filtered_items
            if q in (i["asset_id"] or "").lower()
            or q in (i["name"] or "").lower()
            or q in (i["company"] or "").lower()
            or q in (i["supplier_name"] or "").lower()
            or q in (i["lab_name"] or "").lower()
            or q in (i["purchase_ref"] or "").lower()
            or any(q in (rp.get("part_name") or "").lower() for rp in i["repaired_parts"])
            or any(q in (np.get("part_issue") or "").lower() or q in (np.get("details") or "").lower() for np in i["non_working_parts"])
        ]

    # Sort items so items with repairs, non-working parts, unused store stock, or PO links surface first cleanly
    filtered_items.sort(
        key=lambda i: (
            0 if (i["needs_repair"] or i["is_unused"] or i["repair_count"] > 0 or i["is_purchased_record"]) else 1,
            -(1 if i["needs_repair"] else 0),
            -(1 if i["is_unused"] else 0),
            -i["repair_count"],
            i["id"],
        )
    )

    return {
        "summary": {
            "total_assets": len(assets),
            "retired_assets_count": retired_assets_count,
            "used_assets_count": used_assets_count,
            "unused_assets_count": unused_assets_count,
            "purchased_requests_count": len(purchased_requests),
            "purchased_units_ordered": purchased_units_ordered,
            "purchased_units_received": purchased_units_received,
            "ordered_awaiting_delivery_units": ordered_awaiting_delivery_units,
            "purchased_assets_total": purchased_assets_total,
            "purchased_used_count": purchased_used_count,
            "purchased_unused_count": purchased_unused_count,
            "purchased_in_repair_count": purchased_in_repair_count,
            "to_purchase_requests_count": len(to_purchase_requests),
            "to_purchase_units_count": to_purchase_units_count,
            "replacement_needed_assets_count": replacement_needed_assets_count,
            "repaired_items_count": repaired_items_count,
            "total_repairs_completed": total_repairs_completed,
            "needs_repair_count": needs_repair_count,
            "under_warranty_count": under_warranty_count,
            "total_parts_changed": total_parts_changed,
            "total_replacements_changed": total_replacements_changed,
        },
        "purchase_requests": purchase_requests_summary,
        "total_filtered": len(filtered_items),
        "items": filtered_items,
    }
