from fastapi import APIRouter, Depends, HTTPException, status, Query, Response, UploadFile, File, Form
from sqlalchemy.orm import Session
from sqlalchemy import desc, asc, or_
from typing import List, Optional
import io
import csv
import math
import os
import shutil
import uuid
from datetime import datetime
from app.core.config import settings
from app.core.database import get_db
from app.core.permissions import get_current_user, require_roles, verify_lab_access
from app.models.models import (
    Asset, BulkInventory, InventoryHistory, Laboratory, User, UserRole, AssetStatus,
    FaultReport, FaultStatus, TransferRequest, RepairJob, EquipmentDocument, EquipmentMovement,
    EquipmentAllocationRecord, EWasteItem, ComponentReplacementHistory,
)
from app.schemas.schemas import (
    AssetCreate, AssetUpdate, AssetStatusUpdate, AssetResponse, AssetDetailResponse,
    PaginatedAssetResponse, InventorySummaryResponse,
    BulkInventoryCreate, BulkInventoryUpdate, BulkInventoryAdjust, BulkInventoryResponse,
    InventoryHistoryResponse, EquipmentDocumentResponse,
    EquipmentAllocationCreate, EquipmentAllocationReturn,
    ComponentReplaceRequest, ComputerSetCreate,
)
from app.services.qr_service import generate_qr_base64
from app.services.audit_service import log_audit
from app.services.notification_service import create_notification

router = APIRouter(prefix="/inventory", tags=["Inventory Management"])

# Validated status transition rules matrix
VALID_TRANSITIONS = {
    AssetStatus.WORKING: [AssetStatus.FAULT_REPORTED, AssetStatus.DAMAGED, AssetStatus.MISSING, AssetStatus.RETIRED],
    AssetStatus.FAULT_REPORTED: [AssetStatus.UNDER_REPAIR, AssetStatus.WORKING, AssetStatus.DAMAGED, AssetStatus.REPLACEMENT_REQUESTED, AssetStatus.RETIRED],
    AssetStatus.UNDER_REPAIR: [AssetStatus.WORKING, AssetStatus.DAMAGED, AssetStatus.REPLACEMENT_REQUESTED, AssetStatus.RETIRED],
    AssetStatus.DAMAGED: [AssetStatus.UNDER_REPAIR, AssetStatus.REPLACEMENT_REQUESTED, AssetStatus.WORKING, AssetStatus.RETIRED],
    AssetStatus.MISSING: [AssetStatus.WORKING, AssetStatus.RETIRED],
    AssetStatus.REPLACEMENT_REQUESTED: [AssetStatus.WORKING, AssetStatus.RETIRED],
    AssetStatus.RETIRED: [] # Immutable by default
}

def _allocation_to_dict(al: EquipmentAllocationRecord) -> dict:
    return {
        "id": al.id,
        "allocation_code": al.allocation_code,
        "equipment_id_code": al.equipment_id_code,
        "equipment_name": al.equipment_name,
        "bulk_id": al.bulk_id,
        "asset_id": al.asset_id,
        "lab_id": al.lab_id,
        "lab_name": al.laboratory.name if al.laboratory else (f"Lab {al.lab_id}" if al.lab_id else "Store Pool"),
        "assigned_to_person": al.assigned_to_person,
        "assigned_department": al.assigned_department,
        "assigned_location": al.assigned_location,
        "allocated_date": al.allocated_date.isoformat() if al.allocated_date else None,
        "returned_date": al.returned_date.isoformat() if al.returned_date else None,
        "condition": al.condition,
        "availability_status": al.availability_status,
        "notes": al.notes,
        "allocated_by_name": al.allocated_by.full_name if al.allocated_by else "Staff",
        "returned_by_name": al.returned_by.full_name if al.returned_by else None,
    }


def _compute_coverage(available: Optional[bool], end_date: Optional[datetime], label: str) -> dict:
    if available is False:
        return {"status": f"No {label}", "days": None, "expiring_soon": False}
    if not end_date:
        return {"status": "Not Recorded", "days": None, "expiring_soon": False}
    now = datetime.utcnow()
    delta_days = (end_date - now).days
    if delta_days < 0:
        return {"status": "Expired", "days": delta_days, "expiring_soon": False}
    if delta_days <= 30:
        return {"status": "Expiring Soon", "days": delta_days, "expiring_soon": True}
    return {"status": "Active", "days": delta_days, "expiring_soon": False}


def _asset_to_response_dict(asset: Asset) -> dict:
    w_cov = _compute_coverage(asset.warranty_available, asset.warranty_expiry, "Warranty")
    g_cov = _compute_coverage(asset.guarantee_available, asset.guarantee_end_date, "Guarantee")
    default_condition = asset.condition or asset.status.value
    default_location_status = asset.location_status or (
        "Assigned to Laboratory" if asset.status != AssetStatus.RETIRED else "Retired / Disposed"
    )
    return {
        "id": asset.id,
        "asset_id": asset.asset_id,
        "name": asset.name,
        "category": asset.category,
        "serial_number": asset.serial_number,
        "manufacturer": asset.manufacturer,
        "model": asset.model,
        "department_id": asset.department_id,
        "lab_id": asset.lab_id,
        "lab_name": asset.laboratory.name if asset.laboratory else f"Lab {asset.lab_id}",
        "location_in_lab": asset.location_in_lab,
        "purchase_date": asset.purchase_date,
        "purchase_cost": asset.purchase_cost,
        "warranty_expiry": asset.warranty_expiry,
        "status": asset.status,
        "qr_code": asset.qr_code,
        "is_active": asset.is_active,
        "telemetry": {
            "is_online": asset.telemetry.is_online,
            "ip_address": asset.telemetry.ip_address,
            "cpu_usage": asset.telemetry.cpu_usage,
            "ram_usage": asset.telemetry.ram_usage,
            "disk_usage": asset.telemetry.disk_usage,
            "temperature": asset.telemetry.temperature,
            "hardware_status": asset.telemetry.hardware_status,
            "auto_detected_issue": asset.telemetry.auto_detected_issue,
            "last_heartbeat_at": asset.telemetry.last_heartbeat_at.isoformat() if asset.telemetry.last_heartbeat_at else None
        } if asset.telemetry else None,
        "created_at": asset.created_at,
        "updated_at": asset.updated_at,

        "brand": asset.brand,
        "technical_specs": asset.technical_specs,
        "quantity": asset.quantity if asset.quantity is not None else 1,
        "condition": default_condition,
        "location_status": default_location_status,
        "current_custodian": asset.current_custodian,
        "previous_location": asset.previous_location,
        "last_movement_at": asset.last_movement_at,
        "expected_return_date": asset.expected_return_date,

        "po_or_invoice_number": asset.po_or_invoice_number,
        "total_purchase_cost": asset.total_purchase_cost,
        "purchase_ref_number": asset.purchase_ref_number,
        "installation_date": asset.installation_date,
        "supplier_name": asset.supplier_name,
        "supplier_address": asset.supplier_address,
        "supplier_contact_person": asset.supplier_contact_person,
        "supplier_phone": asset.supplier_phone,
        "supplier_email": asset.supplier_email,
        "supplier_website": asset.supplier_website,
        "manufacturer_contact": asset.manufacturer_contact,
        "service_centre_details": asset.service_centre_details,
        "service_provider_contact": asset.service_provider_contact,

        "warranty_available": asset.warranty_available,
        "warranty_start_date": asset.warranty_start_date,
        "warranty_duration": asset.warranty_duration,
        "warranty_terms": asset.warranty_terms,
        "warranty_covered_parts": asset.warranty_covered_parts,
        "extended_warranty_info": asset.extended_warranty_info,
        "warranty_status": w_cov["status"],
        "remaining_warranty_days": w_cov["days"],
        "warranty_expiring_soon": w_cov["expiring_soon"],

        "guarantee_available": asset.guarantee_available,
        "guarantee_start_date": asset.guarantee_start_date,
        "guarantee_end_date": asset.guarantee_end_date,
        "guarantee_duration": asset.guarantee_duration,
        "guarantee_status": g_cov["status"],
        "remaining_guarantee_days": g_cov["days"],
        "guarantee_expiring_soon": g_cov["expiring_soon"],
        "defect_count": asset.defect_count if asset.defect_count is not None else 0,
        "tracking_type": getattr(asset, "tracking_type", None) or "Individual Asset",
        "expected_lifespan_years": getattr(asset, "expected_lifespan_years", None),
        "age_years": round((datetime.utcnow() - asset.purchase_date).days / 365.25, 2) if asset.purchase_date else None,
        "remaining_lifespan_years": (
            round(float(asset.expected_lifespan_years) - ((datetime.utcnow() - asset.purchase_date).days / 365.25), 2)
            if (asset.purchase_date and getattr(asset, "expected_lifespan_years", None))
            else None
        ),
        "lifespan_status": (
            ("End of Lifespan Approaching" if ((datetime.utcnow() - asset.purchase_date).days / 365.25) >= (float(asset.expected_lifespan_years) * 0.8) else "Healthy")
            if (asset.purchase_date and getattr(asset, "expected_lifespan_years", None))
            else "Not Recorded"
        ),
        "is_computer_set": bool(getattr(asset, "is_computer_set", False)),
        "parent_asset_id": getattr(asset, "parent_asset_id", None),
        "computer_set_code": getattr(asset, "computer_set_code", None),
        "component_role": getattr(asset, "component_role", None),
        "room_type": (
            getattr(asset.laboratory, "room_type", None)
            or ("Classroom" if asset.laboratory and ("classroom" in asset.laboratory.name.lower() or "cls" in asset.laboratory.code.lower()) else "Lab")
        ) if asset.laboratory else "Lab",
    }

