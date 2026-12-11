from fastapi import APIRouter, Depends, HTTPException, status, Query, UploadFile, File, Form, Response
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session
from sqlalchemy import desc, or_, and_
from typing import List, Optional
import os
import uuid
import io
import csv
import math
from datetime import datetime
from app.core.database import get_db
from app.core.config import settings
from app.core.permissions import get_current_user, require_roles, verify_lab_access
from app.models.models import (
    FaultReport, RepairJob, FaultStatusHistory, RepairPartItem, Asset, BulkInventory, Laboratory, User, UserRole,
    FaultStatus, FaultPriority, AssetStatus, EWasteItem, EWasteStatus, EWasteCategory,
    InventoryHistory, EquipmentAllocationRecord
)
from app.schemas.schemas import (
    FaultReportCreate, FaultReportUpdate, FaultReportResponse, FaultWarrantyRepairUpdate, RepairJobAssign, RepairJobUpdate,
    RepairJobVerify, RepairJobResponse, FaultRejectRequest, FaultReopenRequest,
    TechnicianSummaryResponse, RepairPartItemResponse, FaultStatusHistoryResponse
)
from app.services.ai_service import classify_fault
from app.services.audit_service import log_audit
from app.services.notification_service import create_notification

router = APIRouter(prefix="/faults", tags=["Fault Reporting & Maintenance"])

ALLOWED_UPLOAD_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".pdf"}
MAX_FILE_SIZE = 5 * 1024 * 1024  # 5 MB

def _format_parts(parts: List[RepairPartItem]) -> List[dict]:
    return [
        {
            "id": p.id,
            "repair_id": p.repair_id,
            "part_name": p.part_name,
            "part_number": p.part_number,
            "quantity": p.quantity,
            "unit_cost": p.unit_cost,
            "created_at": p.created_at
        }
        for p in parts
    ]

def _format_history(history: List[FaultStatusHistory]) -> List[dict]:
    return [
        {
            "id": h.id,
            "fault_id": h.fault_id,
            "user_id": h.user_id,
            "user_name": h.user.full_name if h.user else "System",
            "previous_status": h.previous_status,
            "new_status": h.new_status,
            "action": h.action,
            "reason": h.reason,
            "timestamp": h.timestamp
        }
        for h in history
    ]

def _format_repair_job(repair: Optional[RepairJob]) -> Optional[dict]:
    if not repair:
        return None
    return {
        "id": repair.id,
        "fault_id": repair.fault_id,
        "technician_id": repair.technician_id,
        "technician_name": repair.technician.full_name if repair.technician else "Unassigned",
        "assigned_by_id": repair.assigned_by_id,
        "assigned_by_name": repair.assigned_by.full_name if repair.assigned_by else None,
        "status": repair.status,
        "due_date": repair.due_date,
        "assignment_notes": repair.assignment_notes,
        "diagnosis": repair.diagnosis,
        "troubleshooting_steps": repair.troubleshooting_steps,
        "work_performed": repair.work_performed,
        "notes": repair.notes,
        "parts_requested": repair.parts_requested,
        "repair_cost": repair.repair_cost or 0.0,
        "completion_time": repair.completion_time,
        "replacement_recommended": repair.replacement_recommended or False,
        "unable_to_repair_reason": repair.unable_to_repair_reason,
        "is_verified": repair.is_verified,
        "verified_by_id": repair.verified_by_id,
        "verified_by_name": repair.verified_by.full_name if repair.verified_by else None,
        "verified_at": repair.verified_at,
        "verification_notes": repair.verification_notes,
        "parts_used": _format_parts(repair.parts_used),
        "created_at": repair.created_at,
        "updated_at": repair.updated_at
    }

def _evaluate_warranty_and_draft(asset: Asset, report_num: str, fault_title: str, fault_desc: str) -> dict:
    """Automatically evaluates Warranty Active / Expired / Information Unavailable without manual override."""
    now = datetime.utcnow()
    purchase_date_str = asset.purchase_date.strftime("%Y-%m-%d") if asset.purchase_date else None
    expiry_dt = asset.warranty_expiry
    expiry_str = expiry_dt.strftime("%Y-%m-%d") if expiry_dt else None
    company_name = asset.brand or asset.manufacturer or asset.supplier_name or "Not Recorded"
    supplier_name = asset.supplier_name or asset.manufacturer or "Not Recorded"
    verified_email = asset.supplier_email.strip() if (asset.supplier_email and "@" in asset.supplier_email) else None
    supplier_phone = asset.supplier_phone or asset.service_provider_contact or None

    if expiry_dt is None:
        return {
            "status": "Warranty Information Unavailable",
            "covered": None,
            "purchase_date": purchase_date_str,
            "warranty_duration": asset.warranty_duration or "Not Recorded",
            "warranty_expiry": None,
            "company_name": company_name,
            "supplier_name": supplier_name,
            "supplier_email": verified_email,
            "supplier_phone": supplier_phone,
            "service_centre_details": asset.service_centre_details,
            "email_draft": None,
            "routing": "Store Review Required (Warranty Information Unavailable)",
        }

    if expiry_dt >= now:
        remaining_days = (expiry_dt - now).days
        recipient_line = verified_email if verified_email else "No verified supplier email recorded (contact registered phone/service desk)"
        draft = (
            f"To: {recipient_line}\n"
            f"Subject: Warranty Service Request [{report_num}] - {asset.name} ({asset.asset_id})\n\n"
            f"Equipment ID: {asset.asset_id}\n"
            f"Equipment Name: {asset.name}\n"
            f"Serial Number: {asset.serial_number or 'N/A'}\n"
            f"Brand / Company: {company_name}\n"
            f"Purchase Date: {purchase_date_str or 'Not Recorded'}\n"
            f"Warranty Expiry Date: {expiry_str} ({remaining_days} day(s) remaining)\n"
            f"Defect Title: {fault_title}\n"
            f"Defect Description: {fault_desc}\n\n"
            f"Please advise warranty repair / RMA pickup under registered service coverage."
        )
        return {
            "status": "Warranty Active",
            "covered": True,
            "remaining_days": remaining_days,
            "purchase_date": purchase_date_str,
            "warranty_duration": asset.warranty_duration or "Recorded",
            "warranty_expiry": expiry_str,
            "company_name": company_name,
            "supplier_name": supplier_name,
            "supplier_email": verified_email,
            "supplier_phone": supplier_phone,
            "service_centre_details": asset.service_centre_details,
            "email_draft": draft,
            "routing": f"Warranty Service Requested ({supplier_name})",
        }

    return {
        "status": "Warranty Expired",
        "covered": False,
        "expired_days_ago": (now - expiry_dt).days,
        "purchase_date": purchase_date_str,
        "warranty_duration": asset.warranty_duration or "Recorded",
        "warranty_expiry": expiry_str,
        "company_name": company_name,
        "supplier_name": supplier_name,
        "supplier_email": verified_email,
        "supplier_phone": supplier_phone,
        "service_centre_details": asset.service_centre_details,
        "email_draft": None,
        "routing": "Assigned to College Technician (Warranty Expired)",
    }


