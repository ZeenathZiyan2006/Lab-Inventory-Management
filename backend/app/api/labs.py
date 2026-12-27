from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, status, Request
from sqlalchemy import desc
from sqlalchemy.orm import Session
from typing import List
from app.core.database import get_db
from app.core.permissions import get_current_user, require_roles, verify_lab_access
from app.models.models import (
    Laboratory, Department, User, UserRole, Asset, BulkInventory,
    FaultReport, FaultStatus, AssetStatus, LabCapacityHistory, LabEquipmentItemCapacity,
)
from app.schemas.schemas import (
    LaboratoryCreate, LaboratoryUpdate, LaboratoryResponse, DepartmentResponse,
    LabEquipmentCapacityUpdate, LabSeatingCapacityUpdate,
    LabEquipmentItemCapacityCreate, LabEquipmentItemCapacityUpdate,
)
from app.services.qr_service import generate_qr_base64
from app.services.audit_service import log_audit
from app.api.qr import get_frontend_base_url

router = APIRouter(prefix="/labs", tags=["Laboratories"])

def _format_lab_response(lab: Laboratory, db: Session) -> dict:
    active_equipment_count = db.query(Asset).filter(
        Asset.lab_id == lab.id,
        Asset.is_active == True,
        Asset.status != AssetStatus.RETIRED
    ).count()

    open_fault_count = db.query(FaultReport).filter(
        FaultReport.lab_id == lab.id,
        FaultReport.status.notin_([FaultStatus.RESOLVED, FaultStatus.CLOSED])
    ).count()

    bulk_count = db.query(BulkInventory).filter(BulkInventory.lab_id == lab.id).count()

    instructors = [u for u in lab.assigned_users if u.is_active]

    return {
        "id": lab.id,
        "name": lab.name,
        "code": lab.code,
        "department_id": lab.department_id,
        "department_name": lab.department.name if lab.department else "Artificial Intelligence and Data Science",
        "room_number": lab.room_number,
        "room_type": getattr(lab, "room_type", None) or ("Classroom" if "classroom" in (lab.name or "").lower() or "cls" in (lab.code or "").lower() else "Lab"),
        "description": lab.description,
        "qr_code": lab.qr_code,
        "is_active": lab.is_active,
        "created_at": lab.created_at,
        "assigned_instructor_names": [u.full_name for u in instructors],
        "assigned_instructor_ids": [u.id for u in instructors],
        "active_equipment_count": active_equipment_count,
        "open_fault_count": open_fault_count,
        "bulk_items_count": bulk_count
    }

@router.get("/departments", response_model=List[DepartmentResponse])
def get_departments(db: Session = Depends(get_db)):
    return db.query(Department).all()

