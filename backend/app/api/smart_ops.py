"""
Smart Operations API (100% Additive, Safe, Zero Changes to Existing Tables).

Provides 4 high-value operational tools:
1. #34 Smart Equipment Reservation & Booking (with automatic conflict detection)
2. #23 Preventive Maintenance & Calibration Scheduler (auto-advancing due dates)
3. Physical QR Stock Audit Mode (scan items, detect missing/wrong-lab, export summary)
4. #19 Equipment Compatibility Checker (honest spec/type-based check)
"""
import uuid
from datetime import datetime, timedelta
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import desc
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.permissions import require_roles
from app.models.models import (
    Asset,
    AssetStatus,
    EquipmentReservation,
    Laboratory,
    MaintenanceSchedule,
    StockAuditScan,
    StockAuditSession,
    User,
    UserRole,
)

router = APIRouter(prefix="/smart-ops", tags=["Smart Operations"])

VIEW_ROLES = [UserRole.ADMIN, UserRole.SERVER, UserRole.LAB_INSTRUCTOR, UserRole.HOD, UserRole.PRINCIPAL]
MANAGE_ROLES = [UserRole.ADMIN, UserRole.SERVER, UserRole.LAB_INSTRUCTOR, UserRole.HOD]


# --- Inline Pydantic Schemas ---
class ReservationCreate(BaseModel):
    asset_id: int
    booking_date: str  # YYYY-MM-DD
    start_time: str  # HH:MM
    end_time: str  # HH:MM
    purpose: str


class MaintenanceCreate(BaseModel):
    lab_id: int
    asset_id: Optional[int] = None
    task_title: str
    task_category: str = "Preventive Service"
    frequency_days: int = Field(default=90, ge=1, le=1825)
    next_due_date: str  # YYYY-MM-DD
    assigned_to: Optional[str] = None
    notes: Optional[str] = None


class AuditStartRequest(BaseModel):
    lab_id: int
    title: str = "Semester Physical Stock Audit"


class AuditScanRequest(BaseModel):
    identifier: str  # Asset ID or QR code


class CompatibilityCheckRequest(BaseModel):
    target_asset_id: int
    candidate_part_name: str
    candidate_part_role: str  # RAM, Monitor, Keyboard, Mouse, Power Cable, CPU, Storage, Accessory
    candidate_specs: Optional[str] = ""


# ================= 1. RESERVATION & BOOKING =================
@router.get("/reservations")
def list_reservations(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(VIEW_ROLES)),
):
    rows = db.query(EquipmentReservation).order_by(desc(EquipmentReservation.booking_date), EquipmentReservation.start_time).limit(100).all()
    return [
        {
            "id": r.id,
            "asset_id": r.asset_id,
            "asset_code": r.asset.asset_id if r.asset else str(r.asset_id),
            "asset_name": r.asset.name if r.asset else "Unknown",
            "lab_name": r.laboratory.name if r.laboratory else f"Lab {r.lab_id}",
            "reserved_by_name": r.reserved_by.full_name if r.reserved_by else "Staff",
            "booking_date": r.booking_date,
            "start_time": r.start_time,
            "end_time": r.end_time,
            "purpose": r.purpose,
            "status": r.status,
        }
        for r in rows
    ]


@router.post("/reservations")
def create_reservation(
    payload: ReservationCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(VIEW_ROLES)),
):
    if payload.start_time >= payload.end_time:
        raise HTTPException(status_code=400, detail="End time must be after start time.")
    asset = db.query(Asset).filter(Asset.id == payload.asset_id, Asset.is_active == True).first()
    if not asset:
        raise HTTPException(status_code=404, detail="Equipment asset not found.")
    if asset.status == AssetStatus.RETIRED:
        raise HTTPException(status_code=400, detail="Retired equipment cannot be reserved.")

    # Conflict check for overlapping active reservations on same asset & date
    conflicts = db.query(EquipmentReservation).filter(
        EquipmentReservation.asset_id == asset.id,
        EquipmentReservation.booking_date == payload.booking_date.strip(),
        EquipmentReservation.status == "Confirmed",
    ).all()
    for c in conflicts:
        if payload.start_time < c.end_time and payload.end_time > c.start_time:
            raise HTTPException(
                status_code=409,
                detail=f"Booking conflict: {asset.asset_id} is already reserved on {payload.booking_date} from {c.start_time} to {c.end_time}.",
            )

    r = EquipmentReservation(
        asset_id=asset.id,
        lab_id=asset.lab_id,
        reserved_by_id=current_user.id,
        booking_date=payload.booking_date.strip(),
        start_time=payload.start_time.strip(),
        end_time=payload.end_time.strip(),
        purpose=payload.purpose.strip(),
        status="Confirmed",
    )
    db.add(r)
    db.commit()
    db.refresh(r)
    return {"id": r.id, "asset_code": asset.asset_id, "status": r.status}