def _bulk_to_response_dict(b: BulkInventory, db: Optional[Session] = None) -> dict:
    in_use = 0
    if db is not None:
        in_use = db.query(EquipmentAllocationRecord).filter(
            EquipmentAllocationRecord.bulk_id == b.id,
            EquipmentAllocationRecord.availability_status == "In Use"
        ).count()
    remaining = max(0, (b.working_quantity or 0) - in_use)
    return {
        "id": b.id,
        "name": b.name,
        "category": b.category,
        "department_id": b.department_id,
        "lab_id": b.lab_id,
        "lab_name": b.laboratory.name if b.laboratory else f"Lab {b.lab_id}",
        "room_type": (
            getattr(b.laboratory, "room_type", None)
            or ("Classroom" if b.laboratory and ("classroom" in b.laboratory.name.lower() or "cls" in b.laboratory.code.lower()) else "Lab")
        ) if b.laboratory else "Lab",
        "tracking_type": getattr(b, "tracking_type", None) or "Bulk Item",
        "total_quantity": b.total_quantity,
        "working_quantity": b.working_quantity,
        "damaged_quantity": b.damaged_quantity,
        "missing_quantity": b.missing_quantity,
        "under_repair_quantity": b.under_repair_quantity,
        "min_threshold": b.min_threshold,
        "in_use_count": in_use,
        "remaining_available": remaining,
        "is_low_stock": remaining < b.min_threshold,
        "qr_code": b.qr_code,
        "created_at": b.created_at,
        "updated_at": b.updated_at
    }

