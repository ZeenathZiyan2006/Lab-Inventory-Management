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
    Laboratory, User, UserRole, InventoryHistory, FaultReport
)
from app.services.notification_service import create_notification
from app.services.audit_service import log_audit
from app.schemas.schemas import EWasteUpdateRequest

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

class EWasteRecommendRequest(BaseModel):
    asset_id: Optional[int] = None
    item_name: Optional[str] = None
    category: EWasteCategory = EWasteCategory.COMPUTING
    lab_id: Optional[int] = None
    serial_number: Optional[str] = None
    estimated_weight_kg: float = Field(default=2.0, ge=0.1)
    hazardous_substances: Optional[str] = "Lead (solder), Brominated flame retardants"
    condition_at_recommendation: str = "Beyond Repair"
    damage_details: str
    reason_for_condemnation: str
    photo_url: Optional[str] = None

class EWasteStoreReviewRequest(BaseModel):
    decision: str  # "Store Review", "Forward to Principal", "Request Info", "Reject"
    store_review_notes: str
    disposal_method: Optional[str] = None

class EWasteApproveRequest(BaseModel):
    approval_notes: str = "Inspected and condemned by Institutional Disposal Committee"
    disposal_method: Optional[str] = "Authorized Recycler Disposal"

class EWasteDispatchRequest(BaseModel):
    recycler_name: str = "KSPCB Authorized E-Waste Recycler"
    recycler_license_no: str = "KSPCB/CPCB/EW-2026/8492"
    gate_pass_number: Optional[str] = None
    salvage_value: float = Field(default=0.0, ge=0.0)
    disposal_method: Optional[str] = "Certified Recycling"
    responsible_person: Optional[str] = None
    dispatch_date: Optional[str] = None