@router.put("/reservations/{res_id}/status")
def update_reservation_status(
    res_id: int,
    new_status: str = Query(...),  # Returned or Cancelled
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(MANAGE_ROLES)),
):
    if new_status not in ("Returned", "Cancelled"):
        raise HTTPException(status_code=400, detail="Status must be 'Returned' or 'Cancelled'.")
    r = db.query(EquipmentReservation).filter(EquipmentReservation.id == res_id).first()
    if not r:
        raise HTTPException(status_code=404, detail="Reservation not found.")
    r.status = new_status
    db.commit()
    return {"id": r.id, "status": r.status}


# ================= 2. PREVENTIVE MAINTENANCE SCHEDULER =================
@router.get("/maintenance")
def list_maintenance_schedules(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(VIEW_ROLES)),
):
    today = datetime.utcnow().date().isoformat()
    soon = (datetime.utcnow().date() + timedelta(days=14)).isoformat()
    rows = db.query(MaintenanceSchedule).order_by(MaintenanceSchedule.next_due_date).all()
    return [
        {
            "id": m.id,
            "lab_id": m.lab_id,
            "lab_name": m.laboratory.name if m.laboratory else f"Lab {m.lab_id}",
            "asset_code": m.asset.asset_id if m.asset else None,
            "task_title": m.task_title,
            "task_category": m.task_category,
            "frequency_days": m.frequency_days,
            "next_due_date": m.next_due_date,
            "last_completed_at": m.last_completed_at.isoformat() if m.last_completed_at else None,
            "assigned_to": m.assigned_to,
            "notes": m.notes,
            "due_state": "Overdue" if m.next_due_date < today else ("Due Soon" if m.next_due_date <= soon else "Scheduled"),
        }
        for m in rows
    ]


@router.post("/maintenance")
def create_maintenance_schedule(
    payload: MaintenanceCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(MANAGE_ROLES)),
):
    lab = db.query(Laboratory).filter(Laboratory.id == payload.lab_id, Laboratory.is_active == True).first()
    if not lab:
        raise HTTPException(status_code=404, detail="Laboratory not found.")
    m = MaintenanceSchedule(
        lab_id=lab.id,
        asset_id=payload.asset_id,
        task_title=payload.task_title.strip(),
        task_category=payload.task_category.strip(),
        frequency_days=payload.frequency_days,
        next_due_date=payload.next_due_date.strip(),
        assigned_to=(payload.assigned_to or "").strip() or None,
        notes=(payload.notes or "").strip() or None,
        created_by_id=current_user.id,
    )
    db.add(m)
    db.commit()
    db.refresh(m)
    return {"id": m.id, "task_title": m.task_title, "next_due_date": m.next_due_date}


@router.post("/maintenance/{schedule_id}/complete")
def complete_maintenance_task(
    schedule_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(MANAGE_ROLES)),
):
    m = db.query(MaintenanceSchedule).filter(MaintenanceSchedule.id == schedule_id).first()
    if not m:
        raise HTTPException(status_code=404, detail="Schedule not found.")
    now = datetime.utcnow()
    m.last_completed_at = now
    next_dt = now.date() + timedelta(days=m.frequency_days or 90)
    m.next_due_date = next_dt.isoformat()
    db.commit()
    return {"id": m.id, "last_completed_at": now.isoformat(), "next_due_date": m.next_due_date}