@router.get("", response_model=List[LaboratoryResponse])
def get_laboratories(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    if current_user.role in [UserRole.ADMIN, UserRole.SERVER, UserRole.HOD, UserRole.PRINCIPAL, UserRole.TECHNICIAN]:
        labs = db.query(Laboratory).filter(Laboratory.is_active == True).all()
    else:
        labs = [l for l in current_user.assigned_labs if l.is_active]

    return [_format_lab_response(lab, db) for lab in labs]

@router.get("/{lab_id}", response_model=LaboratoryResponse)
def get_laboratory(
    lab_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    lab = db.query(Laboratory).filter(Laboratory.id == lab_id, Laboratory.is_active == True).first()
    if not lab:
        raise HTTPException(status_code=404, detail="Laboratory not found")

    if current_user.role == UserRole.LAB_INSTRUCTOR and lab not in current_user.assigned_labs:
        raise HTTPException(status_code=403, detail="Access denied: You are not assigned to this laboratory")

    return _format_lab_response(lab, db)

@router.post("", response_model=LaboratoryResponse)
def create_laboratory(
    payload: LaboratoryCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([UserRole.ADMIN]))
):
    existing = db.query(Laboratory).filter(Laboratory.code == payload.code.upper().strip()).first()
    if existing:
        raise HTTPException(status_code=400, detail="Laboratory code already registered")

    qr_token = f"LAB-{payload.code.upper().strip()}"
    new_lab = Laboratory(
        name=payload.name,
        code=payload.code.upper().strip(),
        department_id=payload.department_id,
        room_number=payload.room_number,
        room_type=payload.room_type or ("Classroom" if "classroom" in payload.name.lower() or "cls" in payload.code.lower() else "Lab"),
        description=payload.description,
        qr_code=qr_token,
        is_active=True
    )

    if payload.assigned_instructor_ids:
        instructors = db.query(User).filter(User.id.in_(payload.assigned_instructor_ids)).all()
        new_lab.assigned_users = instructors

    db.add(new_lab)
    db.commit()
    db.refresh(new_lab)

    log_audit(db, "CREATE_LAB", "Laboratory", str(new_lab.id), current_user, f"Created {new_lab.name} ({new_lab.code})")
    return _format_lab_response(new_lab, db)

@router.put("/{lab_id}", response_model=LaboratoryResponse)
def update_laboratory(
    lab_id: int,
    payload: LaboratoryUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([UserRole.ADMIN]))
):
    lab = db.query(Laboratory).filter(Laboratory.id == lab_id).first()
    if not lab:
        raise HTTPException(status_code=404, detail="Laboratory not found")

    old_code = lab.code
    if payload.name is not None:
        lab.name = payload.name
    if payload.code is not None:
        clean_code = payload.code.upper().strip()
        if clean_code != lab.code:
            existing = db.query(Laboratory).filter(Laboratory.code == clean_code, Laboratory.id != lab_id).first()
            if existing:
                raise HTTPException(status_code=400, detail="Laboratory code already registered")
            lab.code = clean_code
            lab.qr_code = f"LAB-{clean_code}"
    if payload.room_number is not None:
        lab.room_number = payload.room_number
    if payload.room_type is not None:
        lab.room_type = payload.room_type
    if payload.description is not None:
        lab.description = payload.description

    if payload.assigned_instructor_ids is not None:
        instructors = db.query(User).filter(User.id.in_(payload.assigned_instructor_ids)).all()
        lab.assigned_users = instructors

    db.commit()
    db.refresh(lab)

    action_name = "LAB_ID_CHANGED" if old_code != lab.code else "UPDATE_LAB"
    log_audit(
        db,
        action_name,
        "Laboratory",
        str(lab.id),
        current_user,
        details=f"Updated {lab.name} (Code: {old_code} -> {lab.code})",
        lab_name=lab.name,
        department_name=lab.department.name if lab.department else "AI & Data Science",
    )
    return _format_lab_response(lab, db)

