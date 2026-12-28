"""
Module 1: Computer Set & Component-Level Management API.

Reuses existing Asset table (is_computer_set, parent_asset_id, computer_set_code, component_role, acquisition_source)
and ComponentReplacementHistory, adding immutable ComponentEventLog tracking:
- Create Computer Set under 'IT and Computing Assets' -> 'Computer Sets'
- Unique Set ID (e.g., CS-001) & unique QR code (e.g., QR-CS-001)
- Add, assign, remove, transfer components (enforces: NEVER assigned to two active sets simultaneously)
- Damage reporting & replacement workflow preserving full history on both sets
- Repair recording & component lifecycle analytics
"""
import uuid
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy import desc
from sqlalchemy.orm import Session

from app.api.qr import get_frontend_base_url
from app.core.database import get_db
from app.core.permissions import get_current_user, require_roles, verify_lab_access
from app.models.models import (
    Asset,
    AssetStatus,
    ComponentEventLog,
    ComponentReplacementHistory,
    Laboratory,
    User,
    UserRole,
)
from app.schemas.schemas import (
    ComponentAddToSetRequest,
    ComponentAssignOrTransferRequest,
    ComponentDamageAndReplaceRequest,
    ComponentRepairRecordRequest,
    ComputerSetCreateRequest,
    ComputerSetUpdateRequest,
    ComponentUpdateRequest,
)
from app.services.audit_service import log_audit
from app.services.qr_service import generate_qr_base64

router = APIRouter(prefix="/computer-sets", tags=["Computer Sets & Component Management"])

MANAGE_ROLES = [UserRole.ADMIN, UserRole.SERVER, UserRole.LAB_INSTRUCTOR]
VIEW_ROLES = [UserRole.ADMIN, UserRole.SERVER, UserRole.LAB_INSTRUCTOR, UserRole.HOD, UserRole.PRINCIPAL]


def _next_set_code(db: Session) -> str:
    existing = db.query(Asset).filter(Asset.is_computer_set == True).count()
    n = existing + 1
    while db.query(Asset).filter(Asset.asset_id == f"CS-{n:03d}").first():
        n += 1
    return f"CS-{n:03d}"


def _role_prefix(role: str) -> str:
    r = (role or "CMP").upper()
    if "CPU" in r or "PC" in r:
        return "CPU"
    if "MON" in r:
        return "MON"
    if "KEY" in r:
        return "KEY"
    if "MOU" in r:
        return "MOU"
    if "NET" in r or "ETH" in r:
        return "NET"
    if "CAB" in r or "POW" in r:
        return "CAB"
    return "ACC"


def _next_component_code(db: Session, role: str) -> str:
    prefix = _role_prefix(role)
    count = db.query(Asset).filter(Asset.asset_id.like(f"{prefix}-%")).count()
    n = count + 1
    while db.query(Asset).filter(Asset.asset_id == f"{prefix}-{n:03d}").first():
        n += 1
    return f"{prefix}-{n:03d}"


def _log_component_event(
    db: Session,
    component: Asset,
    event_type: str,
    user: User,
    from_set_code: Optional[str] = None,
    to_set_code: Optional[str] = None,
    condition_before: Optional[str] = None,
    condition_after: Optional[str] = None,
    acquisition_source: Optional[str] = None,
    reason: Optional[str] = None,
    repair_cost: Optional[float] = None,
    photo_url: Optional[str] = None,
):
    db.add(ComponentEventLog(
        component_id=component.id,
        component_code=component.asset_id,
        event_type=event_type,
        from_set_code=from_set_code,
        to_set_code=to_set_code,
        condition_before=condition_before,
        condition_after=condition_after,
        acquisition_source=acquisition_source or component.acquisition_source,
        reason=reason,
        repair_cost=repair_cost,
        photo_url=photo_url,
        performed_by_id=user.id,
        created_at=datetime.utcnow(),
    ))