@router.delete("/maintenance/{schedule_id}")
def delete_maintenance_task(
    schedule_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(MANAGE_ROLES)),
):
    m = db.query(MaintenanceSchedule).filter(MaintenanceSchedule.id == schedule_id).first()
    if not m:
        raise HTTPException(status_code=404, detail="Schedule not found.")
    db.delete(m)
    db.commit()
    return {"deleted": True}


# ================= 3. PHYSICAL QR STOCK AUDIT =================
@router.get("/audits")
def list_stock_audits(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(VIEW_ROLES)),
):
    sessions = db.query(StockAuditSession).order_by(desc(StockAuditSession.started_at)).limit(30).all()
    return [
        {
            "id": s.id,
            "audit_code": s.audit_code,
            "lab_id": s.lab_id,
            "lab_name": s.laboratory.name if s.laboratory else f"Lab {s.lab_id}",
            "title": s.title,
            "status": s.status,
            "expected_count": s.expected_count,
            "verified_count": s.verified_count,
            "missing_count": max(0, s.expected_count - s.verified_count),
            "started_at": s.started_at.isoformat() if s.started_at else None,
            "completed_at": s.completed_at.isoformat() if s.completed_at else None,
        }
        for s in sessions
    ]


@router.post("/audits/start")
def start_stock_audit(
    payload: AuditStartRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(MANAGE_ROLES)),
):
    lab = db.query(Laboratory).filter(Laboratory.id == payload.lab_id, Laboratory.is_active == True).first()
    if not lab:
        raise HTTPException(status_code=404, detail="Laboratory not found.")
    expected = db.query(Asset).filter(
        Asset.lab_id == lab.id,
        Asset.is_active == True,
        Asset.status != AssetStatus.RETIRED,
    ).count()
    code = f"AUD-{datetime.utcnow().strftime('%Y%m%d')}-{uuid.uuid4().hex[:4].upper()}"
    s = StockAuditSession(
        audit_code=code,
        lab_id=lab.id,
        title=payload.title.strip(),
        status="In Progress",
        started_by_id=current_user.id,
        expected_count=expected,
        verified_count=0,
    )
    db.add(s)
    db.commit()
    db.refresh(s)
    return {"id": s.id, "audit_code": s.audit_code, "expected_count": s.expected_count}


@router.post("/audits/{session_id}/scan")
def scan_asset_in_audit(
    session_id: int,
    payload: AuditScanRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(MANAGE_ROLES)),
):
    s = db.query(StockAuditSession).filter(StockAuditSession.id == session_id).first()
    if not s:
        raise HTTPException(status_code=404, detail="Audit session not found.")
    token = payload.identifier.strip()
    asset = db.query(Asset).filter((Asset.asset_id.ilike(token)) | (Asset.qr_code.ilike(token))).first()
    if not asset:
        raise HTTPException(status_code=404, detail=f"No asset found matching '{token}'.")

    existing = db.query(StockAuditScan).filter(StockAuditScan.session_id == s.id, StockAuditScan.asset_id == asset.id).first()
    if existing:
        return {"already_scanned": True, "asset_code": asset.asset_id, "scan_status": existing.scan_status}

    scan_status = "Verified" if asset.lab_id == s.lab_id else "Wrong Lab"
    db.add(StockAuditScan(
        session_id=s.id,
        asset_id=asset.id,
        asset_code=asset.asset_id,
        scan_status=scan_status,
        scanned_by_id=current_user.id,
    ))
    if scan_status == "Verified":
        s.verified_count = (s.verified_count or 0) + 1
    db.commit()
    return {"already_scanned": False, "asset_code": asset.asset_id, "asset_name": asset.name, "scan_status": scan_status, "verified_count": s.verified_count}


