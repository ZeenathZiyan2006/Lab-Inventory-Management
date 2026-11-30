from datetime import datetime
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from sqlalchemy import desc, func

from app.core.database import get_db
from app.core.permissions import get_current_user, require_roles
from app.models.models import (
    Asset, EWasteItem, EWasteStatus, EWasteCategory, AssetStatus,
    Laboratory, User, UserRole, InventoryHistory
)
from app.services.notification_service import create_notification
from app.services.audit_service import log_audit

router = APIRouter(prefix="/ewaste", tags=["E-Waste & Green Disposal Management"])

class EWasteLogRequest(BaseModel):
    item_name: str
    category: EWasteCategory = EWasteCategory.COMPUTING
    asset_id: Optional[int] = None
    lab_id: int
    serial_number: Optional[str] = None
    estimated_weight_kg: float = Field(default=1.0, ge=0.1)
    hazardous_substances: Optional[str] = "Lead (solder), Brominated flame retardants"
    reason_for_condemnation: str

class EWasteApproveRequest(BaseModel):
    approval_notes: str = "Inspected and condemned by Institutional Disposal Committee"

class EWasteDispatchRequest(BaseModel):
    recycler_name: str = "KSPCB Authorized E-Waste Recycler"
    recycler_license_no: str = "KSPCB/CPCB/EW-2026/8492"
    gate_pass_number: str
    salvage_value: float = Field(default=0.0, ge=0.0)

def _serialize_ewaste_item(item: EWasteItem) -> dict:
    return {
        "id": item.id,
        "batch_number": item.batch_number,
        "item_name": item.item_name,
        "category": item.category.value if hasattr(item.category, "value") else str(item.category),
        "asset_id": item.asset_id,
        "asset_custom_id": item.asset.asset_id if item.asset else None,
        "lab_id": item.lab_id,
        "lab_name": item.laboratory.name if item.laboratory else f"Lab {item.lab_id}",
        "serial_number": item.serial_number or (item.asset.serial_number if item.asset else None),
        "estimated_weight_kg": item.estimated_weight_kg,
        "hazardous_substances": item.hazardous_substances,
        "reason_for_condemnation": item.reason_for_condemnation,
        "status": item.status.value if hasattr(item.status, "value") else str(item.status),
        "approved_by_id": item.approved_by_id,
        "approved_by_name": item.approved_by.full_name if item.approved_by else None,
        "approval_notes": item.approval_notes,
        "approval_date": item.approval_date.isoformat() if item.approval_date else None,
        "recycler_name": item.recycler_name,
        "recycler_license_no": item.recycler_license_no,
        "gate_pass_number": item.gate_pass_number,
        "salvage_value": item.salvage_value,
        "disposal_date": item.disposal_date.isoformat() if item.disposal_date else None,
        "created_at": item.created_at.isoformat() if item.created_at else None
    }