def _condition_to_status(condition: str) -> AssetStatus:
    c = (condition or "Working").strip().lower()
    if c == "working":
        return AssetStatus.WORKING
    if c == "damaged":
        return AssetStatus.DAMAGED
    if c == "under repair":
        return AssetStatus.UNDER_REPAIR
    if c == "needs maintenance":
        return AssetStatus.FAULT_REPORTED
    if c == "disposed":
        return AssetStatus.RETIRED
    return AssetStatus.WORKING


@router.get("")
def list_computer_sets(
    lab_id: Optional[int] = Query(None),
    search: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(VIEW_ROLES)),
):
    q = db.query(Asset).filter(Asset.is_computer_set == True, Asset.is_active == True)
    if current_user.role == UserRole.LAB_INSTRUCTOR:
        assigned = [l.id for l in current_user.assigned_labs]
        q = q.filter(Asset.lab_id.in_(assigned) if assigned else False)
    elif lab_id:
        q = q.filter(Asset.lab_id == lab_id)
    if search:
        term = f"%{search.strip()}%"
        q = q.filter((Asset.asset_id.ilike(term)) | (Asset.name.ilike(term)) | (Asset.location_in_lab.ilike(term)))

    sets = q.order_by(Asset.asset_id).all()
    results = []
    for cs in sets:
        comps = db.query(Asset).filter(Asset.parent_asset_id == cs.id, Asset.is_active == True).order_by(Asset.component_role, Asset.asset_id).all()
        results.append({
            "id": cs.id,
            "set_code": cs.asset_id,
            "set_name": cs.name,
            "qr_code": cs.qr_code,
            "category": cs.category,
            "subcategory": "Computer Sets",
            "department_id": cs.department_id,
            "department_name": cs.department.name if cs.department else None,
            "lab_id": cs.lab_id,
            "lab_name": cs.laboratory.name if cs.laboratory else None,
            "location_in_lab": cs.location_in_lab,
            "status": cs.status.value,
            "condition": cs.condition or cs.status.value,
            "component_count": len(comps),
            "damaged_component_count": sum(1 for c in comps if (c.condition or "").lower() in ("damaged", "under repair", "needs maintenance")),
            "components": [
                {
                    "id": c.id,
                    "component_code": c.asset_id,
                    "name": c.name,
                    "component_role": c.component_role or "Accessory",
                    "brand": c.brand or c.manufacturer,
                    "model": c.model,
                    "serial_number": c.serial_number,
                    "condition": c.condition or c.status.value,
                    "status": c.status.value,
                    "acquisition_source": getattr(c, "acquisition_source", None) or "Existing College Inventory",
                    "purchase_cost": c.purchase_cost,
                    "purchase_date": c.purchase_date.isoformat() if c.purchase_date else None,
                    "warranty_expiry": c.warranty_expiry.isoformat() if c.warranty_expiry else None,
                    "defect_count": c.defect_count or 0,
                }
                for c in comps
            ],
        })
    return results


@router.get("/unassigned-components")
def list_unassigned_components(
    role: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(VIEW_ROLES)),
):
    q = db.query(Asset).filter(
        Asset.is_computer_set == False,
        Asset.parent_asset_id == None,
        Asset.is_active == True,
        Asset.status != AssetStatus.RETIRED,
    )
    if role:
        q = q.filter(Asset.component_role.ilike(f"%{role}%"))
    items = q.order_by(desc(Asset.id)).limit(100).all()
    return [
        {
            "id": c.id,
            "component_code": c.asset_id,
            "name": c.name,
            "component_role": c.component_role or c.category,
            "condition": c.condition or c.status.value,
            "acquisition_source": getattr(c, "acquisition_source", None) or "Existing College Inventory",
            "lab_name": c.laboratory.name if c.laboratory else None,
        }
        for c in items
    ]