# --- Summary Metrics ---
@router.get("/summary", response_model=InventorySummaryResponse)
def get_inventory_summary(
    lab_id: Optional[int] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    if current_user.role == UserRole.EXTERNAL_HOD:
        raise HTTPException(status_code=403, detail="External HOD access is restricted to External Lab Exchange")
    query = db.query(Asset)
    bulk_query = db.query(BulkInventory)

    if lab_id:
        if not verify_lab_access(current_user, lab_id, db):
            raise HTTPException(status_code=403, detail="Not authorized to access this laboratory")
        query = query.filter(Asset.lab_id == lab_id)
        bulk_query = bulk_query.filter(BulkInventory.lab_id == lab_id)
    elif current_user.role == UserRole.LAB_INSTRUCTOR:
        assigned_ids = [l.id for l in current_user.assigned_labs]
        query = query.filter(Asset.lab_id.in_(assigned_ids))
        bulk_query = bulk_query.filter(BulkInventory.lab_id.in_(assigned_ids))

    total_active = query.filter(Asset.is_active == True, Asset.status != AssetStatus.RETIRED).count()
    working = query.filter(Asset.status == AssetStatus.WORKING).count()
    damaged = query.filter(Asset.status == AssetStatus.DAMAGED).count()
    missing = query.filter(Asset.status == AssetStatus.MISSING).count()
    under_repair = query.filter(Asset.status == AssetStatus.UNDER_REPAIR).count()
    fault_reported = query.filter(Asset.status == AssetStatus.FAULT_REPORTED).count()
    retired = query.filter(Asset.status == AssetStatus.RETIRED).count()

    all_bulk = bulk_query.all()
    low_stock = sum(1 for b in all_bulk if b.working_quantity < b.min_threshold)

    return {
        "total_active_assets": total_active,
        "working_assets": working,
        "damaged_assets": damaged,
        "missing_assets": missing,
        "under_repair_assets": under_repair,
        "fault_reported_assets": fault_reported,
        "retired_assets": retired,
        "low_stock_bulk_items": low_stock
    }

# --- Tracked Assets (Paginated & Filtered) ---
@router.get("/assets", response_model=PaginatedAssetResponse)
def get_assets(
    lab_id: Optional[int] = Query(None),
    status: Optional[AssetStatus] = Query(None),
    category: Optional[str] = Query(None),
    search: Optional[str] = Query(None),
    supplier: Optional[str] = Query(None),
    manufacturer: Optional[str] = Query(None),
    condition: Optional[str] = Query(None),
    location_status: Optional[str] = Query(None),
    tracking_type: Optional[str] = Query(None),
    room_type: Optional[str] = Query(None),
    warranty_status: Optional[str] = Query(None),
    guarantee_status: Optional[str] = Query(None),
    include_retired: bool = Query(False),
    page: int = Query(1, ge=1),
    page_size: int = Query(15, ge=1, le=100),
    sort_by: str = Query("created_at"),
    sort_order: str = Query("desc"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    if current_user.role == UserRole.EXTERNAL_HOD:
        raise HTTPException(status_code=403, detail="External HOD access is restricted to External Lab Exchange")
    query = db.query(Asset)
    
    if not include_retired and status != AssetStatus.RETIRED:
        query = query.filter(Asset.status != AssetStatus.RETIRED, Asset.is_active == True)

    if lab_id:
        if not verify_lab_access(current_user, lab_id, db):
            raise HTTPException(status_code=403, detail="Not authorized to access this laboratory")
        query = query.filter(Asset.lab_id == lab_id)
    elif current_user.role == UserRole.LAB_INSTRUCTOR:
        assigned_ids = [l.id for l in current_user.assigned_labs]
        query = query.filter(Asset.lab_id.in_(assigned_ids))

    if status:
        query = query.filter(Asset.status == status)
    if category:
        query = query.filter(Asset.category.ilike(f"%{category}%"))
    if supplier:
        query = query.filter(Asset.supplier_name.ilike(f"%{supplier.strip()}%"))
    if manufacturer:
        query = query.filter(Asset.manufacturer.ilike(f"%{manufacturer.strip()}%"))
    if condition:
        query = query.filter(Asset.condition.ilike(f"%{condition.strip()}%"))
    if location_status:
        query = query.filter(Asset.location_status.ilike(f"%{location_status.strip()}%"))
    if tracking_type:
        query = query.filter(Asset.tracking_type.ilike(f"%{tracking_type.strip()}%"))
    if room_type:
        matching_lab_ids = [
            l.id for l in db.query(Laboratory).all()
            if ((getattr(l, "room_type", None) or ("Classroom" if "classroom" in l.name.lower() or "cls" in l.code.lower() else "Lab")).lower() == room_type.strip().lower())
        ]
        query = query.filter(Asset.lab_id.in_(matching_lab_ids)) if matching_lab_ids else query.filter(Asset.id == -1)
    if search:
        search_term = f"%{search.strip()}%"
        query = query.filter(
            (Asset.name.ilike(search_term)) |
            (Asset.asset_id.ilike(search_term)) |
            (Asset.serial_number.ilike(search_term)) |
            (Asset.location_in_lab.ilike(search_term)) |
            (Asset.supplier_name.ilike(search_term)) |
            (Asset.manufacturer.ilike(search_term)) |
            (Asset.model.ilike(search_term))
        )

    # Sorting
    sort_column = getattr(Asset, sort_by, Asset.created_at)
    if sort_order.lower() == "asc":
        query = query.order_by(asc(sort_column))
    else:
        query = query.order_by(desc(sort_column))

    if warranty_status or guarantee_status:
        all_rows = query.all()
        filtered = []
        for a in all_rows:
            d = _asset_to_response_dict(a)
            if warranty_status and warranty_status.lower() not in d["warranty_status"].lower():
                continue
            if guarantee_status and guarantee_status.lower() not in d["guarantee_status"].lower():
                continue
            filtered.append(d)
        total = len(filtered)
        total_pages = max(1, math.ceil(total / page_size))
        offset = (page - 1) * page_size
        items = filtered[offset:offset + page_size]
        return {
            "items": items,
            "total": total,
            "page": page,
            "page_size": page_size,
            "total_pages": total_pages
        }

    total = query.count()
    total_pages = max(1, math.ceil(total / page_size))
    offset = (page - 1) * page_size
    records = query.offset(offset).limit(page_size).all()

    items = [_asset_to_response_dict(a) for a in records]

    return {
        "items": items,
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": total_pages
    }

@router.get("/assets/{asset_id}", response_model=AssetResponse)
def get_asset_by_id(asset_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    asset = db.query(Asset).filter(Asset.id == asset_id).first()
    if not asset:
        raise HTTPException(status_code=404, detail="Asset not found")
    if not verify_lab_access(current_user, asset.lab_id, db):
        raise HTTPException(status_code=403, detail="Not authorized to access this laboratory")
    return _asset_to_response_dict(asset)

@router.get("/assets/{asset_id}/details", response_model=AssetDetailResponse)
def get_asset_details(
    asset_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    asset = db.query(Asset).filter(Asset.id == asset_id).first()
    if not asset:
        raise HTTPException(status_code=404, detail="Asset not found")
    if not verify_lab_access(current_user, asset.lab_id, db):
        raise HTTPException(status_code=403, detail="Not authorized to access this laboratory")

    histories = db.query(InventoryHistory).filter(InventoryHistory.asset_id == asset.id).order_by(desc(InventoryHistory.timestamp)).all()
    history_list = []
    for h in histories:
        history_list.append({
            "id": h.id,
            "asset_id": h.asset_id,
            "bulk_id": h.bulk_id,
            "user_id": h.user_id,
            "user_name": h.user.full_name if h.user else "System",
            "action": h.action,
            "previous_status": h.previous_status,
            "new_status": h.new_status,
            "quantity_changed": h.quantity_changed,
            "reason": h.reason,
            "timestamp": h.timestamp
        })

    active_fault = db.query(FaultReport).filter(
        FaultReport.asset_id == asset.id,
        FaultReport.status.notin_([FaultStatus.RESOLVED, FaultStatus.CLOSED])
    ).first()

    docs = db.query(EquipmentDocument).filter(EquipmentDocument.asset_id == asset.id).order_by(desc(EquipmentDocument.uploaded_at)).all()
    doc_list = [{
        "id": d.id,
        "asset_id": d.asset_id,
        "document_type": d.document_type,
        "title": d.title,
        "file_url": d.file_url,
        "notes": d.notes,
        "uploaded_by_id": d.uploaded_by_id,
        "uploaded_by_name": d.uploaded_by.full_name if d.uploaded_by else "System",
        "uploaded_at": d.uploaded_at,
    } for d in docs]

    movements = db.query(EquipmentMovement).filter(EquipmentMovement.asset_id == asset.id).order_by(desc(EquipmentMovement.handover_at)).all()
    movement_list = [{
        "id": m.id,
        "tracking_id": m.tracking_id,
        "movement_type": m.movement_type,
        "from_location": m.from_location,
        "to_location": m.to_location,
        "responsible_person": m.responsible_person or m.technician_name or m.service_centre_name,
        "status": m.status,
        "service_stage": m.service_stage,
        "handover_at": m.handover_at.isoformat() if m.handover_at else None,
        "expected_return_date": m.expected_return_date.isoformat() if m.expected_return_date else None,
        "actual_return_at": m.actual_return_at.isoformat() if m.actual_return_at else None,
        "actual_repair_cost": m.actual_repair_cost,
        "return_confirmed": m.return_confirmed,
    } for m in movements]

    repair_jobs = db.query(RepairJob).join(FaultReport, RepairJob.fault_id == FaultReport.id).filter(FaultReport.asset_id == asset.id).all()
    previous_repairs = sum((rj.repair_cost or 0.0) for rj in repair_jobs) + sum((m.actual_repair_cost or 0.0) for m in movements)

    active_fault_dict = None
    if active_fault:
        active_fault_dict = {
            "id": active_fault.id,
            "report_number": active_fault.report_number,
            "title": active_fault.title,
            "fault_category": active_fault.fault_category,
            "priority": active_fault.priority.value if hasattr(active_fault.priority, "value") else str(active_fault.priority),
            "status": active_fault.status.value if hasattr(active_fault.status, "value") else str(active_fault.status),
            "description": active_fault.description,
            "condition_reported": active_fault.condition_reported,
            "repair_workflow_stage": active_fault.repair_workflow_stage,
            "service_provider_name": active_fault.service_provider_name,
            "warranty_covered": active_fault.warranty_covered,
            "parts_requested": active_fault.repair_job.parts_requested if active_fault.repair_job else None,
            "diagnosis": active_fault.repair_job.diagnosis if active_fault.repair_job else None,
            "created_at": active_fault.created_at.isoformat() if active_fault.created_at else None,
        }

    all_asset_faults = db.query(FaultReport).filter(FaultReport.asset_id == asset.id).order_by(desc(FaultReport.created_at)).all()
    defect_history = [{
        "id": f.id,
        "report_number": f.report_number,
        "defect_occurrence_number": f.defect_occurrence_number,
        "title": f.title,
        "fault_category": f.fault_category,
        "status": f.status.value if hasattr(f.status, "value") else str(f.status),
        "auto_warranty_status": f.auto_warranty_status,
        "repair_cost": (f.repair_job.repair_cost if f.repair_job else f.estimated_repair_cost) or 0.0,
        "diagnosis": f.repair_job.diagnosis if f.repair_job else None,
        "work_performed": f.repair_job.work_performed if f.repair_job else None,
        "reported_at": f.created_at.isoformat() if f.created_at else None,
    } for f in all_asset_faults]

    asset_allocs = db.query(EquipmentAllocationRecord).filter(EquipmentAllocationRecord.asset_id == asset.id).order_by(desc(EquipmentAllocationRecord.allocated_date)).all()
    alloc_list = [_allocation_to_dict(al) for al in asset_allocs]

    linked_components = db.query(Asset).filter(
        (Asset.parent_asset_id == asset.id) |
        ((Asset.computer_set_code == asset.computer_set_code) & (Asset.id != asset.id) & (Asset.computer_set_code.isnot(None)))
    ).all() if (getattr(asset, "is_computer_set", False) or getattr(asset, "computer_set_code", None)) else []

    comp_rep_filters = [
        ComponentReplacementHistory.computer_set_id == asset.id,
        ComponentReplacementHistory.old_component_id == asset.id,
        ComponentReplacementHistory.new_component_id == asset.id,
    ]
    if asset.computer_set_code:
        comp_rep_filters.append(
            ComponentReplacementHistory.computer_set_code == asset.computer_set_code
        )
    comp_rep_history = db.query(ComponentReplacementHistory).filter(
        or_(*comp_rep_filters)
    ).order_by(desc(ComponentReplacementHistory.replaced_at)).all()

    base_dict = _asset_to_response_dict(asset)
    base_dict.update({
        "laboratory_name": asset.laboratory.name if asset.laboratory else f"Lab {asset.lab_id}",
        "department_name": asset.laboratory.department.name if (asset.laboratory and asset.laboratory.department) else "AI & DS",
        "history": history_list,
        "active_fault": active_fault_dict,
        "documents": doc_list,
        "movements": movement_list,
        "previous_repair_expenses": round(float(previous_repairs), 2),
        "defect_history": defect_history,
        "allocations": alloc_list,
        "components": [_asset_to_response_dict(c) for c in linked_components],
        "component_replacements": [{
            "id": r.id,
            "computer_set_code": r.computer_set_code,
            "component_role": r.component_role,
            "old_component_code": r.old_component_code,
            "old_component_name": r.old_component_name,
            "old_component_new_condition": r.old_component_new_condition,
            "new_component_code": r.new_component_code,
            "new_component_name": r.new_component_name,
            "source_set_code": r.source_set_code,
            "reason": r.reason,
            "replaced_by_name": r.replaced_by.full_name if r.replaced_by else "Staff",
            "replaced_at": r.replaced_at.isoformat() if r.replaced_at else None,
        } for r in comp_rep_history],
    })
    return base_dict

EXTENDED_ASSET_FIELDS = (
    "brand", "technical_specs", "quantity", "condition", "location_status", "current_custodian",
    "po_or_invoice_number", "total_purchase_cost", "purchase_ref_number", "installation_date",
    "supplier_name", "supplier_address", "supplier_contact_person", "supplier_phone",
    "supplier_email", "supplier_website", "manufacturer_contact", "service_centre_details",
    "service_provider_contact", "warranty_available", "warranty_start_date", "warranty_duration",
    "warranty_terms", "warranty_covered_parts", "extended_warranty_info",
    "guarantee_available", "guarantee_start_date", "guarantee_end_date", "guarantee_duration",
    "tracking_type", "expected_lifespan_years", "is_computer_set", "parent_asset_id",
    "computer_set_code", "component_role",
)


def _apply_extended_asset_fields(asset: Asset, payload) -> None:
    for field in EXTENDED_ASSET_FIELDS:
        val = getattr(payload, field, None)
        if val is not None:
            setattr(asset, field, val.strip() if isinstance(val, str) else val)


@router.get("/assets/{asset_id}/documents", response_model=List[EquipmentDocumentResponse])
def list_asset_documents(
    asset_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    asset = db.query(Asset).filter(Asset.id == asset_id).first()
    if not asset:
        raise HTTPException(status_code=404, detail="Asset not found")
    if not verify_lab_access(current_user, asset.lab_id, db):
        raise HTTPException(status_code=403, detail="Not authorized for this laboratory")
    docs = db.query(EquipmentDocument).filter(EquipmentDocument.asset_id == asset.id).order_by(desc(EquipmentDocument.uploaded_at)).all()
    return [{
        "id": d.id,
        "asset_id": d.asset_id,
        "document_type": d.document_type,
        "title": d.title,
        "file_url": d.file_url,
        "notes": d.notes,
        "uploaded_by_id": d.uploaded_by_id,
        "uploaded_by_name": d.uploaded_by.full_name if d.uploaded_by else "System",
        "uploaded_at": d.uploaded_at,
    } for d in docs]


@router.post("/assets/{asset_id}/documents", response_model=EquipmentDocumentResponse)
def upload_asset_document(
    asset_id: int,
    document_type: str = Form(...),
    title: str = Form(...),
    notes: Optional[str] = Form(None),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([UserRole.SERVER, UserRole.ADMIN, UserRole.LAB_INSTRUCTOR, UserRole.TECHNICIAN]))
):
    asset = db.query(Asset).filter(Asset.id == asset_id).first()
    if not asset:
        raise HTTPException(status_code=404, detail="Asset not found")
    if not verify_lab_access(current_user, asset.lab_id, db):
        raise HTTPException(status_code=403, detail="Not authorized for this laboratory")

    docs_dir = os.path.join(settings.UPLOAD_DIR, "equipment_docs")
    os.makedirs(docs_dir, exist_ok=True)
    ext = os.path.splitext(file.filename or "")[1] or ".pdf"
    safe_name = f"asset_{asset.id}_{uuid.uuid4().hex[:10]}{ext}"
    dest_path = os.path.join(docs_dir, safe_name)
    with open(dest_path, "wb") as f_out:
        shutil.copyfileobj(file.file, f_out)

    file_url = f"/uploads/equipment_docs/{safe_name}"
    doc = EquipmentDocument(
        asset_id=asset.id,
        document_type=document_type.strip(),
        title=title.strip(),
        file_url=file_url,
        notes=notes.strip() if notes else None,
        uploaded_by_id=current_user.id,
    )
    db.add(doc)
    db.commit()
    db.refresh(doc)
    log_audit(db, "UPLOAD_EQUIPMENT_DOC", "Asset", str(asset.id), current_user, f"Uploaded {document_type}: {title}")
    return {
        "id": doc.id,
        "asset_id": doc.asset_id,
        "document_type": doc.document_type,
        "title": doc.title,
        "file_url": doc.file_url,
        "notes": doc.notes,
        "uploaded_by_id": doc.uploaded_by_id,
        "uploaded_by_name": current_user.full_name,
        "uploaded_at": doc.uploaded_at,
    }

@router.post("/assets", response_model=AssetResponse)
def create_asset(
    payload: AssetCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([UserRole.LAB_INSTRUCTOR, UserRole.SERVER, UserRole.ADMIN]))
):
    if not verify_lab_access(current_user, payload.lab_id, db):
        raise HTTPException(status_code=403, detail="Not authorized for this laboratory")

    clean_asset_id = payload.asset_id.strip()
    existing = db.query(Asset).filter(Asset.asset_id == clean_asset_id).first()
    if existing:
        raise HTTPException(status_code=400, detail=f"Asset ID '{clean_asset_id}' is already registered")

    if payload.serial_number and payload.serial_number.strip():
        clean_sn = payload.serial_number.strip()
        existing_sn = db.query(Asset).filter(Asset.serial_number == clean_sn).first()
        if existing_sn:
            raise HTTPException(status_code=400, detail=f"Serial Number '{clean_sn}' is already registered to another asset ({existing_sn.asset_id})")

    qr_token = f"ASSET:{clean_asset_id}"
    new_asset = Asset(
        asset_id=clean_asset_id,
        name=payload.name.strip(),
        category=payload.category.strip(),
        serial_number=payload.serial_number.strip() if payload.serial_number else None,
        manufacturer=payload.manufacturer.strip() if payload.manufacturer else None,
        model=payload.model.strip() if payload.model else None,
        department_id=payload.department_id,
        lab_id=payload.lab_id,
        location_in_lab=payload.location_in_lab.strip() if payload.location_in_lab else None,
        purchase_date=payload.purchase_date,
        purchase_cost=payload.purchase_cost,
        warranty_expiry=payload.warranty_expiry,
        status=payload.status or AssetStatus.WORKING,
        qr_code=qr_token,
        is_active=True
    )
    _apply_extended_asset_fields(new_asset, payload)
    if not new_asset.condition:
        new_asset.condition = new_asset.status.value
    if not new_asset.location_status:
        new_asset.location_status = "Assigned to Laboratory"
    db.add(new_asset)
    db.commit()
    db.refresh(new_asset)

    # Initial history log
    history = InventoryHistory(
        asset_id=new_asset.id,
        user_id=current_user.id,
        action="Registration",
        new_status=new_asset.status.value,
        reason="Initial asset registration"
    )
    db.add(history)
    db.commit()

    log_audit(
        db, "CREATE_ASSET", "Asset", str(new_asset.id), current_user,
        details=f"Registered asset {new_asset.asset_id}",
        asset_code=new_asset.asset_id,
        lab_name=new_asset.laboratory.name if new_asset.laboratory else f"Lab {new_asset.lab_id}",
        department_name=new_asset.department.name if new_asset.department else "AI & Data Science",
    )
    return _asset_to_response_dict(new_asset)

@router.put("/assets/{asset_id}", response_model=AssetResponse)
def update_asset(
    asset_id: int,
    payload: AssetUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([UserRole.LAB_INSTRUCTOR, UserRole.SERVER, UserRole.ADMIN]))
):
    asset = db.query(Asset).filter(Asset.id == asset_id).first()
    if not asset:
        raise HTTPException(status_code=404, detail="Asset not found")
    if not verify_lab_access(current_user, asset.lab_id, db):
        raise HTTPException(status_code=403, detail="Not authorized for this laboratory")

    if payload.lab_id and payload.lab_id != asset.lab_id:
        if not verify_lab_access(current_user, payload.lab_id, db):
            raise HTTPException(status_code=403, detail="Not authorized for destination laboratory")
        asset.lab_id = payload.lab_id

    if payload.serial_number is not None and payload.serial_number.strip():
        clean_sn = payload.serial_number.strip()
        existing_sn = db.query(Asset).filter(Asset.serial_number == clean_sn, Asset.id != asset.id).first()
        if existing_sn:
            raise HTTPException(status_code=400, detail=f"Serial Number '{clean_sn}' is already registered to {existing_sn.asset_id}")
        asset.serial_number = clean_sn
    elif payload.serial_number == "":
        asset.serial_number = None

    if payload.name:
        asset.name = payload.name.strip()
    if payload.category:
        asset.category = payload.category.strip()
    if payload.manufacturer is not None:
        asset.manufacturer = payload.manufacturer.strip() if payload.manufacturer else None
    if payload.model is not None:
        asset.model = payload.model.strip() if payload.model else None
    if payload.location_in_lab is not None:
        asset.location_in_lab = payload.location_in_lab.strip() if payload.location_in_lab else None
    if payload.purchase_date is not None:
        asset.purchase_date = payload.purchase_date
    if payload.purchase_cost is not None:
        asset.purchase_cost = payload.purchase_cost
    if payload.warranty_expiry is not None:
        asset.warranty_expiry = payload.warranty_expiry
    _apply_extended_asset_fields(asset, payload)

    db.commit()
    db.refresh(asset)

    history = InventoryHistory(
        asset_id=asset.id,
        user_id=current_user.id,
        action="Metadata Edit",
        reason=payload.reason or "Asset details updated"
    )
    db.add(history)
    db.commit()

    log_audit(
        db, "UPDATE_ASSET", "Asset", str(asset.id), current_user,
        details=f"Updated asset {asset.asset_id}",
        asset_code=asset.asset_id,
        lab_name=asset.laboratory.name if asset.laboratory else f"Lab {asset.lab_id}",
        department_name=asset.department.name if asset.department else "AI & Data Science",
    )
    return _asset_to_response_dict(asset)

@router.put("/assets/{asset_id}/status", response_model=AssetResponse)
def update_asset_status(
    asset_id: int,
    payload: AssetStatusUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([UserRole.LAB_INSTRUCTOR, UserRole.TECHNICIAN, UserRole.SERVER, UserRole.ADMIN]))
):
    asset = db.query(Asset).filter(Asset.id == asset_id).first()
    if not asset:
        raise HTTPException(status_code=404, detail="Asset not found")
    if not verify_lab_access(current_user, asset.lab_id, db):
        raise HTTPException(status_code=403, detail="Not authorized for this laboratory")

    if not payload.reason or len(payload.reason.strip()) < 3:
        raise HTTPException(status_code=400, detail="A descriptive reason (at least 3 characters) is required for status transitions.")

    prev_status = asset.status
    if prev_status == payload.status:
        return _asset_to_response_dict(asset)

    # Validated transition matrix check
    allowed_next = VALID_TRANSITIONS.get(prev_status, [])
    # Only Admin or Server can reactivate retired assets
    if prev_status == AssetStatus.RETIRED and current_user.role not in [UserRole.ADMIN, UserRole.SERVER]:
        raise HTTPException(
            status_code=400,
            detail=f"Asset {asset.asset_id} is retired. Only an Administrator or Server controller can reactivate retired equipment."
        )
    elif prev_status != AssetStatus.RETIRED and payload.status not in allowed_next and current_user.role not in [UserRole.ADMIN, UserRole.SERVER]:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid transition from '{prev_status.value}' to '{payload.status.value}'. Allowed transitions: {[s.value for s in allowed_next]}"
        )

    asset.status = payload.status
    
    # Retirement preserves history and keeps record intact
    if payload.status == AssetStatus.RETIRED:
        asset.is_active = False
    else:
        asset.is_active = True

    history = InventoryHistory(
        asset_id=asset.id,
        user_id=current_user.id,
        action="Status Update",
        previous_status=prev_status.value,
        new_status=payload.status.value,
        reason=payload.reason.strip()
    )
    db.add(history)
    db.commit()
    db.refresh(asset)

    log_audit(db, "UPDATE_ASSET_STATUS", "Asset", str(asset.id), current_user, f"Status changed from {prev_status.value} to {payload.status.value}. Reason: {payload.reason}")
    return _asset_to_response_dict(asset)

# --- Bulk Inventory ---
@router.get("/bulk", response_model=List[BulkInventoryResponse])
def get_bulk_inventory(
    lab_id: Optional[int] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    query = db.query(BulkInventory)
    if lab_id:
        if not verify_lab_access(current_user, lab_id, db):
            raise HTTPException(status_code=403, detail="Not authorized for this laboratory")
        query = query.filter(BulkInventory.lab_id == lab_id)
    elif current_user.role == UserRole.LAB_INSTRUCTOR:
        assigned_ids = [l.id for l in current_user.assigned_labs]
        query = query.filter(BulkInventory.lab_id.in_(assigned_ids))

    items = query.all()
    return [_bulk_to_response_dict(b, db) for b in items]

@router.post("/bulk", response_model=BulkInventoryResponse)
def create_bulk_inventory(
    payload: BulkInventoryCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([UserRole.LAB_INSTRUCTOR, UserRole.SERVER, UserRole.ADMIN]))
):
    if not verify_lab_access(current_user, payload.lab_id, db):
        raise HTTPException(status_code=403, detail="Not authorized for this laboratory")

    calculated_total = (payload.working_quantity + payload.damaged_quantity +
                        payload.missing_quantity + payload.under_repair_quantity)
    if calculated_total != payload.total_quantity:
        raise HTTPException(status_code=400, detail="Quantities do not sum to total quantity")

    qr_token = f"BULK:{payload.lab_id}:{payload.name.replace(' ', '_').upper()}"
    new_bulk = BulkInventory(
        name=payload.name.strip(),
        category=payload.category.strip(),
        department_id=payload.department_id,
        lab_id=payload.lab_id,
        total_quantity=payload.total_quantity,
        working_quantity=payload.working_quantity,
        damaged_quantity=payload.damaged_quantity,
        missing_quantity=payload.missing_quantity,
        under_repair_quantity=payload.under_repair_quantity,
        min_threshold=payload.min_threshold,
        qr_code=qr_token
    )
    db.add(new_bulk)
    db.commit()
    db.refresh(new_bulk)

    history = InventoryHistory(
        bulk_id=new_bulk.id,
        user_id=current_user.id,
        action="Registration",
        quantity_changed=new_bulk.total_quantity,
        reason="Initial bulk inventory setup"
    )
    db.add(history)
    db.commit()

    log_audit(db, "CREATE_BULK", "BulkInventory", str(new_bulk.id), current_user, f"Created bulk {new_bulk.name} (Total: {new_bulk.total_quantity})")
    return _bulk_to_response_dict(new_bulk, db)

@router.put("/bulk/{bulk_id}", response_model=BulkInventoryResponse)
def update_bulk_inventory(
    bulk_id: int,
    payload: BulkInventoryUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([UserRole.LAB_INSTRUCTOR, UserRole.SERVER, UserRole.ADMIN]))
):
    item = db.query(BulkInventory).filter(BulkInventory.id == bulk_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="Bulk item not found")
    if not verify_lab_access(current_user, item.lab_id, db):
        raise HTTPException(status_code=403, detail="Not authorized for this laboratory")
    if payload.name is not None and payload.name.strip():
        item.name = payload.name.strip()
    if payload.category is not None and payload.category.strip():
        item.category = payload.category.strip()
    if payload.min_threshold is not None and payload.min_threshold >= 0:
        item.min_threshold = payload.min_threshold
    db.add(InventoryHistory(
        bulk_id=item.id,
        user_id=current_user.id,
        action="Bulk Metadata Edit",
        reason=f"Updated bulk item metadata ({item.name}, category: {item.category}, min threshold: {item.min_threshold})"
    ))
    db.commit()
    db.refresh(item)
    log_audit(db, "UPDATE_BULK", "BulkInventory", str(item.id), current_user, f"Updated bulk item {item.name}")
    return _bulk_to_response_dict(item, db)