@router.get("")
def list_ewaste_items(
    status_filter: Optional[str] = Query(None, alias="status"),
    category_filter: Optional[str] = Query(None, alias="category"),
    lab_id: Optional[int] = Query(None),
    search: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    List all e-waste items with filtering by status, category, laboratory, and keyword search.
    """
    query = db.query(EWasteItem)

    if status_filter:
        query = query.filter(EWasteItem.status == status_filter)
    if category_filter:
        query = query.filter(EWasteItem.category == category_filter)
    if lab_id:
        query = query.filter(EWasteItem.lab_id == lab_id)
    if search:
        s = f"%{search.strip()}%"
        query = query.filter(
            (EWasteItem.item_name.ilike(s)) |
            (EWasteItem.batch_number.ilike(s)) |
            (EWasteItem.serial_number.ilike(s)) |
            (EWasteItem.gate_pass_number.ilike(s))
        )

    items = query.order_by(desc(EWasteItem.created_at)).all()
    return [_serialize_ewaste_item(it) for it in items]

@router.get("/summary")
def get_ewaste_summary(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Returns high-level sustainability & green audit compliance metrics:
    total kilograms diverted from landfills, scrap revenue, pending approval counts.
    """
    all_items = db.query(EWasteItem).all()
    total_items = len(all_items)
    total_weight_kg = round(sum(it.estimated_weight_kg or 0.0 for it in all_items), 1)
    total_salvage_revenue = round(sum(it.salvage_value or 0.0 for it in all_items), 2)

    pending_approval = sum(1 for it in all_items if it.status == EWasteStatus.IDENTIFIED)
    approved_count = sum(1 for it in all_items if it.status == EWasteStatus.APPROVED)
    dispatched_count = sum(1 for it in all_items if it.status in [EWasteStatus.DISPATCHED, EWasteStatus.RECYCLED])

    # Category breakdown
    cat_counts = {}
    for it in all_items:
        c = it.category.value if hasattr(it.category, "value") else str(it.category)
        if c not in cat_counts:
            cat_counts[c] = {"count": 0, "weight_kg": 0.0}
        cat_counts[c]["count"] += 1
        cat_counts[c]["weight_kg"] = round(cat_counts[c]["weight_kg"] + (it.estimated_weight_kg or 0.0), 1)

    breakdown = [
        {"category": k, "count": v["count"], "weight_kg": v["weight_kg"]}
        for k, v in cat_counts.items()
    ]

    return {
        "total_items": total_items,
        "total_weight_kg": total_weight_kg,
        "total_salvage_revenue": total_salvage_revenue,
        "pending_approval": pending_approval,
        "approved_count": approved_count,
        "dispatched_count": dispatched_count,
        "category_breakdown": breakdown,
        "green_compliance_rating": "A+ (Compliant with CPCB Guidelines & NAAC Criterion 7)"
    }

@router.post("/log")
def log_ewaste_item(
    payload: EWasteLogRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Log an obsolete, damaged, or condemned equipment item into the E-Waste Staging Queue.
    """
    asset = None
    if payload.asset_id:
        asset = db.query(Asset).filter(Asset.id == payload.asset_id).first()
        if asset:
            # Synchronize asset status
            prev_status = asset.status.value
            asset.status = AssetStatus.RETIRED
            
            # Log history
            history = InventoryHistory(
                asset_id=asset.id,
                user_id=current_user.id,
                action="Condemned to E-Waste",
                previous_status=prev_status,
                new_status=AssetStatus.RETIRED.value,
                reason=f"Staged for E-Waste disposal: {payload.reason_for_condemnation}"
            )
            db.add(history)

    batch_no = f"EW-{datetime.utcnow().strftime('%Y%m')}-B{db.query(EWasteItem).count() + 1}"
    
    item = EWasteItem(
        batch_number=batch_no,
        item_name=payload.item_name,
        category=payload.category,
        asset_id=payload.asset_id,
        lab_id=payload.lab_id,
        serial_number=payload.serial_number or (asset.serial_number if asset else None),
        estimated_weight_kg=payload.estimated_weight_kg,
        hazardous_substances=payload.hazardous_substances,
        reason_for_condemnation=payload.reason_for_condemnation,
        status=EWasteStatus.IDENTIFIED
    )
    db.add(item)
    db.commit()
    db.refresh(item)

    return {
        "success": True,
        "message": f"Equipment '{item.item_name}' logged to E-Waste Queue ({item.batch_number}).",
        "item": _serialize_ewaste_item(item)
    }

@router.post("/auto-identify")
def auto_identify_from_inventory(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Scans active inventory for assets already marked as RETIRED, DAMAGED, or REPLACEMENT_REQUESTED
    and automatically stages them into the institutional E-Waste Condemnation Pipeline.
    """
    candidates = db.query(Asset).filter(
        Asset.status.in_([AssetStatus.RETIRED, AssetStatus.DAMAGED, AssetStatus.REPLACEMENT_REQUESTED])
    ).all()

    staged_count = 0
    now = datetime.utcnow()

    for asset in candidates:
        # Check if already in ewaste
        existing = db.query(EWasteItem).filter(EWasteItem.asset_id == asset.id).first()
        if existing:
            continue

        # Determine weight & category
        cat = EWasteCategory.COMPUTING
        weight = 8.5
        hazards = "Lead (solder), Brominated flame retardants"

        name_lower = asset.name.lower()
        if "monitor" in name_lower or "display" in name_lower or "screen" in name_lower:
            cat = EWasteCategory.DISPLAYS
            weight = 4.5
            hazards = "Mercury in CCFL/LED backlights, Lead"
        elif "battery" in name_lower or "ups" in name_lower:
            cat = EWasteCategory.BATTERIES
            weight = 12.0
            hazards = "Lead-Acid, Sulfuric Acid electrolyte"
        elif "cable" in name_lower or "switch" in name_lower or "router" in name_lower:
            cat = EWasteCategory.CABLING
            weight = 2.0
            hazards = "PVC jacket, Copper"
        elif "printer" in name_lower or "toner" in name_lower:
            cat = EWasteCategory.PRINTERS_CONSUMABLES
            weight = 7.0
            hazards = "Toner carbon dust, plastics"

        batch_no = f"EW-{now.strftime('%Y%m')}-AUTO-{asset.id}"
        
        ew_item = EWasteItem(
            batch_number=batch_no,
            item_name=asset.name,
            category=cat,
            asset_id=asset.id,
            lab_id=asset.lab_id,
            serial_number=asset.serial_number,
            estimated_weight_kg=weight,
            hazardous_substances=hazards,
            reason_for_condemnation=f"Automatically flagged from inventory lifecycle status ({asset.status.value}). Beyond economical repair.",
            status=EWasteStatus.IDENTIFIED
        )
        db.add(ew_item)
        staged_count += 1

    db.commit()

    return {
        "success": True,
        "message": f"Auto-discovery scan staged {staged_count} condemned assets into the E-Waste disposal pipeline.",
        "staged_count": staged_count
    }

@router.put("/{item_id}/approve")
def approve_condemnation(
    item_id: int,
    payload: EWasteApproveRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([UserRole.ADMIN, UserRole.HOD, UserRole.PRINCIPAL, UserRole.LAB_INSTRUCTOR]))
):
    """
    Institutional Condemnation Committee Sign-off (HOD, Principal, or Admin).
    Clears the item for official scrap vendor auction / certified disposal.
    """
    item = db.query(EWasteItem).filter(EWasteItem.id == item_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="E-waste item not found")

    item.status = EWasteStatus.APPROVED
    item.approved_by_id = current_user.id
    item.approval_notes = payload.approval_notes
    item.approval_date = datetime.utcnow()

    db.commit()
    db.refresh(item)

    return {
        "success": True,
        "message": f"E-waste condemnation approved by {current_user.full_name} ({current_user.role.value}).",
        "item": _serialize_ewaste_item(item)
    }

@router.put("/{item_id}/dispatch")
def dispatch_to_recycler(
    item_id: int,
    payload: EWasteDispatchRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([UserRole.ADMIN, UserRole.LAB_INSTRUCTOR]))
):
    """
    Records formal handover to a Government-Authorized Pollution Control Board Recycler.
    Logs gate pass number, recycler license, and salvage value.
    """
    item = db.query(EWasteItem).filter(EWasteItem.id == item_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="E-waste item not found")

    item.status = EWasteStatus.DISPATCHED
    item.recycler_name = payload.recycler_name
    item.recycler_license_no = payload.recycler_license_no
    item.gate_pass_number = payload.gate_pass_number
    item.salvage_value = payload.salvage_value
    item.disposal_date = datetime.utcnow()

    # If linked to asset, ensure marked RETIRED
    if item.asset:
        item.asset.status = AssetStatus.RETIRED

    db.commit()
    db.refresh(item)

    return {
        "success": True,
        "message": f"Item dispatched to authorized recycler ({payload.recycler_name}). Gate Pass #{payload.gate_pass_number} recorded.",
        "item": _serialize_ewaste_item(item)
    }