@router.post("")
def create_computer_set(
    payload: ComputerSetCreateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(MANAGE_ROLES)),
):
    lab = db.query(Laboratory).filter(Laboratory.id == payload.lab_id, Laboratory.is_active == True).first()
    if not lab:
        raise HTTPException(status_code=404, detail="Laboratory not found.")
    if not verify_lab_access(current_user, lab.id, db):
        raise HTTPException(status_code=403, detail="You are not authorized to add computer sets to this laboratory.")

    # Enforce lab equipment capacity limit when counting Computer Sets
    max_cap = getattr(lab, "max_equipment_capacity", 60)
    unit_type = getattr(lab, "capacity_unit_type", "Computer Sets")
    if unit_type == "Computer Sets":
        current_sets = db.query(Asset).filter(
            Asset.lab_id == lab.id,
            Asset.is_computer_set == True,
            Asset.is_active == True,
            Asset.status != AssetStatus.RETIRED,
        ).count()
        if max_cap > 0 and current_sets >= max_cap:
            raise HTTPException(
                status_code=400,
                detail=f"Cannot register new Computer Set: {lab.name} has reached its maximum equipment capacity ({current_sets}/{max_cap} Computer Sets).",
            )

    set_code = (payload.set_code or _next_set_code(db)).upper().strip()
    if db.query(Asset).filter(Asset.asset_id == set_code).first():
        raise HTTPException(status_code=400, detail=f"Computer Set ID '{set_code}' already exists.")

    qr_code = f"QR-{set_code}"
    cs = Asset(
        asset_id=set_code,
        name=payload.set_name.strip(),
        category="IT and Computing Assets",
        tracking_type="Individual Asset",
        manufacturer=payload.manufacturer,
        model=payload.model,
        department_id=lab.department_id,
        lab_id=lab.id,
        location_in_lab=payload.location_in_lab,
        purchase_date=payload.purchase_date,
        purchase_cost=payload.purchase_cost,
        warranty_expiry=payload.warranty_expiry,
        expected_lifespan_years=payload.expected_lifespan_years or 5.0,
        status=AssetStatus.WORKING,
        condition="Working",
        qr_code=qr_code,
        is_computer_set=True,
        computer_set_code=set_code,
        component_role="Computer Set",
        acquisition_source="Newly Purchased",
        is_active=True,
    )
    db.add(cs)
    db.flush()

    created_components = []
    for comp in payload.components:
        comp_code = (comp.component_code or _next_component_code(db, comp.component_role)).upper().strip()
        if db.query(Asset).filter(Asset.asset_id == comp_code).first():
            raise HTTPException(status_code=400, detail=f"Component ID '{comp_code}' already exists.")
        comp_asset = Asset(
            asset_id=comp_code,
            name=comp.name.strip(),
            category="IT and Computing Assets",
            tracking_type="Individual Asset",
            serial_number=comp.serial_number,
            brand=comp.brand,
            manufacturer=comp.manufacturer or comp.brand,
            model=comp.model,
            department_id=lab.department_id,
            lab_id=lab.id,
            location_in_lab=payload.location_in_lab,
            purchase_date=comp.purchase_date or payload.purchase_date,
            purchase_cost=comp.purchase_cost,
            warranty_expiry=comp.warranty_expiry or payload.warranty_expiry,
            status=_condition_to_status(comp.condition),
            condition=comp.condition,
            qr_code=f"QR-{comp_code}",
            is_computer_set=False,
            parent_asset_id=cs.id,
            computer_set_code=set_code,
            component_role=comp.component_role,
            acquisition_source=comp.acquisition_source,
            is_active=True,
        )
        db.add(comp_asset)
        db.flush()
        _log_component_event(
            db, comp_asset, "Created", current_user,
            to_set_code=set_code, condition_after=comp.condition,
            acquisition_source=comp.acquisition_source,
            reason=f"Registered as part of {set_code}",
        )
        created_components.append(comp_code)

    log_audit(db, "CREATE_COMPUTER_SET", "Asset", str(cs.id), current_user, details=f"Created {set_code} with {len(created_components)} components", asset_code=set_code, lab_name=lab.name)
    db.commit()
    return {
        "id": cs.id,
        "set_code": cs.asset_id,
        "set_name": cs.name,
        "qr_code": cs.qr_code,
        "components_created": created_components,
    }