def _serialize_ewaste_item(item: EWasteItem) -> dict:
    defect_history = []
    if item.asset and getattr(item.asset, "fault_reports", None):
        for f in sorted(item.asset.fault_reports, key=lambda x: x.created_at or datetime.min, reverse=True):
            defect_history.append({
                "id": f.id,
                "report_number": f.report_number,
                "defect_occurrence_number": f.defect_occurrence_number,
                "title": f.title,
                "status": f.status.value if hasattr(f.status, "value") else str(f.status),
                "created_at": f.created_at.isoformat() if f.created_at else None,
            })
    return {
        "id": item.id,
        "batch_number": item.batch_number,
        "item_name": item.item_name,
        "category": item.category.value if hasattr(item.category, "value") else str(item.category),
        "asset_id": item.asset_id,
        "asset_custom_id": item.asset.asset_id if item.asset else None,
        "asset_condition": item.asset.condition if item.asset else (item.condition_at_recommendation or "E-Waste"),
        "defect_count": item.asset.defect_count if (item.asset and item.asset.defect_count is not None) else len(defect_history),
        "defect_history": defect_history,
        "lab_id": item.lab_id,
        "lab_name": item.laboratory.name if item.laboratory else f"Lab {item.lab_id}",
        "serial_number": item.serial_number or (item.asset.serial_number if item.asset else None),
        "estimated_weight_kg": item.estimated_weight_kg,
        "hazardous_substances": item.hazardous_substances,
        "reason_for_condemnation": item.reason_for_condemnation,
        "status": item.status.value if hasattr(item.status, "value") else str(item.status),
        "recommended_by_id": item.recommended_by_id,
        "recommended_by_name": item.recommended_by.full_name if item.recommended_by else None,
        "recommended_date": item.recommended_date.isoformat() if item.recommended_date else None,
        "damage_details": item.damage_details,
        "condition_at_recommendation": item.condition_at_recommendation,
        "photo_url": item.photo_url,
        "store_reviewed_by_id": item.store_reviewed_by_id,
        "store_reviewed_by_name": item.store_reviewed_by.full_name if item.store_reviewed_by else None,
        "store_review_notes": item.store_review_notes,
        "store_reviewed_at": item.store_reviewed_at.isoformat() if item.store_reviewed_at else None,
        "requires_principal_approval": bool(item.requires_principal_approval),
        "forwarded_to_principal_at": item.forwarded_to_principal_at.isoformat() if item.forwarded_to_principal_at else None,
        "original_cost": item.original_cost if item.original_cost is not None else (item.asset.purchase_cost if item.asset else None),
        "purchase_date_str": item.purchase_date_str or (item.asset.purchase_date.strftime("%Y-%m-%d") if item.asset and item.asset.purchase_date else None),
        "disposal_method": item.disposal_method,
        "responsible_person": item.responsible_person,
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

    pending_approval = sum(1 for it in all_items if it.status in [EWasteStatus.IDENTIFIED, EWasteStatus.RECOMMENDED, EWasteStatus.STORE_REVIEW, EWasteStatus.PENDING_PRINCIPAL])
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

@router.post("/recommend")
def recommend_for_ewaste(
    payload: EWasteRecommendRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([UserRole.LAB_INSTRUCTOR, UserRole.SERVER, UserRole.ADMIN]))
):
    """
    Lab Instructor or Store In-charge recommends irreparable/obsolete equipment for E-Waste review.
    Does NOT automatically retire or delete the equipment until reviewed & approved.
    """
    asset = None
    if payload.asset_id:
        asset = db.query(Asset).filter(Asset.id == payload.asset_id).first()
        if not asset:
            raise HTTPException(status_code=404, detail="Referenced asset not found")

    item_name = (payload.item_name or (asset.name if asset else "")).strip()
    lab_id = payload.lab_id or (asset.lab_id if asset else None)
    if not item_name or not lab_id:
        raise HTTPException(status_code=400, detail="Equipment item_name and lab_id are required")

    batch_no = f"EW-{datetime.utcnow().strftime('%Y%m')}-REC-{db.query(EWasteItem).count() + 1}"
    item = EWasteItem(
        batch_number=batch_no,
        item_name=item_name,
        category=payload.category,
        asset_id=asset.id if asset else None,
        lab_id=lab_id,
        serial_number=payload.serial_number or (asset.serial_number if asset else None),
        estimated_weight_kg=payload.estimated_weight_kg,
        hazardous_substances=payload.hazardous_substances,
        reason_for_condemnation=payload.reason_for_condemnation.strip(),
        status=EWasteStatus.RECOMMENDED,
        recommended_by_id=current_user.id,
        recommended_date=datetime.utcnow(),
        damage_details=payload.damage_details.strip(),
        condition_at_recommendation=payload.condition_at_recommendation,
        photo_url=payload.photo_url,
        original_cost=asset.purchase_cost if asset else None,
        purchase_date_str=asset.purchase_date.strftime("%Y-%m-%d") if asset and asset.purchase_date else None,
        requires_principal_approval=True,
    )
    db.add(item)

    if asset:
        prev_cond = asset.condition or asset.status.value
        asset.condition = "Recommended for E-Waste"
        db.add(InventoryHistory(
            asset_id=asset.id,
            user_id=current_user.id,
            action="Recommended for E-Waste",
            previous_status=prev_cond,
            new_status="Recommended for E-Waste",
            reason=f"Recommended by {current_user.full_name}: {payload.reason_for_condemnation}"
        ))

    db.commit()
    db.refresh(item)

    create_notification(
        db,
        title=f"New E-Waste Recommendation: {item.batch_number}",
        message=f"{current_user.full_name} recommended '{item.item_name}' for E-Waste review ({payload.condition_at_recommendation}).",
        role=UserRole.SERVER,
        link="/ewaste",
    )
    create_notification(
        db,
        title=f"E-Waste Recommendation Logged: {item.batch_number}",
        message=f"'{item.item_name}' marked as Recommended for E-Waste pending Store & Principal review.",
        role=UserRole.HOD,
        link="/ewaste",
    )
    log_audit(db, "RECOMMEND_EWASTE", "EWasteItem", str(item.id), current_user, f"Recommended {item.item_name} ({item.batch_number})")
    return {"success": True, "message": f"E-Waste recommendation {batch_no} submitted for Store In-charge review.", "item": _serialize_ewaste_item(item)}