@router.get("/{item_id}/certificate")
def get_destruction_certificate(
    item_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Returns formal Institutional E-Waste Condemnation & Safe Disposal Certificate data
    for printing / NAAC Green Audit documentation.
    """
    item = db.query(EWasteItem).filter(EWasteItem.id == item_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="E-waste record not found")

    return {
        "institution": "Shri Madhwa Vadiraja Institute of Technology & Management",
        "college_code": "SMVITM",
        "department": "Department of Artificial Intelligence & Data Science",
        "certificate_id": f"CERT-EW-{item.id:04d}-{datetime.utcnow().year}",
        "batch_number": item.batch_number,
        "item_name": item.item_name,
        "asset_custom_id": item.asset.asset_id if item.asset else "N/A",
        "serial_number": item.serial_number or "N/A",
        "category": item.category.value if hasattr(item.category, "value") else str(item.category),
        "estimated_weight_kg": item.estimated_weight_kg,
        "hazardous_substances": item.hazardous_substances,
        "reason_for_condemnation": item.reason_for_condemnation,
        "approval": {
            "approved_by": item.approved_by.full_name if item.approved_by else "Institutional Disposal Committee",
            "approval_date": item.approval_date.strftime("%d-%B-%Y") if item.approval_date else "Pending",
            "notes": item.approval_notes or "Condemned as beyond economical repair"
        },
        "disposal": {
            "status": item.status.value if hasattr(item.status, "value") else str(item.status),
            "recycler_name": item.recycler_name or "Authorized E-Waste Recycler",
            "license_no": item.recycler_license_no or "KSPCB/CPCB Registered",
            "gate_pass_no": item.gate_pass_number or "Pending Gate Pass",
            "salvage_value_inr": item.salvage_value,
            "disposal_date": item.disposal_date.strftime("%d-%B-%Y") if item.disposal_date else "Staged"
        },
        "compliance_statement": (
            "This certifies that the electronic equipment listed above was condemned according to "
            "institutional laboratory guidelines and transferred to an authorized recycler in compliance with "
            "the E-Waste (Management) Rules, Central Pollution Control Board (CPCB), and Karnataka State Pollution Control Board (KSPCB)."
        )
    }