@router.get("/{set_id}/qr")
def get_computer_set_qr(
    set_id: int,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    cs = db.query(Asset).filter(Asset.id == set_id, Asset.is_computer_set == True).first()
    if not cs:
        raise HTTPException(status_code=404, detail="Computer set not found.")
    web_url = f"{get_frontend_base_url(request)}/?scan={cs.asset_id}"
    return {
        "set_code": cs.asset_id,
        "qr_code": cs.qr_code,
        "web_url": web_url,
        "qr_image_base64": generate_qr_base64(web_url),
    }


@router.post("/components/add")
def add_component_to_set(
    payload: ComponentAddToSetRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(MANAGE_ROLES)),
):
    cs = db.query(Asset).filter(Asset.id == payload.set_id, Asset.is_computer_set == True).first()
    if not cs:
        raise HTTPException(status_code=404, detail="Parent computer set not found.")
    if not verify_lab_access(current_user, cs.lab_id, db):
        raise HTTPException(status_code=403, detail="Access denied to this laboratory.")

    comp_code = (payload.component_code or _next_component_code(db, payload.component_role)).upper().strip()
    if db.query(Asset).filter(Asset.asset_id == comp_code).first():
        raise HTTPException(status_code=400, detail=f"Component ID '{comp_code}' already exists.")

    comp = Asset(
        asset_id=comp_code,
        name=payload.name.strip(),
        category="IT and Computing Assets",
        tracking_type="Individual Asset",
        serial_number=payload.serial_number,
        brand=payload.brand,
        manufacturer=payload.manufacturer or payload.brand,
        model=payload.model,
        department_id=cs.department_id,
        lab_id=cs.lab_id,
        location_in_lab=cs.location_in_lab,
        purchase_date=payload.purchase_date,
        purchase_cost=payload.purchase_cost,
        warranty_expiry=payload.warranty_expiry,
        status=_condition_to_status(payload.condition),
        condition=payload.condition,
        qr_code=f"QR-{comp_code}",
        is_computer_set=False,
        parent_asset_id=cs.id,
        computer_set_code=cs.asset_id,
        component_role=payload.component_role,
        acquisition_source=payload.acquisition_source,
        is_active=True,
    )
    db.add(comp)
    db.flush()
    _log_component_event(
        db, comp, "Assigned", current_user,
        to_set_code=cs.asset_id, condition_after=payload.condition,
        acquisition_source=payload.acquisition_source,
        reason=payload.notes or f"Added to {cs.asset_id}",
    )
    db.commit()
    return {"id": comp.id, "component_code": comp.asset_id, "assigned_to_set": cs.asset_id}


@router.post("/components/assign-or-transfer")
def assign_or_transfer_component(
    payload: ComponentAssignOrTransferRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(MANAGE_ROLES)),
):
    """
    Assigns, removes (target_set_id=None), or transfers a component to another set.
    Strictly enforces: a component can NEVER be assigned to two active sets simultaneously.
    """
    comp = db.query(Asset).filter(Asset.id == payload.component_id, Asset.is_computer_set == False).first()
    if not comp:
        raise HTTPException(status_code=404, detail="Component not found.")

    old_set_code = comp.computer_set_code
    old_condition = comp.condition or comp.status.value

    if payload.target_set_id is None:
        comp.parent_asset_id = None
        comp.computer_set_code = None
        event_type = "Removed"
        new_set_code = None
    else:
        target = db.query(Asset).filter(Asset.id == payload.target_set_id, Asset.is_computer_set == True).first()
        if not target:
            raise HTTPException(status_code=404, detail="Target computer set not found.")
        if not verify_lab_access(current_user, target.lab_id, db):
            raise HTTPException(status_code=403, detail="Access denied to target laboratory.")
        if comp.parent_asset_id is not None and comp.parent_asset_id == target.id:
            raise HTTPException(status_code=400, detail=f"Component {comp.asset_id} is already assigned to {target.asset_id}.")
        event_type = "Transferred" if comp.parent_asset_id is not None else "Assigned"
        comp.parent_asset_id = target.id
        comp.computer_set_code = target.asset_id
        comp.lab_id = target.lab_id
        comp.department_id = target.department_id
        comp.location_in_lab = target.location_in_lab
        new_set_code = target.asset_id

    if payload.acquisition_source:
        comp.acquisition_source = payload.acquisition_source
    if payload.condition:
        comp.condition = payload.condition
        comp.status = _condition_to_status(payload.condition)

    _log_component_event(
        db, comp, event_type, current_user,
        from_set_code=old_set_code, to_set_code=new_set_code,
        condition_before=old_condition, condition_after=comp.condition or comp.status.value,
        acquisition_source=payload.acquisition_source or comp.acquisition_source,
        reason=payload.reason,
    )
    if event_type == "Transferred":
        db.add(ComponentReplacementHistory(
            computer_set_id=payload.target_set_id,
            computer_set_code=new_set_code or "",
            component_role=comp.component_role or "Accessory",
            old_component_id=comp.id,
            old_component_code=comp.asset_id,
            old_component_name=comp.name,
            old_component_new_condition=comp.condition or "Working",
            new_component_id=comp.id,
            new_component_code=comp.asset_id,
            new_component_name=comp.name,
            source_set_code=old_set_code,
            previous_set_code=old_set_code,
            new_set_code=new_set_code,
            replacement_source="Transferred from Another Computer Set",
            reason=payload.reason,
            replaced_by_id=current_user.id,
            replaced_at=datetime.utcnow(),
        ))
    log_audit(db, f"COMPONENT_{event_type.upper()}", "Asset", str(comp.id), current_user, details=f"{comp.asset_id}: {old_set_code} -> {new_set_code} ({payload.reason})", asset_code=comp.asset_id)
    db.commit()
    return {"component_code": comp.asset_id, "previous_set_code": old_set_code, "new_set_code": new_set_code, "event_type": event_type}