@router.put("/bulk/{bulk_id}/adjust", response_model=BulkInventoryResponse)
def adjust_bulk_inventory(
    bulk_id: int,
    payload: BulkInventoryAdjust,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([UserRole.LAB_INSTRUCTOR, UserRole.SERVER, UserRole.ADMIN]))
):
    item = db.query(BulkInventory).filter(BulkInventory.id == bulk_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="Bulk item not found")
    if not verify_lab_access(current_user, item.lab_id, db):
        raise HTTPException(status_code=403, detail="Not authorized for this laboratory")

    if not payload.reason or len(payload.reason.strip()) < 3:
        raise HTTPException(status_code=400, detail="A descriptive reason is required for inventory adjustments.")

    new_total = (payload.working_quantity + payload.damaged_quantity +
                 payload.missing_quantity + payload.under_repair_quantity)
    if new_total < 0:
        raise HTTPException(status_code=400, detail="Invalid negative quantities")

    prev_working = item.working_quantity
    item.total_quantity = new_total
    item.working_quantity = payload.working_quantity
    item.damaged_quantity = payload.damaged_quantity
    item.missing_quantity = payload.missing_quantity
    item.under_repair_quantity = payload.under_repair_quantity

    history = InventoryHistory(
        bulk_id=item.id,
        user_id=current_user.id,
        action="Bulk Adjustment",
        quantity_changed=payload.working_quantity - prev_working,
        reason=payload.reason.strip()
    )
    db.add(history)
    db.commit()
    db.refresh(item)

    # Check for low-stock threshold alert
    if item.working_quantity < item.min_threshold:
        create_notification(
            db,
            title="Low-Stock Alert",
            message=f"Working quantity of {item.name} in Lab {item.lab_id} is {item.working_quantity}, below minimum threshold of {item.min_threshold}.",
            role=UserRole.LAB_INSTRUCTOR,
            link=f"/inventory?lab={item.lab_id}"
        )

    log_audit(db, "ADJUST_BULK", "BulkInventory", str(item.id), current_user, f"Adjusted {item.name}. Reason: {payload.reason}")
    return _bulk_to_response_dict(item, db)