@router.get("/{lab_id}/qr")
def get_lab_qr(
    lab_id: int,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    lab = db.query(Laboratory).filter(Laboratory.id == lab_id).first()
    if not lab:
        raise HTTPException(status_code=404, detail="Laboratory not found")
    
    web_url = f"{get_frontend_base_url(request)}/?scan={lab.code}"
    qr_image = generate_qr_base64(web_url)
    return {
        "lab_id": lab.id,
        "name": lab.name,
        "code": lab.code,
        "qr_code_token": lab.qr_code,
        "web_url": web_url,
        "qr_image_base64": qr_image
    }

@router.get("/{lab_id}/label")
def get_lab_door_label(
    lab_id: int,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Generates printable door placard metadata and QR token encoding a direct browser URL."""
    lab = db.query(Laboratory).filter(Laboratory.id == lab_id).first()
    if not lab:
        raise HTTPException(status_code=404, detail="Laboratory not found")

    web_url = f"{get_frontend_base_url(request)}/?scan={lab.code}"
    qr_image = generate_qr_base64(web_url)
    return {
        "institution": "Shri Madhwa Vadiraja Institute of Technology & Management (SMVITM)",
        "department": lab.department.name if lab.department else "Department of Artificial Intelligence & Data Science",
        "lab_name": lab.name,
        "room_number": lab.room_number,
        "code": lab.code,
        "qr_code_token": f"SMVITM_LAB:{lab.qr_code}",
        "web_url": web_url,
        "qr_image_base64": qr_image,
        "instructors": [u.full_name for u in lab.assigned_users if u.is_active]
    }


def _compute_registered_equipment(lab: Laboratory, db: Session) -> int:
    """Computes registered equipment strictly using configured capacity_unit_type to avoid double-counting components."""
    unit_type = getattr(lab, "capacity_unit_type", None) or "Computer Sets"
    q = db.query(Asset).filter(
        Asset.lab_id == lab.id,
        Asset.is_active == True,
        Asset.status != AssetStatus.RETIRED,
    )
    if unit_type == "Computer Sets":
        return q.filter(Asset.is_computer_set == True).count()
    if unit_type == "Individual Assets":
        return q.filter(Asset.parent_asset_id == None).count()
    return q.count()


@router.get("/{lab_id}/capacity")
def get_lab_capacity(
    lab_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([UserRole.ADMIN, UserRole.SERVER, UserRole.LAB_INSTRUCTOR, UserRole.HOD, UserRole.PRINCIPAL])),
):
    lab = db.query(Laboratory).filter(Laboratory.id == lab_id, Laboratory.is_active == True).first()
    if not lab:
        raise HTTPException(status_code=404, detail="Laboratory not found")
    if current_user.role == UserRole.LAB_INSTRUCTOR and lab not in current_user.assigned_labs:
        raise HTTPException(status_code=403, detail="Access denied: You are not assigned to this laboratory")

    max_cap = getattr(lab, "max_equipment_capacity", 60) or 0
    unit_type = getattr(lab, "capacity_unit_type", None) or "Computer Sets"
    registered = _compute_registered_equipment(lab, db)
    remaining = max(0, max_cap - registered)
    util_pct = round((registered / max_cap) * 100, 1) if max_cap > 0 else 0.0

    total_seats = getattr(lab, "total_physical_seats", 60) or 0
    unusable_seats = getattr(lab, "unusable_seats", 0) or 0
    occupied_seats = getattr(lab, "occupied_seats", 0) or 0
    usable_seats = max(0, total_seats - unusable_seats)
    available_seats = max(0, usable_seats - occupied_seats)

    history = (
        db.query(LabCapacityHistory)
        .filter(LabCapacityHistory.lab_id == lab.id)
        .order_by(desc(LabCapacityHistory.created_at))
        .limit(40)
        .all()
    )

    cap_user = db.query(User).filter(User.id == lab.capacity_updated_by_id).first() if getattr(lab, "capacity_updated_by_id", None) else None
    seat_user = db.query(User).filter(User.id == lab.seating_updated_by_id).first() if getattr(lab, "seating_updated_by_id", None) else None

    return {
        "lab_id": lab.id,
        "lab_name": lab.name,
        "lab_code": lab.code,
        "equipment_capacity": {
            "max_equipment_capacity": max_cap,
            "capacity_unit_type": unit_type,
            "currently_registered": registered,
            "remaining_capacity": remaining,
            "utilization_percent": util_pct,
            "is_nearly_full": util_pct >= 85.0,
            "is_over_capacity": registered > max_cap and max_cap > 0,
            "updated_at": lab.capacity_updated_at.isoformat() if getattr(lab, "capacity_updated_at", None) else None,
            "updated_by_name": cap_user.full_name if cap_user else None,
        },
        "seating_capacity": {
            "total_physical_seats": total_seats,
            "unusable_seats": unusable_seats,
            "usable_seats": usable_seats,
            "occupied_seats": occupied_seats,
            "available_seats": available_seats,
            "unusable_seats_reason": getattr(lab, "unusable_seats_reason", None),
            "utilization_percent": round((occupied_seats / usable_seats) * 100, 1) if usable_seats > 0 else 0.0,
            "updated_at": lab.seating_updated_at.isoformat() if getattr(lab, "seating_updated_at", None) else None,
            "updated_by_name": seat_user.full_name if seat_user else None,
        },
        "history": [
            {
                "id": h.id,
                "capacity_kind": h.capacity_kind,
                "action": h.action,
                "previous_value": h.previous_value,
                "new_value": h.new_value,
                "reason": h.reason,
                "changed_by_name": h.changed_by.full_name if h.changed_by else "System",
                "result": h.result,
                "created_at": h.created_at.isoformat() if h.created_at else None,
            }
            for h in history
        ],
    }


@router.put("/{lab_id}/equipment-capacity")
def update_lab_equipment_capacity(
    lab_id: int,
    payload: LabEquipmentCapacityUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([UserRole.ADMIN, UserRole.SERVER])),
):
    lab = db.query(Laboratory).filter(Laboratory.id == lab_id, Laboratory.is_active == True).first()
    if not lab:
        raise HTTPException(status_code=404, detail="Laboratory not found")
    valid_units = {"Computer Sets", "Individual Assets", "All Units"}
    if payload.capacity_unit_type not in valid_units:
        raise HTTPException(status_code=400, detail=f"capacity_unit_type must be one of {sorted(valid_units)}")

    prev = f"max={lab.max_equipment_capacity}, unit={lab.capacity_unit_type}"
    lab.max_equipment_capacity = payload.max_equipment_capacity
    lab.capacity_unit_type = payload.capacity_unit_type
    lab.capacity_updated_at = datetime.utcnow()
    lab.capacity_updated_by_id = current_user.id

    db.add(LabCapacityHistory(
        lab_id=lab.id,
        capacity_kind="EQUIPMENT",
        action="EQUIPMENT_CAPACITY_UPDATED",
        previous_value=prev,
        new_value=f"max={lab.max_equipment_capacity}, unit={lab.capacity_unit_type}",
        reason=payload.reason,
        changed_by_id=current_user.id,
        result="Success",
    ))
    log_audit(db, "EQUIPMENT_CAPACITY_UPDATED", "Laboratory", str(lab.id), current_user, details=f"{prev} -> max={lab.max_equipment_capacity}, unit={lab.capacity_unit_type}", lab_name=lab.name)
    db.commit()
    return get_lab_capacity(lab_id, db, current_user)


@router.put("/{lab_id}/seating-capacity")
def update_lab_seating_capacity(
    lab_id: int,
    payload: LabSeatingCapacityUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([UserRole.ADMIN, UserRole.SERVER, UserRole.LAB_INSTRUCTOR])),
):
    lab = db.query(Laboratory).filter(Laboratory.id == lab_id, Laboratory.is_active == True).first()
    if not lab:
        raise HTTPException(status_code=404, detail="Laboratory not found")
    if not verify_lab_access(current_user, lab.id, db):
        raise HTTPException(status_code=403, detail="Access denied: You are not assigned to this laboratory")

    if payload.unusable_seats > payload.total_physical_seats:
        raise HTTPException(status_code=400, detail="Unusable seats cannot exceed total physical seats.")
    usable = payload.total_physical_seats - payload.unusable_seats
    if payload.occupied_seats > usable:
        raise HTTPException(
            status_code=400,
            detail=f"Occupied seats ({payload.occupied_seats}) cannot exceed usable seats ({usable} = {payload.total_physical_seats} - {payload.unusable_seats}).",
        )

    prev = f"total={lab.total_physical_seats}, unusable={lab.unusable_seats}, occupied={lab.occupied_seats}"
    lab.total_physical_seats = payload.total_physical_seats
    lab.unusable_seats = payload.unusable_seats
    lab.occupied_seats = payload.occupied_seats
    lab.unusable_seats_reason = payload.unusable_seats_reason
    lab.seating_updated_at = datetime.utcnow()
    lab.seating_updated_by_id = current_user.id

    db.add(LabCapacityHistory(
        lab_id=lab.id,
        capacity_kind="SEATING",
        action="SEATING_CAPACITY_UPDATED",
        previous_value=prev,
        new_value=f"total={lab.total_physical_seats}, unusable={lab.unusable_seats}, occupied={lab.occupied_seats}, usable={usable}",
        reason=payload.reason or payload.unusable_seats_reason,
        changed_by_id=current_user.id,
        result="Success",
    ))
    log_audit(db, "SEATING_CAPACITY_UPDATED", "Laboratory", str(lab.id), current_user, details=f"{prev} -> total={lab.total_physical_seats}, unusable={lab.unusable_seats}, occupied={lab.occupied_seats}", lab_name=lab.name)
    db.commit()
    return get_lab_capacity(lab_id, db, current_user)


def _format_tracker_item(row: LabEquipmentItemCapacity, lab: Laboratory) -> dict:
    remaining = max(0, (row.max_count or 0) - (row.used_count or 0))
    util_pct = round(((row.used_count or 0) / row.max_count) * 100, 1) if (row.max_count or 0) > 0 else 0.0
    return {
        "id": row.id,
        "lab_id": row.lab_id,
        "lab_name": lab.name,
        "lab_code": lab.code,
        "equipment_name": row.equipment_name,
        "category": row.category,
        "max_count": row.max_count,
        "used_count": row.used_count,
        "remaining_count": remaining,
        "over_count": max(0, (row.used_count or 0) - (row.max_count or 0)),
        "utilization_percent": util_pct,
        "location_place": row.location_place,
        "condition_type": row.condition_type,
        "notes": row.notes,
        "updated_by_name": row.updated_by.full_name if row.updated_by else None,
        "updated_at": row.updated_at.isoformat() if row.updated_at else None,
    }


@router.get("/{lab_id}/equipment-tracker")
def list_lab_equipment_tracker(
    lab_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([UserRole.ADMIN, UserRole.SERVER, UserRole.LAB_INSTRUCTOR, UserRole.HOD, UserRole.PRINCIPAL])),
):
    lab = db.query(Laboratory).filter(Laboratory.id == lab_id, Laboratory.is_active == True).first()
    if not lab:
        raise HTTPException(status_code=404, detail="Laboratory not found")
    if current_user.role == UserRole.LAB_INSTRUCTOR and lab not in current_user.assigned_labs:
        raise HTTPException(status_code=403, detail="Access denied: You are not assigned to this laboratory")
    rows = (
        db.query(LabEquipmentItemCapacity)
        .filter(LabEquipmentItemCapacity.lab_id == lab.id)
        .order_by(LabEquipmentItemCapacity.category, LabEquipmentItemCapacity.equipment_name)
        .all()
    )
    return [_format_tracker_item(r, lab) for r in rows]


@router.post("/{lab_id}/equipment-tracker")
def create_lab_equipment_tracker_item(
    lab_id: int,
    payload: LabEquipmentItemCapacityCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([UserRole.ADMIN, UserRole.SERVER, UserRole.LAB_INSTRUCTOR])),
):
    lab = db.query(Laboratory).filter(Laboratory.id == lab_id, Laboratory.is_active == True).first()
    if not lab:
        raise HTTPException(status_code=404, detail="Laboratory not found")
    if not verify_lab_access(current_user, lab.id, db):
        raise HTTPException(status_code=403, detail="Access denied: You are not assigned to this laboratory")
    row = LabEquipmentItemCapacity(
        lab_id=lab.id,
        equipment_name=payload.equipment_name.strip(),
        category=payload.category.strip(),
        max_count=payload.max_count,
        used_count=payload.used_count,
        location_place=(payload.location_place or "").strip() or None,
        condition_type=payload.condition_type.strip(),
        notes=(payload.notes or "").strip() or None,
        updated_by_id=current_user.id,
    )
    db.add(row)
    db.add(LabCapacityHistory(
        lab_id=lab.id,
        capacity_kind="EQUIPMENT_ITEM",
        action="EQUIPMENT_ITEM_ADDED",
        new_value=f"{row.equipment_name} ({row.category}): max={row.max_count}, used={row.used_count}, place={row.location_place or '—'}, {row.condition_type}",
        changed_by_id=current_user.id,
        result="Success",
    ))
    log_audit(db, "EQUIPMENT_TRACKER_CREATED", "LabEquipmentItemCapacity", str(lab.id), current_user, details=f"Added {row.equipment_name} (max={row.max_count}, used={row.used_count})", lab_name=lab.name)
    db.commit()
    db.refresh(row)
    return _format_tracker_item(row, lab)


@router.put("/{lab_id}/equipment-tracker/{item_id}")
def update_lab_equipment_tracker_item(
    lab_id: int,
    item_id: int,
    payload: LabEquipmentItemCapacityUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([UserRole.ADMIN, UserRole.SERVER, UserRole.LAB_INSTRUCTOR])),
):
    lab = db.query(Laboratory).filter(Laboratory.id == lab_id, Laboratory.is_active == True).first()
    if not lab:
        raise HTTPException(status_code=404, detail="Laboratory not found")
    if not verify_lab_access(current_user, lab.id, db):
        raise HTTPException(status_code=403, detail="Access denied: You are not assigned to this laboratory")
    row = db.query(LabEquipmentItemCapacity).filter(LabEquipmentItemCapacity.id == item_id, LabEquipmentItemCapacity.lab_id == lab.id).first()
    if not row:
        raise HTTPException(status_code=404, detail="Equipment capacity item not found")

    prev = f"{row.equipment_name}: max={row.max_count}, used={row.used_count}, place={row.location_place or '—'}, {row.condition_type}"
    if payload.equipment_name is not None:
        row.equipment_name = payload.equipment_name.strip()
    if payload.category is not None:
        row.category = payload.category.strip()
    if payload.max_count is not None:
        row.max_count = payload.max_count
    if payload.used_count is not None:
        row.used_count = payload.used_count
    if payload.location_place is not None:
        row.location_place = payload.location_place.strip() or None
    if payload.condition_type is not None:
        row.condition_type = payload.condition_type.strip()
    if payload.notes is not None:
        row.notes = payload.notes.strip() or None
    row.updated_by_id = current_user.id
    row.updated_at = datetime.utcnow()

    db.add(LabCapacityHistory(
        lab_id=lab.id,
        capacity_kind="EQUIPMENT_ITEM",
        action="EQUIPMENT_ITEM_UPDATED",
        previous_value=prev,
        new_value=f"{row.equipment_name}: max={row.max_count}, used={row.used_count}, place={row.location_place or '—'}, {row.condition_type}",
        changed_by_id=current_user.id,
        result="Success",
    ))
    log_audit(db, "EQUIPMENT_TRACKER_UPDATED", "LabEquipmentItemCapacity", str(row.id), current_user, details=f"{prev} -> max={row.max_count}, used={row.used_count}", lab_name=lab.name)
    db.commit()
    db.refresh(row)
    return _format_tracker_item(row, lab)


@router.delete("/{lab_id}/equipment-tracker/{item_id}")
def delete_lab_equipment_tracker_item(
    lab_id: int,
    item_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([UserRole.ADMIN, UserRole.SERVER, UserRole.LAB_INSTRUCTOR])),
):
    lab = db.query(Laboratory).filter(Laboratory.id == lab_id, Laboratory.is_active == True).first()
    if not lab:
        raise HTTPException(status_code=404, detail="Laboratory not found")
    if not verify_lab_access(current_user, lab.id, db):
        raise HTTPException(status_code=403, detail="Access denied: You are not assigned to this laboratory")
    row = db.query(LabEquipmentItemCapacity).filter(LabEquipmentItemCapacity.id == item_id, LabEquipmentItemCapacity.lab_id == lab.id).first()
    if not row:
        raise HTTPException(status_code=404, detail="Equipment capacity item not found")
    name = row.equipment_name
    db.delete(row)
    db.add(LabCapacityHistory(
        lab_id=lab.id,
        capacity_kind="EQUIPMENT_ITEM",
        action="EQUIPMENT_ITEM_DELETED",
        previous_value=name,
        changed_by_id=current_user.id,
        result="Success",
    ))
    db.commit()
    return {"deleted": True, "equipment_name": name}