@router.post("/components/damage-and-replace")
def report_damage_and_replace(
    payload: ComponentDamageAndReplaceRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(MANAGE_ROLES)),
):
    """Complete component damage + replacement workflow preserving full history on BOTH sets."""
    cs = db.query(Asset).filter(Asset.id == payload.computer_set_id, Asset.is_computer_set == True).first()
    if not cs:
        raise HTTPException(status_code=404, detail="Computer set not found.")
    if not verify_lab_access(current_user, cs.lab_id, db):
        raise HTTPException(status_code=403, detail="Access denied to this laboratory.")

    old_comp = db.query(Asset).filter(Asset.id == payload.damaged_component_id, Asset.parent_asset_id == cs.id).first()
    if not old_comp:
        raise HTTPException(status_code=404, detail="Damaged component is not currently assigned to this computer set.")

    prev_cond = old_comp.condition or old_comp.status.value
    old_comp.condition = payload.new_damaged_condition
    old_comp.status = _condition_to_status(payload.new_damaged_condition)
    old_comp.defect_count = (old_comp.defect_count or 0) + 1
    old_comp.parent_asset_id = None
    old_comp.computer_set_code = None

    _log_component_event(
        db, old_comp, "Damaged", current_user,
        from_set_code=cs.asset_id, to_set_code=None,
        condition_before=prev_cond, condition_after=payload.new_damaged_condition,
        reason=f"{payload.damage_reason}: {payload.damage_description}",
        photo_url=payload.photo_url,
    )

    source_set_code = None
    if payload.replacement_component_id:
        new_comp = db.query(Asset).filter(Asset.id == payload.replacement_component_id, Asset.is_computer_set == False).first()
        if not new_comp:
            raise HTTPException(status_code=404, detail="Selected replacement component not found.")
        source_set_code = new_comp.computer_set_code
        new_comp.parent_asset_id = cs.id
        new_comp.computer_set_code = cs.asset_id
        new_comp.lab_id = cs.lab_id
        new_comp.department_id = cs.department_id
        new_comp.location_in_lab = cs.location_in_lab
        new_comp.acquisition_source = payload.replacement_source
        new_comp.condition = "Working"
        new_comp.status = AssetStatus.WORKING
    elif payload.new_component_name:
        new_code = (payload.new_component_code or _next_component_code(db, old_comp.component_role or "Accessory")).upper().strip()
        if db.query(Asset).filter(Asset.asset_id == new_code).first():
            raise HTTPException(status_code=400, detail=f"Replacement Component ID '{new_code}' already exists.")
        new_comp = Asset(
            asset_id=new_code,
            name=payload.new_component_name.strip(),
            category="IT and Computing Assets",
            tracking_type="Individual Asset",
            serial_number=payload.new_component_serial,
            brand=payload.new_component_brand,
            manufacturer=payload.new_component_brand,
            department_id=cs.department_id,
            lab_id=cs.lab_id,
            location_in_lab=cs.location_in_lab,
            purchase_date=datetime.utcnow(),
            purchase_cost=payload.new_component_cost,
            status=AssetStatus.WORKING,
            condition="Working",
            qr_code=f"QR-{new_code}",
            is_computer_set=False,
            parent_asset_id=cs.id,
            computer_set_code=cs.asset_id,
            component_role=old_comp.component_role,
            acquisition_source=payload.replacement_source,
            is_active=True,
        )
        db.add(new_comp)
        db.flush()
    else:
        raise HTTPException(status_code=400, detail="Select an existing replacement component OR enter a newly purchased replacement component.")

    _log_component_event(
        db, new_comp, "Replaced", current_user,
        from_set_code=source_set_code, to_set_code=cs.asset_id,
        condition_after="Working",
        acquisition_source=payload.replacement_source,
        reason=f"Replaced {old_comp.asset_id} in {cs.asset_id}: {payload.damage_reason}",
    )

    rep_record = ComponentReplacementHistory(
        computer_set_id=cs.id,
        computer_set_code=cs.asset_id,
        component_role=old_comp.component_role or "Accessory",
        old_component_id=old_comp.id,
        old_component_code=old_comp.asset_id,
        old_component_name=old_comp.name,
        old_component_new_condition=payload.new_damaged_condition,
        new_component_id=new_comp.id,
        new_component_code=new_comp.asset_id,
        new_component_name=new_comp.name,
        source_set_code=source_set_code,
        previous_set_code=source_set_code or cs.asset_id,
        new_set_code=cs.asset_id,
        replacement_source=payload.replacement_source,
        photo_url=payload.photo_url,
        approval_notes=payload.approval_notes,
        reason=f"{payload.damage_reason}: {payload.damage_description}",
        replaced_by_id=current_user.id,
        replaced_at=datetime.utcnow(),
    )
    db.add(rep_record)
    log_audit(db, "COMPONENT_REPLACED", "Asset", str(cs.id), current_user, details=f"In {cs.asset_id}: {old_comp.asset_id} replaced by {new_comp.asset_id} (source: {payload.replacement_source})", asset_code=cs.asset_id)
    db.commit()

    return {
        "computer_set_code": cs.asset_id,
        "old_component_code": old_comp.asset_id,
        "old_component_condition": old_comp.condition,
        "new_component_code": new_comp.asset_id,
        "source_set_code": source_set_code,
        "replacement_source": payload.replacement_source,
    }