@router.get("/history/{asset_id}", response_model=List[InventoryHistoryResponse])
def get_asset_history(asset_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    histories = db.query(InventoryHistory).filter(InventoryHistory.asset_id == asset_id).order_by(desc(InventoryHistory.timestamp)).all()
    return [
        {
            "id": h.id,
            "asset_id": h.asset_id,
            "bulk_id": h.bulk_id,
            "user_id": h.user_id,
            "user_name": h.user.full_name if h.user else "System",
            "action": h.action,
            "previous_status": h.previous_status,
            "new_status": h.new_status,
            "quantity_changed": h.quantity_changed,
            "reason": h.reason,
            "timestamp": h.timestamp
        }
        for h in histories
    ]

# --- Delete / Remove Equipment ---
@router.delete("/assets/{asset_id}")
def remove_asset(
    asset_id: int,
    reason: Optional[str] = Query(None),
    permanent: bool = Query(False),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([UserRole.ADMIN, UserRole.LAB_INSTRUCTOR]))
):
    """
    Removes or decommissions equipment from active laboratory inventory.
    Instructors can remove equipment from their assigned labs. Admins can remove any asset.
    """
    asset = db.query(Asset).filter(Asset.id == asset_id).first()
    if not asset:
        raise HTTPException(status_code=404, detail="Asset not found")

    if current_user.role == UserRole.LAB_INSTRUCTOR:
        if not verify_lab_access(current_user, asset.lab_id, db):
            raise HTTPException(status_code=403, detail="Not authorized to remove equipment from this laboratory")

    removal_reason = (reason or "").strip() or "Equipment decommissioned and removed by faculty/administrator"
    prev_status = asset.status.value if asset.status else "WORKING"

    # Optional permanent deletion for Admin / Server if no linked records exist
    if permanent and current_user.role in [UserRole.ADMIN, UserRole.SERVER]:
        has_faults = db.query(FaultReport).filter(FaultReport.asset_id == asset.id).first()
        has_transfers = db.query(TransferRequest).filter(TransferRequest.asset_id == asset.id).first()
        if not has_faults and not has_transfers:
            db.query(InventoryHistory).filter(InventoryHistory.asset_id == asset.id).delete()
            asset_tag = asset.asset_id
            asset_name = asset.name
            db.delete(asset)
            db.commit()
            log_audit(db, "PURGE_ASSET", "Asset", str(asset_id), current_user, f"Permanently purged asset {asset_tag} ({asset_name})")
            return {
                "message": f"Asset {asset_tag} permanently deleted from database.",
                "asset_id": asset_id,
                "mode": "permanent"
            }

    # Standard safe removal (soft-archive & decommission, preserving audit compliance)
    asset.is_active = False
    asset.status = AssetStatus.RETIRED

    history = InventoryHistory(
        asset_id=asset.id,
        user_id=current_user.id,
        action="REMOVED / DECOMMISSIONED",
        previous_status=prev_status,
        new_status=AssetStatus.RETIRED.value,
        reason=removal_reason
    )
    db.add(history)
    db.commit()

    lab_name = asset.laboratory.name if asset.laboratory else f"Lab {asset.lab_id}"
    log_audit(
        db,
        "REMOVE_ASSET",
        "Asset",
        str(asset.id),
        current_user,
        f"Removed equipment {asset.asset_id} ({asset.name}) from {lab_name}: {removal_reason}"
    )

    return {
        "message": f"Equipment {asset.asset_id} successfully removed from active inventory.",
        "asset_id": asset.id,
        "status": AssetStatus.RETIRED.value,
        "mode": "archived"
    }