def _map_asset_to_ewaste_category(category: Optional[str]) -> EWasteCategory:
    c = (category or "").lower()
    if "display" in c or "monitor" in c or "projector" in c:
        return EWasteCategory.DISPLAYS
    if "network" in c or "switch" in c or "router" in c:
        return EWasteCategory.CABLING
    if "electrical" in c or "power" in c or "ups" in c:
        return EWasteCategory.BATTERIES
    if "print" in c or "scanner" in c:
        return EWasteCategory.PRINTERS_CONSUMABLES
    return EWasteCategory.COMPUTING


def _format_fault_response(fault: FaultReport) -> dict:
    warranty_info = None
    if fault.asset:
        warranty_info = _evaluate_warranty_and_draft(
            fault.asset,
            fault.report_number,
            fault.title or fault.fault_category,
            fault.description,
        )
    return {
        "id": fault.id,
        "report_number": fault.report_number,
        "title": fault.title or f"{fault.fault_category} in Lab {fault.lab_id}",
        "asset_id": fault.asset_id,
        "asset_custom_id": fault.asset.asset_id if fault.asset else None,
        "asset_name": fault.asset.name if fault.asset else None,
        "bulk_id": fault.bulk_id,
        "bulk_name": fault.bulk_item.name if fault.bulk_item else None,
        "lab_id": fault.lab_id,
        "lab_name": fault.laboratory.name if fault.laboratory else f"Lab {fault.lab_id}",
        "reported_by_id": fault.reported_by_id,
        "reported_by_name": fault.reported_by.full_name if fault.reported_by else "Staff",
        "fault_category": fault.fault_category,
        "priority": fault.priority,
        "description": fault.description,
        "photo_url": fault.photo_url,
        "is_safety_hazard": fault.is_safety_hazard,
        "safety_warning": fault.safety_warning,
        "rejection_reason": fault.rejection_reason,
        "ai_suggested_category": fault.ai_suggested_category,
        "ai_suggested_priority": fault.ai_suggested_priority,
        "ai_confidence": fault.ai_confidence,
        "status": fault.status,
        "condition_reported": fault.condition_reported,
        "warranty_verified": fault.warranty_verified or False,
        "warranty_covered": fault.warranty_covered,
        "warranty_verification_notes": fault.warranty_verification_notes,
        "service_provider_name": fault.service_provider_name,
        "service_provider_contact": fault.service_provider_contact,
        "repair_quotation_ref": fault.repair_quotation_ref,
        "estimated_repair_cost": fault.estimated_repair_cost,
        "estimated_repair_days": fault.estimated_repair_days,
        "repair_workflow_stage": fault.repair_workflow_stage or fault.status.value,
        "repair_warranty_info": fault.repair_warranty_info,
        "service_report_url": fault.service_report_url,
        "defect_occurrence_number": fault.defect_occurrence_number,
        "auto_warranty_status": fault.auto_warranty_status or (warranty_info["status"] if warranty_info else None),
        "supplier_email_draft": fault.supplier_email_draft or (warranty_info["email_draft"] if warranty_info else None),
        "auto_ewaste_triggered": bool(fault.auto_ewaste_triggered),
        "warranty_detection": warranty_info,
        "asset_defect_count": fault.asset.defect_count if (fault.asset and fault.asset.defect_count is not None) else 0,
        "asset_purchase_info": {
            "purchase_date": fault.asset.purchase_date.strftime("%Y-%m-%d") if fault.asset and fault.asset.purchase_date else None,
            "purchase_cost": fault.asset.purchase_cost if fault.asset else None,
            "supplier_name": fault.asset.supplier_name if fault.asset else None,
            "supplier_phone": fault.asset.supplier_phone if fault.asset else None,
            "supplier_email": fault.asset.supplier_email if fault.asset else None,
            "warranty_available": fault.asset.warranty_available if fault.asset else None,
            "warranty_expiry": fault.asset.warranty_expiry.strftime("%Y-%m-%d") if fault.asset and fault.asset.warranty_expiry else None,
            "warranty_status": warranty_info["status"] if warranty_info else "Warranty Information Unavailable",
            "guarantee_available": fault.asset.guarantee_available if fault.asset else None,
            "guarantee_end_date": fault.asset.guarantee_end_date.strftime("%Y-%m-%d") if fault.asset and fault.asset.guarantee_end_date else None,
            "guarantee_status": "Expired" if (fault.asset and fault.asset.guarantee_end_date and fault.asset.guarantee_end_date < datetime.utcnow()) else ("Active" if (fault.asset and fault.asset.guarantee_end_date) else "Not Recorded"),
            "service_centre_details": fault.asset.service_centre_details if fault.asset else None,
        } if fault.asset else None,
        "created_at": fault.created_at,
        "updated_at": fault.updated_at,
        "repair_job": _format_repair_job(fault.repair_job),
        "status_history": _format_history(fault.status_history)
    }

def _log_status_transition(db: Session, fault: FaultReport, user: User, action: str, prev_status: Optional[str], new_status: str, reason: str):
    history = FaultStatusHistory(
        fault_id=fault.id,
        user_id=user.id,
        previous_status=prev_status,
        new_status=new_status,
        action=action,
        reason=reason.strip()
    )
    db.add(history)