@router.post("/components/repair")
def record_component_repair(
    payload: ComponentRepairRecordRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(MANAGE_ROLES)),
):
    comp = db.query(Asset).filter(Asset.id == payload.component_id, Asset.is_computer_set == False).first()
    if not comp:
        raise HTTPException(status_code=404, detail="Component not found.")
    before = comp.condition or comp.status.value
    comp.condition = payload.condition_after_repair
    comp.status = _condition_to_status(payload.condition_after_repair)
    to_set_code = comp.computer_set_code
    if payload.return_to_set_id is not None:
        target = db.query(Asset).filter(Asset.id == payload.return_to_set_id, Asset.is_computer_set == True).first()
        if not target:
            raise HTTPException(status_code=404, detail="Target return computer set not found.")
        comp.parent_asset_id = target.id
        comp.computer_set_code = target.asset_id
        comp.acquisition_source = "Repaired and Returned"
        to_set_code = target.asset_id

    _log_component_event(
        db, comp, "Repaired", current_user,
        to_set_code=to_set_code, condition_before=before,
        condition_after=comp.condition, acquisition_source=comp.acquisition_source,
        reason=payload.repair_notes, repair_cost=payload.repair_cost,
    )
    db.commit()
    return {"component_code": comp.asset_id, "condition": comp.condition, "assigned_to_set": to_set_code}