@router.get("/audits/{session_id}/report")
def get_audit_report(
    session_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(VIEW_ROLES)),
):
    s = db.query(StockAuditSession).filter(StockAuditSession.id == session_id).first()
    if not s:
        raise HTTPException(status_code=404, detail="Audit session not found.")
    scans = db.query(StockAuditScan).filter(StockAuditScan.session_id == s.id).all()
    scanned_ids = {sc.asset_id for sc in scans}
    lab_assets = db.query(Asset).filter(Asset.lab_id == s.lab_id, Asset.is_active == True, Asset.status != AssetStatus.RETIRED).all()
    missing = [
        {"asset_code": a.asset_id, "name": a.name, "location_in_lab": a.location_in_lab or "Not specified"}
        for a in lab_assets if a.id not in scanned_ids
    ]
    return {
        "audit_code": s.audit_code,
        "title": s.title,
        "lab_name": s.laboratory.name if s.laboratory else f"Lab {s.lab_id}",
        "status": s.status,
        "expected_count": len(lab_assets),
        "verified_count": sum(1 for sc in scans if sc.scan_status == "Verified"),
        "wrong_lab_count": sum(1 for sc in scans if sc.scan_status == "Wrong Lab"),
        "missing_count": len(missing),
        "scanned": [{"asset_code": sc.asset_code, "scan_status": sc.scan_status} for sc in scans],
        "missing": missing[:100],
    }


@router.post("/audits/{session_id}/complete")
def complete_stock_audit(
    session_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(MANAGE_ROLES)),
):
    s = db.query(StockAuditSession).filter(StockAuditSession.id == session_id).first()
    if not s:
        raise HTTPException(status_code=404, detail="Audit session not found.")
    s.status = "Completed"
    s.completed_at = datetime.utcnow()
    db.commit()
    return {"id": s.id, "status": s.status}


# ================= 4. EQUIPMENT COMPATIBILITY CHECKER =================
@router.post("/compatibility-check")
def check_equipment_compatibility(
    payload: CompatibilityCheckRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(VIEW_ROLES)),
):
    target = db.query(Asset).filter(Asset.id == payload.target_asset_id).first()
    if not target:
        raise HTTPException(status_code=404, detail="Target asset not found.")

    target_text = f"{target.name or ''} {target.brand or ''} {target.manufacturer or ''} {target.model or ''} {target.technical_specs or ''}".lower()
    cand_text = f"{payload.candidate_part_name or ''} {payload.candidate_specs or ''}".lower()
    role = (payload.candidate_part_role or "").lower()

    notes = []
    verdict = "Check Manually"

    if role in ("mouse", "keyboard"):
        if "usb" in cand_text or "wireless" in cand_text or "bluetooth" in cand_text:
            verdict = "Likely Compatible"
            notes.append(f"Standard {role.title()} interface detected; compatible with modern lab PCs.")
        else:
            notes.append("Confirm connector type (USB vs. PS/2) before installing.")
    elif role == "ram":
        t_gen = "ddr5" if "ddr5" in target_text else ("ddr4" if "ddr4" in target_text else ("ddr3" if "ddr3" in target_text else None))
        c_gen = "ddr5" if "ddr5" in cand_text else ("ddr4" if "ddr4" in cand_text else ("ddr3" if "ddr3" in cand_text else None))
        if t_gen and c_gen:
            if t_gen == c_gen:
                verdict = "Likely Compatible"
                notes.append(f"Both target and candidate specify {t_gen.upper()} memory.")
            else:
                verdict = "Mismatch Detected"
                notes.append(f"Target specifies {t_gen.upper()}, but candidate specifies {c_gen.upper()}.")
        else:
            notes.append("DDR generation is missing from recorded specs; verify motherboard slot before purchasing.")
    elif role == "monitor":
        shared = [p for p in ("hdmi", "vga", "displayport", "dp", "type-c") if p in target_text and p in cand_text]
        if shared:
            verdict = "Likely Compatible"
            notes.append(f"Shared display interface found: {', '.join(s.upper() for s in shared)}.")
        else:
            notes.append("Confirm available video port (HDMI/VGA/DisplayPort) on both PC and monitor.")
    else:
        notes.append("No automatic interface mismatch found in recorded specs; physically verify connector/voltage.")

    return {
        "target_asset_code": target.asset_id,
        "target_name": target.name,
        "candidate_part_name": payload.candidate_part_name,
        "candidate_part_role": payload.candidate_part_role,
        "verdict": verdict,
        "notes": notes,
        "disclaimer": "Compatibility check uses recorded text specs only; verify physical connector, wattage, and BIOS support before purchase.",
    }