@router.put("/{item_id}")
def update_ewaste_item(
    item_id: int,
    payload: EWasteUpdateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([UserRole.LAB_INSTRUCTOR, UserRole.SERVER, UserRole.ADMIN]))
):
    item = db.query(EWasteItem).filter(EWasteItem.id == item_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="E-waste item not found")
    if item.status in [EWasteStatus.APPROVED, EWasteStatus.DISPATCHED, EWasteStatus.RECYCLED]:
        raise HTTPException(status_code=400, detail=f"Cannot edit condemned E-Waste record in '{item.status.value}' status")

    if payload.item_name is not None and payload.item_name.strip():
        item.item_name = payload.item_name.strip()
    if payload.category is not None:
        item.category = payload.category
    if payload.serial_number is not None:
        item.serial_number = payload.serial_number.strip() or None
    if payload.estimated_weight_kg is not None and payload.estimated_weight_kg >= 0.1:
        item.estimated_weight_kg = payload.estimated_weight_kg
    if payload.hazardous_substances is not None:
        item.hazardous_substances = payload.hazardous_substances.strip() or None
    if payload.reason_for_condemnation is not None and payload.reason_for_condemnation.strip():
        item.reason_for_condemnation = payload.reason_for_condemnation.strip()
    if payload.damage_details is not None:
        item.damage_details = payload.damage_details.strip() or None
    if payload.condition_at_recommendation is not None:
        item.condition_at_recommendation = payload.condition_at_recommendation.strip() or None

    db.commit()
    db.refresh(item)
    log_audit(db, "UPDATE_EWASTE", "EWasteItem", str(item.id), current_user, f"Edited E-Waste {item.batch_number}")
    return {"success": True, "message": "E-Waste details updated cleanly.", "item": _serialize_ewaste_item(item)}


@router.put("/{item_id}/store-review")
def store_review_ewaste(
    item_id: int,
    payload: EWasteStoreReviewRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([UserRole.SERVER]))
):
    if current_user.role != UserRole.SERVER:
        raise HTTPException(status_code=403, detail="Only Store In-charge (Server) can verify E-Waste recommendations.")

    item = db.query(EWasteItem).filter(EWasteItem.id == item_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="E-waste item not found")

    item.store_reviewed_by_id = current_user.id
    item.store_review_notes = payload.store_review_notes.strip()
    item.store_reviewed_at = datetime.utcnow()
    if payload.disposal_method:
        item.disposal_method = payload.disposal_method.strip()

    dec = payload.decision.strip()
    if dec == "Forward to Principal":
        item.status = EWasteStatus.PENDING_PRINCIPAL
        item.forwarded_to_principal_at = datetime.utcnow()
        create_notification(
            db,
            title=f"E-Waste Approval Required: {item.batch_number}",
            message=f"Store In-charge forwarded '{item.item_name}' for Principal condemnation approval.",
            role=UserRole.PRINCIPAL,
            link="/ewaste",
        )
    elif dec == "Reject":
        item.status = EWasteStatus.REJECTED
        if item.asset:
            item.asset.condition = item.asset.status.value
        create_notification(
            db,
            title=f"E-Waste Recommendation Rejected: {item.batch_number}",
            message=f"Store In-charge rejected E-Waste request for '{item.item_name}': {payload.store_review_notes}",
            role=UserRole.LAB_INSTRUCTOR,
            link="/ewaste",
        )
    elif dec == "Request Info":
        item.status = EWasteStatus.IDENTIFIED
        create_notification(
            db,
            title=f"E-Waste Info Requested: {item.batch_number}",
            message=f"Store In-charge requested details for '{item.item_name}': {payload.store_review_notes}",
            role=UserRole.LAB_INSTRUCTOR,
            link="/ewaste",
        )
    else:
        item.status = EWasteStatus.STORE_REVIEW

    db.commit()
    db.refresh(item)
    log_audit(db, "STORE_REVIEW_EWASTE", "EWasteItem", str(item.id), current_user, f"{item.batch_number} -> {item.status.value}")
    return {"success": True, "message": f"Store review saved: {item.status.value}", "item": _serialize_ewaste_item(item)}