@router.get("/components/{component_id}/history")
def get_component_history(
    component_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(VIEW_ROLES)),
):
    comp = db.query(Asset).filter(Asset.id == component_id).first()
    if not comp:
        raise HTTPException(status_code=404, detail="Component not found.")
    events = db.query(ComponentEventLog).filter(ComponentEventLog.component_id == component_id).order_by(desc(ComponentEventLog.created_at)).all()
    replacements = db.query(ComponentReplacementHistory).filter(
        (ComponentReplacementHistory.old_component_id == component_id)
        | (ComponentReplacementHistory.new_component_id == component_id)
    ).order_by(desc(ComponentReplacementHistory.replaced_at)).all()
    return {
        "component": {
            "id": comp.id,
            "component_code": comp.asset_id,
            "name": comp.name,
            "component_role": comp.component_role,
            "manufacturer": comp.manufacturer or comp.brand,
            "purchase_date": comp.purchase_date.isoformat() if comp.purchase_date else None,
            "purchase_cost": comp.purchase_cost,
            "warranty_expiry": comp.warranty_expiry.isoformat() if comp.warranty_expiry else None,
            "condition": comp.condition or comp.status.value,
            "acquisition_source": getattr(comp, "acquisition_source", None) or "Existing College Inventory",
            "current_set_code": comp.computer_set_code,
            "defect_count": comp.defect_count or 0,
        },
        "events": [
            {
                "id": e.id,
                "event_type": e.event_type,
                "from_set_code": e.from_set_code,
                "to_set_code": e.to_set_code,
                "condition_before": e.condition_before,
                "condition_after": e.condition_after,
                "acquisition_source": e.acquisition_source,
                "reason": e.reason,
                "repair_cost": e.repair_cost,
                "photo_url": e.photo_url,
                "performed_by_name": e.performed_by.full_name if e.performed_by else "System",
                "created_at": e.created_at.isoformat() if e.created_at else None,
            }
            for e in events
        ],
        "replacements": [
            {
                "id": r.id,
                "computer_set_code": r.computer_set_code,
                "old_component_code": r.old_component_code,
                "new_component_code": r.new_component_code,
                "previous_set_code": getattr(r, "previous_set_code", None) or r.source_set_code,
                "new_set_code": getattr(r, "new_set_code", None) or r.computer_set_code,
                "replacement_source": getattr(r, "replacement_source", None),
                "reason": r.reason,
                "replaced_at": r.replaced_at.isoformat() if r.replaced_at else None,
            }
            for r in replacements
        ],
    }


@router.get("/analytics")
def get_computer_set_analytics(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(VIEW_ROLES)),
):
    total_sets = db.query(Asset).filter(Asset.is_computer_set == True, Asset.is_active == True).count()
    components = db.query(Asset).filter(Asset.is_computer_set == False, Asset.component_role != None, Asset.is_active == True).all()
    by_type = {}
    damaged_by_type = {}
    under_repair = 0
    for c in components:
        role = c.component_role or "Accessory"
        by_type[role] = by_type.get(role, 0) + 1
        cond = (c.condition or "").lower()
        if cond in ("damaged", "under repair", "needs maintenance"):
            damaged_by_type[role] = damaged_by_type.get(role, 0) + 1
        if cond == "under repair":
            under_repair += 1

    repair_events = db.query(ComponentEventLog).filter(ComponentEventLog.event_type == "Repaired").all()
    total_repair_expense = round(sum(e.repair_cost or 0.0 for e in repair_events), 2)
    frequently_damaged = sorted(
        [{"component_code": c.asset_id, "name": c.name, "role": c.component_role, "defect_count": c.defect_count or 0}
         for c in components if (c.defect_count or 0) > 0],
        key=lambda x: x["defect_count"],
        reverse=True,
    )[:10]

    return {
        "total_computer_sets": total_sets,
        "total_components": len(components),
        "components_by_type": by_type,
        "damaged_by_type": damaged_by_type,
        "components_under_repair": under_repair,
        "total_repair_expense_inr": total_repair_expense,
        "frequently_damaged_components": frequently_damaged,
        "ai_note": "Component failure rankings are computed strictly from recorded defect counts and repair logs in the database, not assumptions.",
    }