# --- Technicians Directory ---
@router.get("/technicians", response_model=List[TechnicianSummaryResponse])
def get_technicians(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Returns active technicians and their current repair workload."""
    techs = db.query(User).filter(User.role == UserRole.TECHNICIAN, User.is_active == True).all()
    results = []
    for t in techs:
        active_jobs = db.query(RepairJob).filter(
            RepairJob.technician_id == t.id,
            RepairJob.status.notin_([FaultStatus.CLOSED, FaultStatus.REJECTED, FaultStatus.UNABLE_TO_REPAIR])
        ).count()
        completed_jobs = db.query(RepairJob).filter(
            RepairJob.technician_id == t.id,
            RepairJob.status == FaultStatus.CLOSED
        ).count()
        results.append({
            "id": t.id,
            "full_name": t.full_name,
            "email": t.email,
            "phone_number": t.phone_number,
            "active_assigned_jobs": active_jobs,
            "completed_repairs": completed_jobs
        })
    return results

# --- Technician's Personal Assigned Repairs ---
@router.get("/my-repairs", response_model=List[FaultReportResponse])
def get_my_assigned_repairs(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([UserRole.TECHNICIAN, UserRole.ADMIN]))
):
    """Returns only repairs assigned to the authenticated technician."""
    if current_user.role == UserRole.EXTERNAL_HOD:
        raise HTTPException(status_code=403, detail="External HOD access is restricted to External Lab Exchange")
    query = db.query(FaultReport).join(RepairJob).filter(RepairJob.technician_id == current_user.id)
    records = query.order_by(desc(FaultReport.created_at)).all()
    return [_format_fault_response(f) for f in records]

# --- List All Fault Reports ---
@router.get("", response_model=List[FaultReportResponse])
def get_fault_reports(
    lab_id: Optional[int] = Query(None),
    status: Optional[str] = Query(None),
    priority: Optional[FaultPriority] = Query(None),
    category: Optional[str] = Query(None),
    is_safety_hazard: Optional[bool] = Query(None),
    search: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    if current_user.role == UserRole.EXTERNAL_HOD:
        raise HTTPException(status_code=403, detail="External HOD access is restricted to External Lab Exchange")
    query = db.query(FaultReport)

    # Role-based restriction
    if current_user.role == UserRole.TECHNICIAN:
        query = query.outerjoin(RepairJob).filter(
            or_(
                RepairJob.technician_id == current_user.id,
                FaultReport.status == FaultStatus.REPORTED
            )
        )
    elif current_user.role == UserRole.LAB_INSTRUCTOR:
        assigned_ids = [l.id for l in current_user.assigned_labs]
        query = query.filter(FaultReport.lab_id.in_(assigned_ids))
    elif lab_id:
        if not verify_lab_access(current_user, lab_id, db):
            raise HTTPException(status_code=403, detail="Not authorized for this laboratory")
        query = query.filter(FaultReport.lab_id == lab_id)

    if status:
        status_clean = status.strip().lower()
        # Handle aliases
        if status_clean in ["closed", "verified and closed"]:
            query = query.filter(FaultReport.status == FaultStatus.CLOSED)
        elif status_clean in ["awaiting verification", "repair completed — awaiting verification"]:
            query = query.filter(FaultReport.status == FaultStatus.AWAITING_VERIFICATION)
        else:
            for s in FaultStatus:
                if s.value.lower() == status_clean:
                    query = query.filter(FaultReport.status == s)
                    break

    if priority:
        query = query.filter(FaultReport.priority == priority)
    if category:
        query = query.filter(FaultReport.fault_category.ilike(f"%{category.strip()}%"))
    if is_safety_hazard is not None:
        query = query.filter(FaultReport.is_safety_hazard == is_safety_hazard)

    if search:
        search_term = f"%{search.strip()}%"
        query = query.outerjoin(Asset).filter(
            or_(
                FaultReport.report_number.ilike(search_term),
                FaultReport.title.ilike(search_term),
                FaultReport.description.ilike(search_term),
                Asset.name.ilike(search_term),
                Asset.asset_id.ilike(search_term)
            )
        )

    records = query.order_by(desc(FaultReport.created_at)).all()
    return [_format_fault_response(f) for f in records]

# --- Single Fault Report Details ---
@router.get("/{fault_id}", response_model=FaultReportResponse)
def get_fault_report(
    fault_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    fault = db.query(FaultReport).filter(FaultReport.id == fault_id).first()
    if not fault:
        raise HTTPException(status_code=404, detail="Fault report not found")

    if current_user.role == UserRole.LAB_INSTRUCTOR and not verify_lab_access(current_user, fault.lab_id, db):
        raise HTTPException(status_code=403, detail="Access denied: You are not assigned to this laboratory")

    if current_user.role == UserRole.TECHNICIAN:
        if fault.repair_job and fault.repair_job.technician_id != current_user.id and fault.status != FaultStatus.REPORTED:
            raise HTTPException(status_code=403, detail="Access denied: This repair is assigned to another technician")

    return _format_fault_response(fault)

# --- Create Fault Report ---
@router.post("", response_model=FaultReportResponse)
def report_fault(
    payload: FaultReportCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    if current_user.role not in [UserRole.LAB_INSTRUCTOR, UserRole.SERVER]:
        raise HTTPException(
            status_code=403,
            detail="Only Lab Instructor and Server (Store In-charge) are authorized to report equipment faults."
        )
    if not verify_lab_access(current_user, payload.lab_id, db):
        raise HTTPException(status_code=403, detail="Access denied: You are not authorized for this laboratory")

    # Validate asset or bulk item
    asset = None
    if payload.asset_id:
        asset = db.query(Asset).filter(Asset.id == payload.asset_id, Asset.lab_id == payload.lab_id).first()
        if not asset:
            raise HTTPException(status_code=400, detail="Referenced asset was not found in this laboratory")
        if asset.status == AssetStatus.RETIRED or not asset.is_active or (asset.condition or "").strip().lower() in ("e-waste", "condemned"):
            raise HTTPException(
                status_code=400,
                detail=f"Equipment {asset.asset_id} is already classified as E-Waste / Retired and cannot undergo standard repair or allocation."
            )
    elif payload.bulk_id:
        bulk = db.query(BulkInventory).filter(BulkInventory.id == payload.bulk_id, BulkInventory.lab_id == payload.lab_id).first()
        if not bulk:
            raise HTTPException(status_code=400, detail="Referenced bulk item was not found in this laboratory")

    if not payload.description or len(payload.description.strip()) < 5:
        raise HTTPException(status_code=400, detail="Please provide a detailed fault description (minimum 5 characters).")

    # AI diagnosis assistance for category/priority suggestions
    ai_result = classify_fault(payload.description)

    report_num = f"FLT-{datetime.utcnow().strftime('%Y%m%d')}-{uuid.uuid4().hex[:4].upper()}"
    title = payload.title.strip() if payload.title else f"{payload.fault_category} Issue"

    safety_warning = None
    if payload.is_safety_hazard:
        safety_warning = payload.safety_warning or "CRITICAL SAFETY CONCERN: Do not operate or touch equipment until certified by qualified technical staff."

    # Feature 2 & Feature 3: Automatic Warranty Evaluation + Per-Asset Defect History Counting
    occ_num = None
    warranty_eval = None
    auto_ewaste = False
    if asset:
        existing_asset_faults = db.query(FaultReport).filter(FaultReport.asset_id == asset.id).count()
        prior_count = max(asset.defect_count or 0, existing_asset_faults)
        occ_num = prior_count + 1
        asset.defect_count = occ_num
        warranty_eval = _evaluate_warranty_and_draft(asset, report_num, title, payload.description.strip())
        if occ_num >= 3:
            auto_ewaste = True

    fault = FaultReport(
        report_number=report_num,
        title=title,
        asset_id=payload.asset_id,
        bulk_id=payload.bulk_id,
        lab_id=payload.lab_id,
        reported_by_id=current_user.id,
        fault_category=payload.fault_category,
        priority=payload.priority,
        description=payload.description.strip(),
        photo_url=payload.photo_url,
        is_safety_hazard=payload.is_safety_hazard,
        safety_warning=safety_warning,
        ai_suggested_category=ai_result["category"],
        ai_suggested_priority=ai_result["suggested_priority"].value,
        ai_confidence=ai_result["confidence"],
        status=FaultStatus.REPLACEMENT_RECOMMENDED if auto_ewaste else FaultStatus.REPORTED,
        condition_reported="E-Waste" if auto_ewaste else (payload.condition_reported or "Not Working"),
        warranty_verified=bool(warranty_eval and warranty_eval["covered"] is not None),
        warranty_covered=warranty_eval["covered"] if warranty_eval else None,
        warranty_verification_notes=(
            f"Auto-detected: {warranty_eval['status']}" if warranty_eval else None
        ),
        service_provider_name=(
            warranty_eval["supplier_name"]
            if (warranty_eval and warranty_eval["status"] == "Warranty Active")
            else None
        ),
        service_provider_contact=(
            warranty_eval["supplier_email"] or warranty_eval["supplier_phone"]
            if (warranty_eval and warranty_eval["status"] == "Warranty Active")
            else None
        ),
        repair_workflow_stage=(
            f"Auto-Classified as E-Waste (Defect #{occ_num})"
            if auto_ewaste
            else (warranty_eval["routing"] if warranty_eval else "Reported")
        ),
        defect_occurrence_number=occ_num,
        auto_warranty_status=warranty_eval["status"] if warranty_eval else None,
        supplier_email_draft=warranty_eval["email_draft"] if warranty_eval else None,
        auto_ewaste_triggered=auto_ewaste,
    )
    db.add(fault)
    db.flush()

    # Sync Asset status, 3rd-Defect Auto E-Waste, OR Auto-Assign Technician when Warranty Expired
    if asset:
        if auto_ewaste:
            prev_asset_status = asset.status.value
            asset.status = AssetStatus.RETIRED
            asset.condition = "E-Waste"
            asset.is_active = False
            asset.location_status = "E-Waste Processing"

            # Close any open allocations on this unit so it cannot remain in use
            active_allocs = db.query(EquipmentAllocationRecord).filter(
                EquipmentAllocationRecord.asset_id == asset.id,
                EquipmentAllocationRecord.availability_status == "In Use"
            ).all()
            for al in active_allocs:
                al.availability_status = "E-Waste"
                al.condition = "E-Waste"
                al.returned_date = datetime.utcnow()

            # Register into separate E-Waste table automatically
            existing_ew = db.query(EWasteItem).filter(
                EWasteItem.asset_id == asset.id,
                EWasteItem.status != EWasteStatus.REJECTED
            ).first()
            if not existing_ew:
                batch_no = f"EW-AUTO-{datetime.utcnow().strftime('%Y%m')}-{uuid.uuid4().hex[:4].upper()}"
                ew_item = EWasteItem(
                    batch_number=batch_no,
                    item_name=asset.name,
                    category=_map_asset_to_ewaste_category(asset.category),
                    asset_id=asset.id,
                    lab_id=asset.lab_id,
                    serial_number=asset.serial_number,
                    estimated_weight_kg=5.0,
                    hazardous_substances="Electronic PCB / Solder / Power Supply Components",
                    reason_for_condemnation=f"Automatic E-Waste Classification triggered on 3rd Defect ({report_num}): {title} - {payload.description.strip()}",
                    status=EWasteStatus.APPROVED,
                    recommended_by_id=current_user.id,
                    recommended_date=datetime.utcnow(),
                    damage_details=payload.description.strip(),
                    condition_at_recommendation="E-Waste",
                    original_cost=asset.purchase_cost,
                    purchase_date_str=asset.purchase_date.strftime("%Y-%m-%d") if asset.purchase_date else None,
                    requires_principal_approval=False,
                    approval_notes=f"Auto-classified as E-Waste after {occ_num} separate defect incidents.",
                    approval_date=datetime.utcnow(),
                    disposal_method="Scheduled E-Waste Condemnation",
                    responsible_person=current_user.full_name,
                )
                db.add(ew_item)

            db.add(InventoryHistory(
                asset_id=asset.id,
                user_id=current_user.id,
                action="Auto-Classified E-Waste (3rd Defect)",
                previous_status=prev_asset_status,
                new_status=AssetStatus.RETIRED.value,
                reason=f"3rd defect recorded ({report_num}). Asset automatically moved to E-Waste & blocked from allocation.",
            ))
        else:
            asset.status = AssetStatus.FAULT_REPORTED
            asset.condition = payload.condition_reported or "Not Working"
            db.add(InventoryHistory(
                asset_id=asset.id,
                user_id=current_user.id,
                action=f"Defect #{occ_num} Recorded",
                previous_status=asset.status.value,
                new_status=AssetStatus.FAULT_REPORTED.value,
                reason=f"[{report_num}] {title} ({warranty_eval['status'] if warranty_eval else 'Recorded'})",
            ))

            # Case B: Warranty Expired -> automatically assign to active college technician
            if warranty_eval and warranty_eval["status"] == "Warranty Expired":
                tech = db.query(User).filter(User.role == UserRole.TECHNICIAN, User.is_active == True).order_by(User.id.asc()).first()
                if tech:
                    fault.status = FaultStatus.ASSIGNED
                    asset.status = AssetStatus.UNDER_REPAIR
                    rj = RepairJob(
                        fault_id=fault.id,
                        technician_id=tech.id,
                        assigned_by_id=current_user.id,
                        status=FaultStatus.ASSIGNED,
                        assignment_notes="Auto-assigned to college technician after Warranty Expired detection.",
                    )
                    db.add(rj)

    db.commit()
    db.refresh(fault)

    # Initial history log
    _log_status_transition(
        db, fault, current_user,
        action="Auto E-Waste (3rd Defect)" if auto_ewaste else (f"Reported ({warranty_eval['status']})" if warranty_eval else "Reported"),
        prev_status=None,
        new_status=fault.status.value,
        reason=payload.description.strip()
    )
    db.commit()

    # Dispatch role-based notifications
    if auto_ewaste and asset:
        for target_role in [UserRole.SERVER, UserRole.ADMIN, UserRole.HOD]:
            create_notification(
                db,
                title=f"Auto E-Waste Classified (3rd Defect): {asset.asset_id}",
                message=f"{asset.name} ({asset.asset_id}) reached defect #{occ_num} via {report_num} and was automatically classified as E-Waste and excluded from usable stock.",
                role=target_role,
                link="/ewaste"
            )
    elif warranty_eval and warranty_eval["status"] == "Warranty Active":
        for target_role in [UserRole.SERVER, UserRole.ADMIN]:
            create_notification(
                db,
                title=f"Warranty Active Service Request: {fault.report_number}",
                message=f"{asset.name if asset else 'Equipment'} has Active Warranty (expires {warranty_eval['warranty_expiry']}). Service request & draft generated for {warranty_eval['supplier_name']}.",
                role=target_role,
                link="/faults"
            )
    elif warranty_eval and warranty_eval["status"] == "Warranty Expired":
        for target_role in [UserRole.TECHNICIAN, UserRole.SERVER, UserRole.HOD]:
            create_notification(
                db,
                title=f"Warranty Expired — Technician Assigned: {fault.report_number}",
                message=f"{asset.name if asset else 'Equipment'} warranty expired ({warranty_eval['warranty_expiry']}). Routed to college technician for inspection & cost estimate.",
                role=target_role,
                link="/faults"
            )
    else:
        notification_title = f"{'⚠️ CRITICAL SAFETY HAZARD' if fault.is_safety_hazard else 'New Fault Reported'}: {fault.report_number}"
        for target_role in [UserRole.SERVER, UserRole.ADMIN, UserRole.HOD]:
            create_notification(
                db,
                title=notification_title,
                message=f"{fault.title} ({fault.condition_reported or 'Not Working'}) reported in Lab {fault.lab_id} by {current_user.full_name} ({warranty_eval['status'] if warranty_eval else 'Standard'}).",
                role=target_role,
                link="/faults"
            )

    log_audit(db, "REPORT_FAULT", "FaultReport", str(fault.id), current_user, f"Reported {fault.report_number}. Defect#: {occ_num}, Warranty: {fault.auto_warranty_status}, AutoEWaste: {auto_ewaste}")
    return _format_fault_response(fault)


@router.put("/{fault_id}", response_model=FaultReportResponse)
def update_fault_report(
    fault_id: int,
    payload: FaultReportUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([UserRole.LAB_INSTRUCTOR, UserRole.SERVER, UserRole.ADMIN]))
):
    fault = db.query(FaultReport).filter(FaultReport.id == fault_id).first()
    if not fault:
        raise HTTPException(status_code=404, detail="Fault report not found")
    if not verify_lab_access(current_user, fault.lab_id, db):
        raise HTTPException(status_code=403, detail="Not authorized for this laboratory")
    if fault.status in [FaultStatus.RESOLVED, FaultStatus.CLOSED, FaultStatus.REJECTED]:
        raise HTTPException(status_code=400, detail=f"Cannot edit fault ticket in '{fault.status.value}' status")

    if payload.title is not None and payload.title.strip():
        fault.title = payload.title.strip()
    if payload.fault_category is not None and payload.fault_category.strip():
        fault.fault_category = payload.fault_category.strip()
    if payload.priority is not None:
        fault.priority = payload.priority
    if payload.description is not None and payload.description.strip():
        fault.description = payload.description.strip()
    if payload.condition_reported is not None and payload.condition_reported.strip():
        fault.condition_reported = payload.condition_reported.strip()
        if fault.asset:
            fault.asset.condition = fault.condition_reported
    if payload.is_safety_hazard is not None:
        fault.is_safety_hazard = payload.is_safety_hazard
    if payload.safety_warning is not None:
        fault.safety_warning = payload.safety_warning.strip() or None
    if payload.service_provider_name is not None:
        fault.service_provider_name = payload.service_provider_name.strip() or None
    if payload.service_provider_contact is not None:
        fault.service_provider_contact = payload.service_provider_contact.strip() or None

    _log_status_transition(
        db, fault, current_user,
        action="Edited Fault Details",
        prev_status=fault.status.value,
        new_status=fault.status.value,
        reason=f"Updated fault metadata/description ({fault.title})"
    )
    db.commit()
    db.refresh(fault)
    log_audit(db, "UPDATE_FAULT", "FaultReport", str(fault.id), current_user, f"Edited fault {fault.report_number}")
    return _format_fault_response(fault)

# --- Review Fault Ticket ---
@router.post("/{fault_id}/review", response_model=FaultReportResponse)
def review_fault_ticket(
    fault_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([UserRole.ADMIN, UserRole.LAB_INSTRUCTOR, UserRole.SERVER]))
):
    fault = db.query(FaultReport).filter(FaultReport.id == fault_id).first()
    if not fault:
        raise HTTPException(status_code=404, detail="Fault report not found")
    if not verify_lab_access(current_user, fault.lab_id, db):
        raise HTTPException(status_code=403, detail="Not authorized for this laboratory")

    prev_status = fault.status.value
    fault.status = FaultStatus.REVIEWED
    _log_status_transition(db, fault, current_user, "Review", prev_status, FaultStatus.REVIEWED.value, "Fault reviewed and confirmed for technical repair assignment.")
    db.commit()
    db.refresh(fault)

    log_audit(db, "REVIEW_FAULT", "FaultReport", str(fault.id), current_user, f"Reviewed fault {fault.report_number}")
    return _format_fault_response(fault)

# --- Assign Technician ---
@router.post("/{fault_id}/assign", response_model=FaultReportResponse)
def assign_technician(
    fault_id: int,
    payload: RepairJobAssign,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([UserRole.ADMIN, UserRole.LAB_INSTRUCTOR, UserRole.SERVER]))
):
    fault = db.query(FaultReport).filter(FaultReport.id == fault_id).first()
    if not fault:
        raise HTTPException(status_code=404, detail="Fault report not found")
    if not verify_lab_access(current_user, fault.lab_id, db):
        raise HTTPException(status_code=403, detail="Not authorized for this laboratory")

    tech = db.query(User).filter(User.id == payload.technician_id, User.role == UserRole.TECHNICIAN, User.is_active == True).first()
    if not tech:
        raise HTTPException(status_code=400, detail="Invalid technician ID or technician account is inactive")

    repair = db.query(RepairJob).filter(RepairJob.fault_id == fault_id).first()
    if not repair:
        repair = RepairJob(
            fault_id=fault_id,
            technician_id=tech.id,
            assigned_by_id=current_user.id,
            due_date=payload.due_date,
            assignment_notes=payload.assignment_notes,
            status=FaultStatus.ASSIGNED
        )
        db.add(repair)
    else:
        repair.technician_id = tech.id
        repair.assigned_by_id = current_user.id
        repair.due_date = payload.due_date
        repair.assignment_notes = payload.assignment_notes
        repair.status = FaultStatus.ASSIGNED

    prev_status = fault.status.value
    fault.status = FaultStatus.ASSIGNED

    if fault.asset:
        fault.asset.status = AssetStatus.UNDER_REPAIR

    _log_status_transition(
        db, fault, current_user,
        action="Assigned",
        prev_status=prev_status,
        new_status=FaultStatus.ASSIGNED.value,
        reason=f"Assigned to technician {tech.full_name}. Notes: {payload.assignment_notes or 'Standard assignment'}"
    )
    db.commit()
    db.refresh(fault)

    create_notification(
        db,
        title="Repair Job Assigned",
        message=f"You have been assigned to repair {fault.report_number} in Lab {fault.lab_id} (Priority: {fault.priority.value}).",
        user_id=tech.id,
        link="/faults",
        recipient_email=tech.email
    )

    log_audit(db, "ASSIGN_REPAIR", "RepairJob", str(repair.id), current_user, f"Assigned fault {fault.report_number} to {tech.full_name}")
    return _format_fault_response(fault)

# --- Start Repair Work ---
@router.post("/repairs/{repair_id}/start", response_model=FaultReportResponse)
def start_repair_work(
    repair_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([UserRole.TECHNICIAN, UserRole.ADMIN]))
):
    repair = db.query(RepairJob).filter(RepairJob.id == repair_id).first()
    if not repair:
        raise HTTPException(status_code=404, detail="Repair job not found")

    if current_user.role == UserRole.TECHNICIAN and repair.technician_id != current_user.id:
        raise HTTPException(status_code=403, detail="You can only accept and start repairs assigned to you")

    prev_status = repair.status.value
    repair.status = FaultStatus.IN_PROGRESS
    fault = repair.fault_report
    fault.status = FaultStatus.IN_PROGRESS

    _log_status_transition(
        db, fault, current_user,
        action="Work Started",
        prev_status=prev_status,
        new_status=FaultStatus.IN_PROGRESS.value,
        reason=f"Technician {current_user.full_name} accepted job and started diagnostic work."
    )
    db.commit()
    db.refresh(fault)

    log_audit(db, "START_REPAIR", "RepairJob", str(repair.id), current_user, f"Started work on repair {repair.id}")
    return _format_fault_response(fault)

# --- Update Repair Progress & Parts ---
@router.put("/repairs/{repair_id}/update", response_model=FaultReportResponse)
def update_repair_progress(
    repair_id: int,
    payload: RepairJobUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([UserRole.TECHNICIAN, UserRole.ADMIN]))
):
    repair = db.query(RepairJob).filter(RepairJob.id == repair_id).first()
    if not repair:
        raise HTTPException(status_code=404, detail="Repair job not found")

    if current_user.role == UserRole.TECHNICIAN and repair.technician_id != current_user.id:
        raise HTTPException(status_code=403, detail="You can only update repairs assigned to you")

    fault = repair.fault_report
    prev_status = repair.status.value

    if payload.diagnosis is not None:
        repair.diagnosis = payload.diagnosis.strip()
    if payload.troubleshooting_steps is not None:
        repair.troubleshooting_steps = payload.troubleshooting_steps.strip()
    if payload.work_performed is not None:
        repair.work_performed = payload.work_performed.strip()
    if payload.notes is not None:
        repair.notes = payload.notes.strip()
    if payload.parts_requested is not None:
        repair.parts_requested = payload.parts_requested.strip()
    if payload.repair_cost is not None:
        repair.repair_cost = max(0.0, float(payload.repair_cost))

    # Add parts used
    if payload.parts_used:
        for p in payload.parts_used:
            part_item = RepairPartItem(
                repair_id=repair.id,
                part_name=p.part_name.strip(),
                part_number=p.part_number.strip() if p.part_number else None,
                quantity=max(1, p.quantity),
                unit_cost=max(0.0, p.unit_cost)
            )
            db.add(part_item)

    if payload.status:
        repair.status = payload.status
        fault.status = payload.status
        _log_status_transition(
            db, fault, current_user,
            action="Status Update",
            prev_status=prev_status,
            new_status=payload.status.value,
            reason=payload.notes or "Progress update logged by technician"
        )

    db.commit()
    db.refresh(fault)

    log_audit(db, "UPDATE_REPAIR_PROGRESS", "RepairJob", str(repair.id), current_user, f"Updated repair {repair.id}")
    return _format_fault_response(fault)

# --- Submit Completed Repair for Verification ---
@router.post("/repairs/{repair_id}/complete", response_model=FaultReportResponse)
def submit_repair_completion(
    repair_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([UserRole.TECHNICIAN, UserRole.ADMIN]))
):
    repair = db.query(RepairJob).filter(RepairJob.id == repair_id).first()
    if not repair:
        raise HTTPException(status_code=404, detail="Repair job not found")

    if current_user.role == UserRole.TECHNICIAN and repair.technician_id != current_user.id:
        raise HTTPException(status_code=403, detail="You can only submit your own assigned repairs")

    notes_len = len((repair.work_performed or "").strip()) + len((repair.notes or "").strip())
    if notes_len < 10:
        raise HTTPException(
            status_code=400,
            detail="Meaningful repair documentation is mandatory before completion. Please describe work performed (at least 10 characters)."
        )

    prev_status = repair.status.value
    repair.status = FaultStatus.AWAITING_VERIFICATION
    repair.completion_time = datetime.utcnow()
    fault = repair.fault_report
    fault.status = FaultStatus.AWAITING_VERIFICATION

    _log_status_transition(
        db, fault, current_user,
        action="Submitted for Verification",
        prev_status=prev_status,
        new_status=FaultStatus.AWAITING_VERIFICATION.value,
        reason=f"Work completed: {repair.work_performed or repair.notes}. Ready for instructor verification."
    )
    db.commit()
    db.refresh(fault)

    # Notify Lab Instructor for verification
    create_notification(
        db,
        title="Repair Completed — Verification Required",
        message=f"Repair for fault {fault.report_number} has been completed by {current_user.full_name} and requires instructor verification.",
        user_id=fault.reported_by_id,
        link="/faults"
    )

    log_audit(db, "SUBMIT_REPAIR_COMPLETION", "RepairJob", str(repair.id), current_user, f"Submitted repair {repair.id} for verification")
    return _format_fault_response(fault)

# --- Instructor Verification ---
@router.post("/repairs/{repair_id}/verify", response_model=FaultReportResponse)
def verify_repair_completion(
    repair_id: int,
    payload: RepairJobVerify,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([UserRole.LAB_INSTRUCTOR, UserRole.SERVER, UserRole.ADMIN]))
):
    repair = db.query(RepairJob).filter(RepairJob.id == repair_id).first()
    if not repair:
        raise HTTPException(status_code=404, detail="Repair job not found")

    fault = repair.fault_report
    if not verify_lab_access(current_user, fault.lab_id, db):
        raise HTTPException(status_code=403, detail="Not authorized for this laboratory")

    # Anti-Self-Verification rule: A technician must not verify their own completed repair
    if current_user.id == repair.technician_id and current_user.role not in [UserRole.ADMIN, UserRole.SERVER]:
        raise HTTPException(
            status_code=403,
            detail="Conflict of Interest: A technician cannot verify their own completed repair. Verification must be performed by the authorized Lab Instructor."
        )

    prev_status = fault.status.value

    if payload.is_verified:
        repair.is_verified = True
        repair.verified_by_id = current_user.id
        repair.verified_at = datetime.utcnow()
        repair.verification_notes = payload.verification_notes or "Repair verified and approved by lab instructor."
        repair.status = FaultStatus.CLOSED
        fault.status = FaultStatus.CLOSED

        # Synchronize asset status: Mark as Working only if no other active open fault exists!
        if fault.asset:
            other_open_faults = db.query(FaultReport).filter(
                FaultReport.asset_id == fault.asset_id,
                FaultReport.id != fault.id,
                FaultReport.status.notin_([FaultStatus.CLOSED, FaultStatus.REJECTED])
            ).count()
            if other_open_faults == 0:
                fault.asset.status = AssetStatus.WORKING

        _log_status_transition(
            db, fault, current_user,
            action="Verified and Closed",
            prev_status=prev_status,
            new_status=FaultStatus.CLOSED.value,
            reason=repair.verification_notes
        )

        create_notification(
            db,
            title="Repair Verified and Closed",
            message=f"Repair for fault {fault.report_number} was successfully verified by {current_user.full_name}.",
            user_id=repair.technician_id,
            link="/faults"
        )
    else:
        # Rejected completion — return ticket to In Progress
        if not payload.rejection_reason or len(payload.rejection_reason.strip()) < 5:
            raise HTTPException(
                status_code=400,
                detail="A detailed rejection reason (minimum 5 characters) is required when rejecting repair completion."
            )

        repair.is_verified = False
        repair.rejection_reason = payload.rejection_reason.strip()
        repair.status = FaultStatus.IN_PROGRESS
        fault.status = FaultStatus.IN_PROGRESS

        _log_status_transition(
            db, fault, current_user,
            action="Completion Rejected",
            prev_status=prev_status,
            new_status=FaultStatus.IN_PROGRESS.value,
            reason=f"Verification rejected: {payload.rejection_reason.strip()}"
        )

        create_notification(
            db,
            title="Repair Completion Returned",
            message=f"Completion rejected for fault {fault.report_number}. Reason: {payload.rejection_reason.strip()}",
            user_id=repair.technician_id,
            link="/faults"
        )

    db.commit()
    db.refresh(fault)

    log_audit(db, "VERIFY_REPAIR", "RepairJob", str(repair.id), current_user, f"Verification: {payload.is_verified}")
    return _format_fault_response(fault)

# --- Reject Fault Ticket ---
@router.post("/{fault_id}/reject", response_model=FaultReportResponse)
def reject_fault_ticket(
    fault_id: int,
    payload: FaultRejectRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([UserRole.LAB_INSTRUCTOR, UserRole.SERVER, UserRole.ADMIN]))
):
    fault = db.query(FaultReport).filter(FaultReport.id == fault_id).first()
    if not fault:
        raise HTTPException(status_code=404, detail="Fault report not found")
    if not verify_lab_access(current_user, fault.lab_id, db):
        raise HTTPException(status_code=403, detail="Not authorized for this laboratory")

    if not payload.rejection_reason or len(payload.rejection_reason.strip()) < 5:
        raise HTTPException(status_code=400, detail="A mandatory rejection reason (at least 5 characters) is required.")

    prev_status = fault.status.value
    fault.status = FaultStatus.REJECTED
    fault.rejection_reason = payload.rejection_reason.strip()

    if fault.repair_job:
        fault.repair_job.status = FaultStatus.REJECTED

    # If asset was marked FAULT_REPORTED, reset to Working if no other open faults exist
    if fault.asset:
        other_open = db.query(FaultReport).filter(
            FaultReport.asset_id == fault.asset_id,
            FaultReport.id != fault.id,
            FaultReport.status.notin_([FaultStatus.CLOSED, FaultStatus.REJECTED])
        ).count()
        if other_open == 0:
            fault.asset.status = AssetStatus.WORKING

    _log_status_transition(
        db, fault, current_user,
        action="Rejected",
        prev_status=prev_status,
        new_status=FaultStatus.REJECTED.value,
        reason=payload.rejection_reason.strip()
    )
    db.commit()
    db.refresh(fault)

    log_audit(db, "REJECT_FAULT", "FaultReport", str(fault.id), current_user, f"Rejected fault {fault.report_number}")
    return _format_fault_response(fault)

# --- Reopen Closed Ticket ---
@router.post("/{fault_id}/reopen", response_model=FaultReportResponse)
def reopen_fault_ticket(
    fault_id: int,
    payload: FaultReopenRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([UserRole.LAB_INSTRUCTOR, UserRole.SERVER, UserRole.ADMIN]))
):
    fault = db.query(FaultReport).filter(FaultReport.id == fault_id).first()
    if not fault:
        raise HTTPException(status_code=404, detail="Fault report not found")
    if not verify_lab_access(current_user, fault.lab_id, db):
        raise HTTPException(status_code=403, detail="Not authorized for this laboratory")

    if not payload.reopen_reason or len(payload.reopen_reason.strip()) < 5:
        raise HTTPException(status_code=400, detail="A mandatory reopen reason (at least 5 characters) is required.")

    prev_status = fault.status.value
    fault.status = FaultStatus.REOPENED

    if fault.repair_job:
        fault.repair_job.status = FaultStatus.REOPENED
        fault.repair_job.is_verified = False

    if fault.asset:
        fault.asset.status = AssetStatus.FAULT_REPORTED

    _log_status_transition(
        db, fault, current_user,
        action="Reopened",
        prev_status=prev_status,
        new_status=FaultStatus.REOPENED.value,
        reason=payload.reopen_reason.strip()
    )
    db.commit()
    db.refresh(fault)

    create_notification(
        db,
        title="Fault Ticket Reopened",
        message=f"Ticket {fault.report_number} was reopened by {current_user.full_name}: {payload.reopen_reason.strip()}",
        role=UserRole.TECHNICIAN,
        link="/faults"
    )

    log_audit(db, "REOPEN_FAULT", "FaultReport", str(fault.id), current_user, f"Reopened fault {fault.report_number}")
    return _format_fault_response(fault)

# --- Recommend Replacement ---
@router.post("/repairs/{repair_id}/recommend-replacement", response_model=FaultReportResponse)
def recommend_replacement(
    repair_id: int,
    payload: FaultRejectRequest,  # uses rejection_reason as reason
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([UserRole.TECHNICIAN, UserRole.ADMIN, UserRole.LAB_INSTRUCTOR]))
):
    repair = db.query(RepairJob).filter(RepairJob.id == repair_id).first()
    if not repair:
        raise HTTPException(status_code=404, detail="Repair job not found")

    fault = repair.fault_report
    prev_status = fault.status.value

    reason = payload.rejection_reason.strip()
    if len(reason) < 5:
        raise HTTPException(status_code=400, detail="A detailed justification is required for replacement recommendation.")

    repair.replacement_recommended = True
    repair.unable_to_repair_reason = reason
    repair.status = FaultStatus.REPLACEMENT_RECOMMENDED
    fault.status = FaultStatus.REPLACEMENT_RECOMMENDED

    if fault.asset:
        fault.asset.status = AssetStatus.REPLACEMENT_REQUESTED

    _log_status_transition(
        db, fault, current_user,
        action="Replacement Recommended",
        prev_status=prev_status,
        new_status=FaultStatus.REPLACEMENT_RECOMMENDED.value,
        reason=reason
    )
    db.commit()
    db.refresh(fault)

    create_notification(
        db,
        title="Equipment Replacement Recommended",
        message=f"Replacement recommended for {fault.asset.name if fault.asset else 'item'} (Ticket {fault.report_number}): {reason}",
        role=UserRole.ADMIN,
        link="/faults"
    )

    log_audit(db, "RECOMMEND_REPLACEMENT", "RepairJob", str(repair.id), current_user, f"Recommended replacement for {fault.report_number}")
    return _format_fault_response(fault)

# --- Store In-charge Warranty Verification & Service Provider Repair Update (Part 7) ---
@router.put("/{fault_id}/warranty-repair-update", response_model=FaultReportResponse)
def update_warranty_repair_workflow(
    fault_id: int,
    payload: FaultWarrantyRepairUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    if current_user.role != UserRole.SERVER:
        raise HTTPException(status_code=403, detail="Only Store In-charge (Server) can manage warranty & service provider repair stages.")
    fault = db.query(FaultReport).filter(FaultReport.id == fault_id).first()
    if not fault:
        raise HTTPException(status_code=404, detail="Fault report not found")

    if payload.warranty_verified is not None:
        fault.warranty_verified = payload.warranty_verified
    if payload.warranty_covered is not None:
        fault.warranty_covered = payload.warranty_covered
    if payload.warranty_verification_notes is not None:
        fault.warranty_verification_notes = payload.warranty_verification_notes.strip()
    if payload.service_provider_name is not None:
        fault.service_provider_name = payload.service_provider_name.strip()
    if payload.service_provider_contact is not None:
        fault.service_provider_contact = payload.service_provider_contact.strip()
    if payload.repair_quotation_ref is not None:
        fault.repair_quotation_ref = payload.repair_quotation_ref.strip()
    if payload.estimated_repair_cost is not None:
        fault.estimated_repair_cost = payload.estimated_repair_cost
    if payload.estimated_repair_days is not None:
        fault.estimated_repair_days = payload.estimated_repair_days
    if payload.repair_workflow_stage is not None:
        fault.repair_workflow_stage = payload.repair_workflow_stage
    if payload.repair_warranty_info is not None:
        fault.repair_warranty_info = payload.repair_warranty_info.strip()
    if payload.service_report_url is not None:
        fault.service_report_url = payload.service_report_url.strip()

    _log_status_transition(
        db, fault, current_user,
        action=f"Store Warranty/Service Update: {fault.repair_workflow_stage or 'Reviewed'}",
        prev_status=fault.status.value,
        new_status=fault.status.value,
        reason=payload.warranty_verification_notes or f"Stage updated to {fault.repair_workflow_stage}"
    )
    db.commit()
    db.refresh(fault)

    create_notification(
        db,
        title=f"Repair & Warranty Update ({fault.report_number})",
        message=f"Store In-charge updated {fault.title} -> Stage: {fault.repair_workflow_stage}.",
        user_id=fault.reported_by_id,
        link="/faults"
    )
    log_audit(db, "WARRANTY_REPAIR_UPDATE", "FaultReport", str(fault.id), current_user, f"Stage: {fault.repair_workflow_stage}")
    return _format_fault_response(fault)


# --- Secure File Upload for Photos / Attachments ---
@router.post("/upload-attachment")
async def upload_fault_attachment(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user)
):
    """Safely validates and stores an uploaded fault photo or PDF report."""
    if current_user.role not in [UserRole.LAB_INSTRUCTOR, UserRole.SERVER]:
        raise HTTPException(status_code=403, detail="Only Lab Instructor and Server can upload fault attachments.")
    filename = file.filename or "attachment"
    ext = os.path.splitext(filename)[1].lower()

    if ext not in ALLOWED_UPLOAD_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type '{ext}'. Allowed extensions: {', '.join(sorted(ALLOWED_UPLOAD_EXTENSIONS))}"
        )

    contents = await file.read()
    if len(contents) > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=400,
            detail=f"File exceeds maximum allowed size of {MAX_FILE_SIZE // (1024*1024)} MB"
        )

    upload_folder = os.path.join(settings.UPLOAD_DIR, "faults")
    os.makedirs(upload_folder, exist_ok=True)

    safe_filename = f"flt_{uuid.uuid4().hex[:12]}{ext}"
    dest_path = os.path.join(upload_folder, safe_filename)

    # Prevent path traversal
    normalized_dest = os.path.normpath(dest_path)
    if not normalized_dest.startswith(os.path.normpath(upload_folder)):
        raise HTTPException(status_code=400, detail="Invalid destination path")

    with open(dest_path, "wb") as f:
        f.write(contents)

    return {
        "filename": safe_filename,
        "url": f"/api/faults/attachments/{safe_filename}",
        "size": len(contents)
    }

@router.get("/attachments/{filename}")
def get_fault_attachment(
    filename: str,
    current_user: User = Depends(get_current_user)
):
    """Securely serves uploaded fault attachments."""
    clean_filename = os.path.basename(filename)
    upload_folder = os.path.join(settings.UPLOAD_DIR, "faults")
    file_path = os.path.join(upload_folder, clean_filename)

    if not os.path.exists(file_path):
        raise HTTPException(status_code=404, detail="Attachment file not found")

    return FileResponse(file_path)

# --- CSV Export ---
@router.get("/export-csv")
def export_faults_csv(
    lab_id: Optional[int] = Query(None),
    status: Optional[str] = Query(None),
    priority: Optional[FaultPriority] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    if current_user.role == UserRole.EXTERNAL_HOD:
        raise HTTPException(status_code=403, detail="External HOD access is restricted to External Lab Exchange")
    query = db.query(FaultReport)

    if current_user.role == UserRole.LAB_INSTRUCTOR:
        assigned_ids = [l.id for l in current_user.assigned_labs]
        query = query.filter(FaultReport.lab_id.in_(assigned_ids))
    elif lab_id:
        if not verify_lab_access(current_user, lab_id, db):
            raise HTTPException(status_code=403, detail="Not authorized for this laboratory")
        query = query.filter(FaultReport.lab_id == lab_id)

    if status:
        query = query.filter(FaultReport.status == status)
    if priority:
        query = query.filter(FaultReport.priority == priority)

    reports = query.order_by(desc(FaultReport.created_at)).all()

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow([
        "Ticket Number", "Title", "Lab", "Asset ID", "Equipment Name", "Category",
        "Priority", "Status", "Safety Hazard", "Reported By", "Reported Date",
        "Technician", "Repair Cost (INR)", "Verification Status"
    ])

    for r in reports:
        writer.writerow([
            r.report_number,
            r.title or "",
            r.laboratory.name if r.laboratory else f"Lab {r.lab_id}",
            r.asset.asset_id if r.asset else "",
            r.asset.name if r.asset else (r.bulk_item.name if r.bulk_item else "General"),
            r.fault_category,
            r.priority.value,
            r.status.value,
            "YES - DANGER" if r.is_safety_hazard else "No",
            r.reported_by.full_name if r.reported_by else "Staff",
            r.created_at.strftime("%Y-%m-%d %H:%M"),
            r.repair_job.technician.full_name if (r.repair_job and r.repair_job.technician) else "Unassigned",
            f"{r.repair_job.repair_cost:.2f}" if (r.repair_job and r.repair_job.repair_cost) else "0.00",
            "Verified & Closed" if (r.repair_job and r.repair_job.is_verified) else r.status.value
        ])

    output.seek(0)
    filename = f"SMVITM_Fault_Reports_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}.csv"
    return Response(
        content=output.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename={filename}"}
    )