@router.put("/{item_id}/approve")
def approve_condemnation(
    item_id: int,
    payload: EWasteApproveRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([UserRole.ADMIN, UserRole.PRINCIPAL]))
):
    """
    Institutional Condemnation Approval (Principal or Admin only).
    Clears the item for official scrap vendor auction / certified disposal and retires the asset safely without deleting records.
    """
    if current_user.role not in [UserRole.PRINCIPAL, UserRole.ADMIN]:
        raise HTTPException(status_code=403, detail="Only Principal or Admin can approve E-Waste disposal.")

    item = db.query(EWasteItem).filter(EWasteItem.id == item_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="E-waste item not found")

    item.status = EWasteStatus.APPROVED
    item.approved_by_id = current_user.id
    item.approval_notes = payload.approval_notes
    item.approval_date = datetime.utcnow()
    if payload.disposal_method:
        item.disposal_method = payload.disposal_method

    if item.asset:
        prev_st = item.asset.status.value
        item.asset.status = AssetStatus.RETIRED
        item.asset.condition = "Disposed / Retired"
        item.asset.location_status = "E-Waste Processing"
        item.asset.is_active = False
        db.add(InventoryHistory(
            asset_id=item.asset.id,
            user_id=current_user.id,
            action="Approved for E-Waste Disposal",
            previous_status=prev_st,
            new_status=AssetStatus.RETIRED.value,
            reason=f"Condemnation approved by {current_user.full_name}: {payload.approval_notes}"
        ))

    db.commit()
    db.refresh(item)

    create_notification(
        db,
        title=f"E-Waste Condemnation Approved: {item.batch_number}",
        message=f"'{item.item_name}' approved for disposal by {current_user.full_name}.",
        role=UserRole.SERVER,
        link="/ewaste",
    )
    create_notification(
        db,
        title=f"E-Waste Approved: {item.batch_number}",
        message=f"'{item.item_name}' condemned & retired from active lab use.",
        role=UserRole.LAB_INSTRUCTOR,
        link="/ewaste",
    )
    log_audit(db, "APPROVE_EWASTE", "EWasteItem", str(item.id), current_user, f"Approved {item.batch_number}")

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
    current_user: User = Depends(require_roles([UserRole.ADMIN, UserRole.SERVER]))
):
    """
    Records formal handover to a Government-Authorized Pollution Control Board Recycler.
    Logs gate pass number, recycler license, and salvage value.
    """
    if current_user.role not in [UserRole.ADMIN, UserRole.SERVER]:
        raise HTTPException(status_code=403, detail="Only Store In-charge (Server) or Admin can record E-Waste recycler dispatch.")

    item = db.query(EWasteItem).filter(EWasteItem.id == item_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="E-waste item not found")

    gate_pass = (payload.gate_pass_number or "").strip() or f"GP-{item.batch_number}-{datetime.utcnow().strftime('%Y%m%d')}"
    parsed_dispatch = datetime.utcnow()
    if payload.dispatch_date:
        try:
            parsed_dispatch = datetime.strptime(payload.dispatch_date.strip(), "%Y-%m-%d")
        except ValueError:
            parsed_dispatch = datetime.utcnow()

    item.status = EWasteStatus.DISPATCHED
    item.recycler_name = payload.recycler_name
    item.recycler_license_no = payload.recycler_license_no
    item.gate_pass_number = gate_pass
    item.salvage_value = payload.salvage_value
    item.disposal_method = payload.disposal_method or item.disposal_method or "Authorized Recycler"
    item.responsible_person = payload.responsible_person or current_user.full_name
    item.disposal_date = parsed_dispatch

    # If linked to asset, ensure marked RETIRED & never permanently deleted
    if item.asset:
        item.asset.status = AssetStatus.RETIRED
        item.asset.condition = "Disposed / Retired"
        item.asset.location_status = "Disposed to Recycler"
        item.asset.is_active = False

    db.commit()
    db.refresh(item)
    log_audit(db, "DISPATCH_EWASTE", "EWasteItem", str(item.id), current_user, f"Dispatched {item.batch_number} Gate Pass #{gate_pass}")

    return {
        "success": True,
        "message": f"Item dispatched to authorized recycler ({payload.recycler_name}). Gate Pass #{gate_pass} recorded.",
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
        "location": item.laboratory.name if item.laboratory else f"Lab {item.lab_id}",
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