@router.put("/{set_id}")
def update_computer_set(
    set_id: int,
    payload: ComputerSetUpdateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(MANAGE_ROLES)),
):
    cs = db.query(Asset).filter(Asset.id == set_id, Asset.is_computer_set == True).first()
    if not cs:
        raise HTTPException(status_code=404, detail="Computer set not found.")
    if not verify_lab_access(current_user, cs.lab_id, db):
        raise HTTPException(status_code=403, detail="Access denied to this laboratory.")

    if payload.lab_id is not None and payload.lab_id != cs.lab_id:
        new_lab = db.query(Laboratory).filter(Laboratory.id == payload.lab_id, Laboratory.is_active == True).first()
        if not new_lab:
            raise HTTPException(status_code=404, detail="Target laboratory not found.")
        if not verify_lab_access(current_user, new_lab.id, db):
            raise HTTPException(status_code=403, detail="Access denied to target laboratory.")
        cs.lab_id = new_lab.id
        cs.department_id = new_lab.department_id
        # Keep child components synced to same lab
        for child in db.query(Asset).filter(Asset.parent_asset_id == cs.id, Asset.is_active == True).all():
            child.lab_id = new_lab.id
            child.department_id = new_lab.department_id

    if payload.set_name is not None:
        cs.name = payload.set_name.strip()
    if payload.location_in_lab is not None:
        cs.location_in_lab = payload.location_in_lab.strip() or None
    if payload.manufacturer is not None:
        cs.manufacturer = payload.manufacturer.strip() or None
    if payload.model is not None:
        cs.model = payload.model.strip() or None
    if payload.condition is not None:
        cs.condition = payload.condition.strip()
        cs.status = _condition_to_status(cs.condition)

    log_audit(db, "UPDATE_COMPUTER_SET", "Asset", str(cs.id), current_user, details=f"Updated {cs.asset_id} ({cs.name}, {cs.location_in_lab})", asset_code=cs.asset_id)
    db.commit()
    return {"id": cs.id, "set_code": cs.asset_id, "set_name": cs.name, "lab_id": cs.lab_id, "location_in_lab": cs.location_in_lab, "condition": cs.condition or cs.status.value}


@router.put("/components/{component_id}")
def update_component(
    component_id: int,
    payload: ComponentUpdateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(MANAGE_ROLES)),
):
    comp = db.query(Asset).filter(Asset.id == component_id, Asset.is_computer_set == False).first()
    if not comp:
        raise HTTPException(status_code=404, detail="Component not found.")
    if not verify_lab_access(current_user, comp.lab_id, db):
        raise HTTPException(status_code=403, detail="Access denied to this laboratory.")

    before_cond = comp.condition or comp.status.value
    if payload.name is not None:
        comp.name = payload.name.strip()
    if payload.component_role is not None:
        comp.component_role = payload.component_role.strip()
    if payload.brand is not None:
        comp.brand = payload.brand.strip() or None
        comp.manufacturer = comp.brand
    if payload.model is not None:
        comp.model = payload.model.strip() or None
    if payload.serial_number is not None:
        comp.serial_number = payload.serial_number.strip() or None
    if payload.acquisition_source is not None:
        comp.acquisition_source = payload.acquisition_source.strip()
    if payload.condition is not None:
        comp.condition = payload.condition.strip()
        comp.status = _condition_to_status(comp.condition)

    _log_component_event(
        db, comp, "Updated", current_user,
        from_set_code=comp.computer_set_code, to_set_code=comp.computer_set_code,
        condition_before=before_cond, condition_after=comp.condition or comp.status.value,
        acquisition_source=comp.acquisition_source,
        reason="Edited component details",
    )
    log_audit(db, "UPDATE_COMPONENT", "Asset", str(comp.id), current_user, details=f"Edited {comp.asset_id} ({comp.name})", asset_code=comp.asset_id)
    db.commit()
    return {"id": comp.id, "component_code": comp.asset_id, "name": comp.name, "condition": comp.condition or comp.status.value}