# --- Delete / Remove Bulk Inventory Category ---
@router.delete("/bulk/{bulk_id}")
def remove_bulk_item(
    bulk_id: int,
    reason: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([UserRole.ADMIN, UserRole.LAB_INSTRUCTOR]))
):
    """Removes a bulk inventory category from active laboratory stock."""
    bulk = db.query(BulkInventory).filter(BulkInventory.id == bulk_id).first()
    if not bulk:
        raise HTTPException(status_code=404, detail="Bulk item not found")

    if current_user.role == UserRole.LAB_INSTRUCTOR:
        if not verify_lab_access(current_user, bulk.lab_id, db):
            raise HTTPException(status_code=403, detail="Not authorized to remove bulk stock from this laboratory")

    removal_reason = (reason or "").strip() or "Removed by authorized faculty"
    name = bulk.name
    category = bulk.category

    db.delete(bulk)
    db.commit()

    log_audit(
        db,
        "REMOVE_BULK",
        "BulkInventory",
        str(bulk_id),
        current_user,
        f"Removed bulk stock category '{name}' ({category}): {removal_reason}"
    )

    return {
        "message": f"Bulk category '{name}' removed from inventory.",
        "bulk_id": bulk_id
    }

# --- CSV Export ---
@router.get("/export-csv")
def export_inventory_csv(
    lab_id: Optional[int] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    query = db.query(Asset)
    if lab_id:
        if not verify_lab_access(current_user, lab_id, db):
            raise HTTPException(status_code=403, detail="Not authorized")
        query = query.filter(Asset.lab_id == lab_id)
    elif current_user.role == UserRole.LAB_INSTRUCTOR:
        assigned_ids = [l.id for l in current_user.assigned_labs]
        query = query.filter(Asset.lab_id.in_(assigned_ids))

    assets = query.all()
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["Asset ID", "Name", "Category", "Lab", "Location", "Status", "Serial Number", "Manufacturer", "Model", "Purchase Cost (INR)", "Purchase Date"])

    for a in assets:
        writer.writerow([
            a.asset_id,
            a.name,
            a.category,
            a.laboratory.name if a.laboratory else f"Lab {a.lab_id}",
            a.location_in_lab or "",
            a.status.value,
            a.serial_number or "",
            a.manufacturer or "",
            a.model or "",
            f"{a.purchase_cost:.2f}" if a.purchase_cost is not None else "",
            a.purchase_date.strftime("%Y-%m-%d") if a.purchase_date else ""
        ])

    output.seek(0)
    filename = f"SMVITM_Inventory_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}.csv"
    return Response(
        content=output.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename={filename}"}
    )


# ==============================================================================
# FEATURE 1: INDIVIDUAL EQUIPMENT USAGE, ALLOCATION & REMAINING STOCK TRACKING
# ==============================================================================
@router.get("/allocations")
def list_equipment_allocations(
    bulk_id: Optional[int] = Query(None),
    asset_id: Optional[int] = Query(None),
    availability_status: Optional[str] = Query(None),
    search: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if current_user.role == UserRole.EXTERNAL_HOD:
        raise HTTPException(status_code=403, detail="External HOD access is restricted to External Lab Exchange")
    query = db.query(EquipmentAllocationRecord)
    if bulk_id:
        query = query.filter(EquipmentAllocationRecord.bulk_id == bulk_id)
    if asset_id:
        query = query.filter(EquipmentAllocationRecord.asset_id == asset_id)
    if availability_status:
        query = query.filter(EquipmentAllocationRecord.availability_status == availability_status)
    rows = query.order_by(desc(EquipmentAllocationRecord.allocated_date)).all()
    if search and search.strip():
        q = search.strip().lower()
        rows = [
            r for r in rows
            if q in (r.equipment_id_code or "").lower()
            or q in (r.equipment_name or "").lower()
            or q in (r.assigned_to_person or "").lower()
            or q in (r.assigned_location or "").lower()
            or q in (r.assigned_department or "").lower()
        ]
    return [_allocation_to_dict(r) for r in rows]


@router.get("/usage-summary")
def get_equipment_usage_summary(
    lab_id: Optional[int] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Returns pooled bulk usage breakdown (Total / Used / Remaining) + individual allocation records."""
    if current_user.role == UserRole.EXTERNAL_HOD:
        raise HTTPException(status_code=403, detail="External HOD access is restricted to External Lab Exchange")

    bulk_query = db.query(BulkInventory)
    if lab_id:
        if not verify_lab_access(current_user, lab_id, db):
            raise HTTPException(status_code=403, detail="Not authorized for this laboratory")
        bulk_query = bulk_query.filter(BulkInventory.lab_id == lab_id)
    elif current_user.role == UserRole.LAB_INSTRUCTOR:
        assigned_ids = [l.id for l in current_user.assigned_labs]
        bulk_query = bulk_query.filter(BulkInventory.lab_id.in_(assigned_ids))

    bulk_items = bulk_query.order_by(BulkInventory.id.asc()).all()
    pools = []
    for b in bulk_items:
        active_recs = db.query(EquipmentAllocationRecord).filter(
            EquipmentAllocationRecord.bulk_id == b.id,
            EquipmentAllocationRecord.availability_status == "In Use"
        ).order_by(EquipmentAllocationRecord.id.asc()).all()
        used_qty = len(active_recs)
        remaining_qty = max(0, (b.working_quantity or 0) - used_qty)
        pools.append({
            "bulk_id": b.id,
            "name": b.name,
            "category": b.category,
            "lab_id": b.lab_id,
            "lab_name": b.laboratory.name if b.laboratory else f"Lab {b.lab_id}",
            "total_quantity": b.total_quantity,
            "working_quantity": b.working_quantity,
            "used_quantity": used_qty,
            "remaining_available": remaining_qty,
            "damaged_quantity": b.damaged_quantity,
            "under_repair_quantity": b.under_repair_quantity,
            "active_allocations": [_allocation_to_dict(r) for r in active_recs],
        })

    all_allocs = db.query(EquipmentAllocationRecord).order_by(desc(EquipmentAllocationRecord.allocated_date)).limit(200).all()
    return {
        "pools": pools,
        "allocations": [_allocation_to_dict(a) for a in all_allocs],
        "active_in_use_total": sum(p["used_quantity"] for p in pools),
        "remaining_available_total": sum(p["remaining_available"] for p in pools),
    }


@router.post("/allocations")
def allocate_equipment_units(
    payload: EquipmentAllocationCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([UserRole.SERVER, UserRole.LAB_INSTRUCTOR, UserRole.ADMIN])),
):
    if not payload.bulk_id and not payload.asset_id:
        raise HTTPException(status_code=400, detail="Specify either bulk_id or asset_id to allocate.")

    created_records = []
    if payload.bulk_id:
        bulk = db.query(BulkInventory).filter(BulkInventory.id == payload.bulk_id).first()
        if not bulk:
            raise HTTPException(status_code=404, detail="Equipment pool item not found")
        if not verify_lab_access(current_user, bulk.lab_id, db):
            raise HTTPException(status_code=403, detail="Not authorized for this laboratory")

        active_used = db.query(EquipmentAllocationRecord).filter(
            EquipmentAllocationRecord.bulk_id == bulk.id,
            EquipmentAllocationRecord.availability_status == "In Use"
        ).count()
        remaining = max(0, (bulk.working_quantity or 0) - active_used)
        if payload.quantity > remaining:
            raise HTTPException(
                status_code=400,
                detail=f"Cannot allocate {payload.quantity} unit(s) of {bulk.name}. Only {remaining} available remaining (Total Working: {bulk.working_quantity}, Currently Used: {active_used})."
            )

        existing_total = db.query(EquipmentAllocationRecord).filter(EquipmentAllocationRecord.bulk_id == bulk.id).count()
        prefix = (payload.equipment_id_prefix or "".join(ch for ch in bulk.name.upper() if ch.isalnum())[:4] or "EQP")
        for idx in range(payload.quantity):
            seq = existing_total + idx + 1
            eq_code = f"{prefix}-L{bulk.lab_id}-{seq:03d}"
            rec = EquipmentAllocationRecord(
                allocation_code=f"ALLOC-{datetime.utcnow().strftime('%Y%m%d')}-{uuid.uuid4().hex[:5].upper()}",
                equipment_id_code=eq_code,
                equipment_name=bulk.name,
                bulk_id=bulk.id,
                lab_id=payload.lab_id or bulk.lab_id,
                assigned_to_person=payload.assigned_to_person.strip(),
                assigned_department=(payload.assigned_department or "AI & DS").strip(),
                assigned_location=payload.assigned_location.strip(),
                allocated_date=datetime.utcnow(),
                condition=payload.condition or "Working",
                availability_status="In Use",
                notes=payload.notes.strip() if payload.notes else None,
                allocated_by_id=current_user.id,
            )
            db.add(rec)
            db.flush()
            created_records.append(rec)

        db.add(InventoryHistory(
            bulk_id=bulk.id,
            user_id=current_user.id,
            action="Allocated",
            quantity_changed=payload.quantity,
            reason=f"Allocated {payload.quantity} unit(s) of {bulk.name} to {payload.assigned_to_person.strip()} ({payload.assigned_location.strip()})",
        ))
        db.commit()
        for r in created_records:
            db.refresh(r)
        log_audit(db, "ALLOCATE_EQUIPMENT", "BulkInventory", str(bulk.id), current_user, f"Allocated {payload.quantity}x {bulk.name} to {payload.assigned_to_person}")
        return {
            "allocated_count": len(created_records),
            "remaining_available": remaining - payload.quantity,
            "used_quantity": active_used + payload.quantity,
            "records": [_allocation_to_dict(r) for r in created_records],
        }

    # Serialized Asset allocation (check defect/E-Waste & active lock)
    asset = db.query(Asset).filter(Asset.id == payload.asset_id).first()
    if not asset:
        raise HTTPException(status_code=404, detail="Equipment asset not found")
    if not verify_lab_access(current_user, asset.lab_id, db):
        raise HTTPException(status_code=403, detail="Not authorized for this laboratory")

    is_ewaste = (
        asset.status == AssetStatus.RETIRED
        or not asset.is_active
        or (asset.condition or "").strip().lower() in ("e-waste", "condemned")
        or (asset.defect_count or 0) >= 3
        or db.query(EWasteItem).filter(EWasteItem.asset_id == asset.id, EWasteItem.status != "Rejected").first() is not None
    )
    if is_ewaste:
        raise HTTPException(
            status_code=400,
            detail=f"Allocation blocked: Equipment {asset.asset_id} is classified as E-Waste (Defects: {asset.defect_count or 0}) and cannot be allocated for normal use."
        )
    if asset.status in [AssetStatus.FAULT_REPORTED, AssetStatus.DAMAGED, AssetStatus.UNDER_REPAIR, AssetStatus.MISSING]:
        raise HTTPException(
            status_code=400,
            detail=f"Allocation blocked: Equipment {asset.asset_id} is currently in '{asset.status.value}' status."
        )
    already_in_use = db.query(EquipmentAllocationRecord).filter(
        EquipmentAllocationRecord.asset_id == asset.id,
        EquipmentAllocationRecord.availability_status == "In Use"
    ).first()
    if already_in_use:
        raise HTTPException(
            status_code=400,
            detail=f"Equipment {asset.asset_id} is already allocated to {already_in_use.assigned_to_person} ({already_in_use.assigned_location})."
        )

    rec = EquipmentAllocationRecord(
        allocation_code=f"ALLOC-{datetime.utcnow().strftime('%Y%m%d')}-{uuid.uuid4().hex[:5].upper()}",
        equipment_id_code=asset.asset_id,
        equipment_name=asset.name,
        asset_id=asset.id,
        lab_id=payload.lab_id or asset.lab_id,
        assigned_to_person=payload.assigned_to_person.strip(),
        assigned_department=(payload.assigned_department or "AI & DS").strip(),
        assigned_location=payload.assigned_location.strip(),
        allocated_date=datetime.utcnow(),
        condition=payload.condition or asset.condition or "Working",
        availability_status="In Use",
        notes=payload.notes.strip() if payload.notes else None,
        allocated_by_id=current_user.id,
    )
    db.add(rec)
    asset.location_status = "In Use"
    asset.current_custodian = payload.assigned_to_person.strip()
    asset.last_movement_at = datetime.utcnow()
    db.add(InventoryHistory(
        asset_id=asset.id,
        user_id=current_user.id,
        action="Allocated",
        previous_status=asset.location_status,
        new_status="In Use",
        reason=f"Allocated {asset.asset_id} to {payload.assigned_to_person.strip()} at {payload.assigned_location.strip()}",
    ))
    db.commit()
    db.refresh(rec)
    log_audit(db, "ALLOCATE_ASSET", "Asset", str(asset.id), current_user, f"Allocated {asset.asset_id} to {payload.assigned_to_person}")
    return {"allocated_count": 1, "records": [_allocation_to_dict(rec)]}


@router.post("/allocations/{allocation_id}/return")
def return_allocated_equipment(
    allocation_id: int,
    payload: EquipmentAllocationReturn,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([UserRole.SERVER, UserRole.LAB_INSTRUCTOR, UserRole.ADMIN])),
):
    rec = db.query(EquipmentAllocationRecord).filter(EquipmentAllocationRecord.id == allocation_id).first()
    if not rec:
        raise HTTPException(status_code=404, detail="Allocation record not found")
    if rec.availability_status != "In Use":
        raise HTTPException(status_code=400, detail=f"Equipment {rec.equipment_id_code} is already marked '{rec.availability_status}'")

    rec.availability_status = "Returned"
    rec.returned_date = datetime.utcnow()
    rec.condition = (payload.condition or "Working").strip()
    rec.returned_by_id = current_user.id
    if payload.notes:
        rec.notes = f"{rec.notes + ' | ' if rec.notes else ''}Return: {payload.notes.strip()}"

    if rec.asset_id and rec.asset:
        rec.asset.location_status = "Available in Store"
        rec.asset.current_custodian = "Central Store"
        rec.asset.condition = rec.condition
        rec.asset.last_movement_at = datetime.utcnow()
        db.add(InventoryHistory(
            asset_id=rec.asset.id,
            user_id=current_user.id,
            action="Returned",
            previous_status="In Use",
            new_status="Available in Store",
            reason=f"Returned {rec.equipment_id_code} ({rec.condition}) by {rec.assigned_to_person}",
        ))
    elif rec.bulk_id:
        db.add(InventoryHistory(
            bulk_id=rec.bulk_id,
            user_id=current_user.id,
            action="Returned",
            quantity_changed=1,
            reason=f"Returned unit {rec.equipment_id_code} ({rec.equipment_name}) from {rec.assigned_to_person}. Condition: {rec.condition}",
        ))

    db.commit()
    db.refresh(rec)

    remaining_after = None
    used_after = None
    if rec.bulk_id and rec.bulk_item:
        used_after = db.query(EquipmentAllocationRecord).filter(
            EquipmentAllocationRecord.bulk_id == rec.bulk_id,
            EquipmentAllocationRecord.availability_status == "In Use"
        ).count()
        remaining_after = max(0, (rec.bulk_item.working_quantity or 0) - used_after)

    log_audit(db, "RETURN_ALLOCATED_EQUIPMENT", "EquipmentAllocationRecord", str(rec.id), current_user, f"Returned {rec.equipment_id_code}")
    return {
        "message": f"Equipment {rec.equipment_id_code} returned cleanly.",
        "record": _allocation_to_dict(rec),
        "used_quantity": used_after,
        "remaining_available": remaining_after,
    }


@router.get("/computer-sets")
def list_computer_sets(
    lab_id: Optional[int] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Point 3: Returns Computer Sets (parent workstations) with their linked components and full replacement history."""
    if current_user.role == UserRole.EXTERNAL_HOD:
        raise HTTPException(status_code=403, detail="External HOD access is restricted to External Lab Exchange")
    q = db.query(Asset).filter(Asset.is_computer_set == True, Asset.is_active == True)
    if lab_id:
        if not verify_lab_access(current_user, lab_id, db):
            raise HTTPException(status_code=403, detail="Not authorized for this laboratory")
        q = q.filter(Asset.lab_id == lab_id)
    elif current_user.role == UserRole.LAB_INSTRUCTOR:
        assigned_ids = [l.id for l in current_user.assigned_labs]
        q = q.filter(Asset.lab_id.in_(assigned_ids))

    sets = q.order_by(Asset.computer_set_code.asc(), Asset.asset_id.asc()).all()
    set_ids = [s.id for s in sets]
    all_children = db.query(Asset).filter(Asset.parent_asset_id.in_(set_ids), Asset.is_active == True).all() if set_ids else []
    children_by_parent: dict = {}
    for ch in all_children:
        children_by_parent.setdefault(ch.parent_asset_id, []).append(_asset_to_response_dict(ch))

    # Also return unlinked or swappable spare components (Monitor/Keyboard/Mouse/PC/Power Cable)
    spare_q = db.query(Asset).filter(Asset.is_active == True, Asset.is_computer_set == False)
    if lab_id:
        spare_q = spare_q.filter(Asset.lab_id == lab_id)
    spare_components = [_asset_to_response_dict(a) for a in spare_q.limit(200).all()]

    rep_history = db.query(ComponentReplacementHistory).order_by(desc(ComponentReplacementHistory.replaced_at)).limit(50).all()

    return {
        "computer_sets": [
            {
                **_asset_to_response_dict(s),
                "components": children_by_parent.get(s.id, []),
            }
            for s in sets
        ],
        "spare_and_component_pool": spare_components,
        "replacement_history": [
            {
                "id": r.id,
                "computer_set_id": r.computer_set_id,
                "computer_set_code": r.computer_set_code,
                "component_role": r.component_role,
                "old_component_id": r.old_component_id,
                "old_component_code": r.old_component_code,
                "old_component_name": r.old_component_name,
                "old_component_new_condition": r.old_component_new_condition,
                "new_component_id": r.new_component_id,
                "new_component_code": r.new_component_code,
                "new_component_name": r.new_component_name,
                "source_set_code": r.source_set_code,
                "reason": r.reason,
                "replaced_by_name": r.replaced_by.full_name if r.replaced_by else "Staff",
                "replaced_at": r.replaced_at.isoformat() if r.replaced_at else None,
            }
            for r in rep_history
        ],
    }


@router.post("/computer-sets/create")
def create_computer_set_with_components(
    payload: ComputerSetCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([UserRole.LAB_INSTRUCTOR, UserRole.SERVER, UserRole.ADMIN]))
):
    """Point 3: Creates a parent Computer Set (e.g. PC-001) and auto-creates uniquely tagged component assets linked to it."""
    if not verify_lab_access(current_user, payload.lab_id, db):
        raise HTTPException(status_code=403, detail="Not authorized for this laboratory")

    code = payload.computer_set_code.strip().upper()
    lab = db.query(Laboratory).filter(Laboratory.id == payload.lab_id).first()
    lab_prefix = lab.code if lab else f"LAB{payload.lab_id}"
    parent_asset_id_str = f"SMVITM-{lab_prefix}-{code}"
    if db.query(Asset).filter(Asset.asset_id == parent_asset_id_str).first():
        raise HTTPException(status_code=400, detail=f"Computer Set '{parent_asset_id_str}' already exists")

    parent_asset = Asset(
        asset_id=parent_asset_id_str,
        name=(payload.set_name or f"Computer Set {code}").strip(),
        category="IT and Computing Assets",
        manufacturer=payload.manufacturer or "Dell / Institutional Build",
        department_id=payload.department_id,
        lab_id=payload.lab_id,
        location_in_lab=payload.location_in_lab or code,
        purchase_date=payload.purchase_date,
        purchase_cost=payload.purchase_cost,
        warranty_expiry=payload.warranty_expiry,
        status=AssetStatus.WORKING,
        condition="Working",
        location_status="Assigned to Laboratory",
        tracking_type="Individual Asset",
        expected_lifespan_years=payload.expected_lifespan_years or 5.0,
        is_computer_set=True,
        computer_set_code=code,
        component_role="Computer Set",
        qr_code=f"ASSET:{parent_asset_id_str}",
        is_active=True,
    )
    db.add(parent_asset)
    db.flush()

    created_components = []
    for role_label in (payload.component_roles or ["PC/CPU", "Monitor", "Keyboard", "Mouse", "Power Cable"]):
        clean_role = role_label.strip()
        short_tag = "".join(ch for ch in clean_role.upper() if ch.isalnum())[:4] or "COMP"
        comp_asset_id = f"{parent_asset_id_str}-{short_tag}"
        if db.query(Asset).filter(Asset.asset_id == comp_asset_id).first():
            comp_asset_id = f"{comp_asset_id}-{uuid.uuid4().hex[:3].upper()}"
        comp = Asset(
            asset_id=comp_asset_id,
            name=f"{code} {clean_role}",
            category="IT and Computing Assets",
            manufacturer=payload.manufacturer or "Dell",
            department_id=payload.department_id,
            lab_id=payload.lab_id,
            location_in_lab=f"{payload.location_in_lab or code} ({clean_role})",
            purchase_date=payload.purchase_date,
            warranty_expiry=payload.warranty_expiry,
            status=AssetStatus.WORKING,
            condition="Working",
            location_status="Assigned to Laboratory",
            tracking_type="Individual Asset",
            expected_lifespan_years=payload.expected_lifespan_years or 5.0,
            is_computer_set=False,
            parent_asset_id=parent_asset.id,
            computer_set_code=code,
            component_role=clean_role,
            qr_code=f"ASSET:{comp_asset_id}",
            is_active=True,
        )
        db.add(comp)
        db.flush()
        created_components.append(comp)

    db.add(InventoryHistory(
        asset_id=parent_asset.id,
        user_id=current_user.id,
        action="Computer Set Registered",
        new_status="Working",
        reason=f"Created Computer Set {code} with {len(created_components)} linked component(s)",
    ))
    db.commit()
    db.refresh(parent_asset)

    log_audit(
        db,
        "CREATE_COMPUTER_SET",
        "Asset",
        str(parent_asset.id),
        current_user,
        details=f"Registered Computer Set {code} ({parent_asset.asset_id}) with {len(created_components)} components",
        asset_code=parent_asset.asset_id,
        lab_name=lab.name if lab else f"Lab {payload.lab_id}",
    )

    return {
        "computer_set": _asset_to_response_dict(parent_asset),
        "components": [_asset_to_response_dict(c) for c in created_components],
    }


@router.post("/computer-sets/replace-component")
def replace_computer_set_component(
    payload: ComponentReplaceRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([UserRole.LAB_INSTRUCTOR, UserRole.TECHNICIAN, UserRole.SERVER, UserRole.ADMIN]))
):
    """
    Point 3: Replaces a damaged component on a Computer Set (e.g. PC-001 damaged mouse) with another working component
    from another set or spare pool while preserving full previous assignment & replacement history.
    """
    target_set = db.query(Asset).filter(Asset.id == payload.computer_set_id, Asset.is_computer_set == True).first()
    if not target_set:
        raise HTTPException(status_code=404, detail="Target Computer Set not found")

    old_comp = db.query(Asset).filter(Asset.id == payload.old_component_id).first()
    new_comp = db.query(Asset).filter(Asset.id == payload.new_component_id).first()
    if not old_comp or not new_comp:
        raise HTTPException(status_code=404, detail="Old or replacement component asset not found")
    if old_comp.id == new_comp.id:
        raise HTTPException(status_code=400, detail="Old and replacement component must be different assets")
    if (new_comp.condition or "").lower() in ("e-waste", "disposed", "damaged") or new_comp.status == AssetStatus.RETIRED:
        raise HTTPException(status_code=400, detail=f"Selected replacement component {new_comp.asset_id} is not usable ({new_comp.condition or new_comp.status.value})")

    set_code = target_set.computer_set_code or target_set.asset_id
    comp_role = old_comp.component_role or new_comp.component_role or "Peripheral Component"
    source_set_code = new_comp.computer_set_code or "Spare / Store"
    old_cond = (payload.old_component_condition or "Damaged").strip()

    # 1. Preserve old component's record cleanly: detach from active slot, mark Damaged/Under Repair, retain metadata
    old_comp.parent_asset_id = None
    old_comp.condition = old_cond
    old_comp.status = AssetStatus.UNDER_REPAIR if "repair" in old_cond.lower() else AssetStatus.DAMAGED
    old_comp.location_status = "Sent for Repair" if "repair" in old_cond.lower() else "Detached — Faulty Component"
    old_comp.previous_location = set_code

    # 2. Reassign replacement component cleanly to target computer set
    prev_new_loc = new_comp.computer_set_code or (new_comp.laboratory.name if new_comp.laboratory else f"Lab {new_comp.lab_id}")
    new_comp.parent_asset_id = target_set.id
    new_comp.computer_set_code = set_code
    new_comp.component_role = comp_role
    new_comp.lab_id = target_set.lab_id
    new_comp.previous_location = prev_new_loc
    new_comp.location_in_lab = f"{target_set.location_in_lab or set_code} ({comp_role})"
    new_comp.location_status = "Assigned to Laboratory"
    new_comp.last_movement_at = datetime.utcnow()

    # 3. Record immutable component replacement history
    rep_row = ComponentReplacementHistory(
        computer_set_id=target_set.id,
        computer_set_code=set_code,
        component_role=comp_role,
        old_component_id=old_comp.id,
        old_component_code=old_comp.asset_id,
        old_component_name=old_comp.name,
        old_component_new_condition=old_cond,
        new_component_id=new_comp.id,
        new_component_code=new_comp.asset_id,
        new_component_name=new_comp.name,
        source_set_code=source_set_code,
        reason=payload.reason.strip(),
        replaced_by_id=current_user.id,
        replaced_at=datetime.utcnow(),
    )
    db.add(rep_row)

    db.add(InventoryHistory(
        asset_id=old_comp.id,
        user_id=current_user.id,
        action="Component Detached & Replaced",
        previous_status="Working",
        new_status=old_comp.status.value,
        reason=f"Removed {old_comp.asset_id} from {set_code} (marked {old_cond}); replaced by {new_comp.asset_id}. {payload.reason.strip()}",
    ))
    db.add(InventoryHistory(
        asset_id=new_comp.id,
        user_id=current_user.id,
        action="Component Assigned to Computer Set",
        previous_status=prev_new_loc,
        new_status=set_code,
        reason=f"Transferred {new_comp.asset_id} from {source_set_code} to {set_code} as replacement for {old_comp.asset_id}. {payload.reason.strip()}",
    ))
    db.add(InventoryHistory(
        asset_id=target_set.id,
        user_id=current_user.id,
        action="Computer Set Component Swapped",
        reason=f"{comp_role} swapped: {old_comp.asset_id} ({old_cond}) -> {new_comp.asset_id} (from {source_set_code})",
    ))
    db.commit()
    db.refresh(rep_row)

    log_audit(
        db,
        "COMPUTER_SET_COMPONENT_REPLACEMENT",
        "Asset",
        str(target_set.id),
        current_user,
        details=f"Set {set_code} {comp_role}: replaced {old_comp.asset_id} ({old_cond}) with {new_comp.asset_id}",
        asset_code=target_set.asset_id,
        lab_name=target_set.laboratory.name if target_set.laboratory else f"Lab {target_set.lab_id}",
    )

    return {
        "message": f"Component {comp_role} on {set_code} replaced cleanly ({old_comp.asset_id} -> {new_comp.asset_id}).",
        "replacement": {
            "id": rep_row.id,
            "computer_set_code": rep_row.computer_set_code,
            "component_role": rep_row.component_role,
            "old_component_code": rep_row.old_component_code,
            "new_component_code": rep_row.new_component_code,
            "source_set_code": rep_row.source_set_code,
            "replaced_at": rep_row.replaced_at.isoformat(),
        },
    }
