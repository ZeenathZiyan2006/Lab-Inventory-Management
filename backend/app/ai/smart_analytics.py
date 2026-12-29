"""
AI Classification, Lifespan/Failure Analytics, Plain-English Reporting, Repair-vs-Replace Advisor,
and Verifiable Online Price Lookup for SMVITM Smart Inventory Management System.
"""
import html
import json
import re
import urllib.parse
import urllib.request
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from app.models.models import (
    Asset,
    AssetStatus,
    BulkInventory,
    Department,
    EWasteItem,
    FaultReport,
    Laboratory,
    Notification,
    OnlinePriceCheck,
    RepairJob,
    User,
    UserRole,
)
from app.services.notification_service import create_notification

STANDARD_CATEGORIES = [
    "IT and Computing Assets",
    "Furniture and Fixtures",
    "Electrical and Electronic Assets",
    "Laboratory Equipment",
    "Consumables and Supplies",
    "Maintenance and Utility Items",
]

STANDARD_TRACKING_TYPES = [
    "Individual Asset",
    "Bulk Item",
    "Equipment",
    "Consumable",
]

STANDARD_CONDITIONS = [
    "Working",
    "Damaged",
    "Under Repair",
    "Needs Maintenance",
    "Disposed",
]


def _infer_room_type(lab_name: str, lab_code: str, stored_room_type: Optional[str] = None) -> str:
    if stored_room_type in ("Lab", "Classroom", "Facility"):
        return stored_room_type
    combined = f"{lab_name or ''} {lab_code or ''}".lower()
    if any(k in combined for k in ["classroom", "cls", "lecture", "seminar", "smart class"]):
        return "Classroom"
    if any(k in combined for k in ["cabin", "fac", "office", "staff room"]):
        return "Facility"
    return "Lab"


def classify_inventory_item(
    item_name: str,
    description: Optional[str] = None,
    location_name: Optional[str] = None,
    quantity: int = 1,
) -> Dict[str, Any]:
    """
    Classifies an inventory item into standard academic categories, tracking type,
    location classification (Lab vs Classroom), and optional Computer Set role.
    """
    text = f"{item_name or ''} {description or ''}".lower().strip()
    loc_text = (location_name or "").lower()

    if any(k in loc_text for k in ["classroom", "cls", "lecture", "hall", "smart class"]):
        suggested_location_type = "Classroom"
    elif any(k in loc_text for k in ["cabin", "office", "facility", "staff"]):
        suggested_location_type = "Facility"
    else:
        suggested_location_type = "Lab"

    computer_set_role = None
    if any(k in text for k in ["computer set", "desktop set", "full pc set", "workstation set"]):
        computer_set_role = "Computer Set"
    elif any(k in text for k in ["cpu", "system unit", "desktop tower", "pc-", "workstation"]):
        computer_set_role = "PC/CPU"
    elif any(k in text for k in ["monitor", "display", "lcd", "led screen"]):
        computer_set_role = "Monitor"
    elif any(k in text for k in ["keyboard"]):
        computer_set_role = "Keyboard"
    elif any(k in text for k in ["mouse"]):
        computer_set_role = "Mouse"
    elif any(k in text for k in ["power cable", "vga cable", "hdmi cable", "patch cord"]):
        computer_set_role = "Power Cable"

    # Determine Category + Tracking Type via domain rules
    if any(k in text for k in [
        "wire", "jumper", "resistor", "capacitor", "screw", "nut", "bolt",
        "stationery", "paper", "marker", "pen", "toner", "cartridge", "cable tie"
    ]):
        category = "Consumables and Supplies"
        tracking_type = "Consumable" if any(k in text for k in ["stationery", "paper", "marker", "pen", "toner", "wire", "resistor"]) else "Bulk Item"
        reason = "Detected consumable or small multi-quantity supply keywords best tracked by stock quantity."
    elif any(k in text for k in [
        "screwdriver", "pliers", "wrench", "cleaning", "blower", "brush",
        "wipe", "thermal paste", "mop", "broom", "toolkit", "utility"
    ]):
        category = "Maintenance and Utility Items"
        tracking_type = "Bulk Item" if quantity > 1 else "Equipment"
        reason = "Detected repair tool or facility maintenance utility item."
    elif any(k in text for k in [
        "chair", "table", "desk", "cupboard", "almirah", "cabinet",
        "stool", "rack", "podium", "bench", "whiteboard", "shelf"
    ]):
        category = "Furniture and Fixtures"
        tracking_type = "Individual Asset"
        reason = "Detected physical classroom/lab furniture asset requiring a unique institutional tag."
    elif any(k in text for k in [
        "arduino", "esp32", "esp8266", "raspberry", "sensor", "oscilloscope",
        "multimeter", "soldering", "microcontroller", "trainer kit", "breadboard",
        "function generator", "spectrometer", "ultrasonic", "servo"
    ]):
        category = "Laboratory Equipment"
        tracking_type = "Bulk Item" if quantity > 5 and any(k in text for k in ["sensor", "breadboard", "esp", "arduino"]) else "Equipment"
        reason = "Detected specialized laboratory electronics or testing instrumentation."
    elif any(k in text for k in [
        "fan", "light", "tube", "bulb", "led panel", "ac", "air conditioner",
        "ups", "inverter", "battery", "switchboard", "mcb", "stabilizer", "electrical"
    ]):
        category = "Electrical and Electronic Assets"
        tracking_type = "Individual Asset"
        reason = "Detected electrical power, cooling, or lighting infrastructure asset."
    elif any(k in text for k in [
        "pc", "cpu", "computer", "laptop", "monitor", "keyboard", "mouse",
        "server", "router", "switch", "printer", "projector", "webcam",
        "ram", "ssd", "gpu", "motherboard", "scanner", "mac"
    ]):
        category = "IT and Computing Assets"
        tracking_type = "Bulk Item" if quantity > 3 and any(k in text for k in ["mouse", "keyboard", "cable"]) else "Individual Asset"
        reason = "Detected IT computing workstation, peripheral, or networking hardware."
    else:
        category = "Laboratory Equipment"
        tracking_type = "Bulk Item" if quantity > 1 else "Individual Asset"
        reason = "Defaulted to general Laboratory Equipment classification; administrator may refine."

    return {
        "item_name": item_name,
        "suggested_category": category,
        "suggested_tracking_type": tracking_type,
        "suggested_location_type": suggested_location_type,
        "suggested_computer_set_role": computer_set_role,
        "confidence": 0.91 if category != "Laboratory Equipment" or any(k in text for k in ["arduino", "sensor", "esp"]) else 0.72,
        "explanation": reason,
        "standard_categories": STANDARD_CATEGORIES,
        "standard_tracking_types": STANDARD_TRACKING_TYPES,
        "standard_conditions": STANDARD_CONDITIONS,
    }


def _normalize_condition_bucket(status_val: Optional[str], condition_val: Optional[str], is_active: bool) -> str:
    c = (condition_val or "").strip().lower()
    s = (status_val or "").strip().lower()
    if not is_active or s == "retired" or c in ("disposed", "e-waste", "condemned", "recommended for e-waste"):
        return "Disposed"
    if "maintenance" in c:
        return "Needs Maintenance"
    if s in ("under repair",) or "under repair" in c or "under maintenance" in c:
        return "Under Repair"
    if s in ("damaged", "fault reported", "missing", "replacement requested") or c in ("damaged", "not working", "repair required", "beyond repair"):
        return "Damaged"
    return "Working"


def generate_plain_english_inventory_report(db: Session, user: User) -> Dict[str, Any]:
    """Builds a comprehensive, plain-English inventory summary across Labs, Classrooms, Departments & Categories."""
    if user.role in [UserRole.ADMIN, UserRole.SERVER, UserRole.HOD, UserRole.PRINCIPAL, UserRole.TECHNICIAN]:
        labs = db.query(Laboratory).filter(Laboratory.is_active == True).all()
    else:
        labs = [l for l in user.assigned_labs if l.is_active]

    lab_ids = [l.id for l in labs]
    lab_map = {l.id: l for l in labs}
    dept_map = {d.id: d.name for d in db.query(Department).all()}

    assets = db.query(Asset).filter(Asset.lab_id.in_(lab_ids)).all() if lab_ids else []
    bulks = db.query(BulkInventory).filter(BulkInventory.lab_id.in_(lab_ids)).all() if lab_ids else []

    totals = {"total": 0, "Working": 0, "Damaged": 0, "Under Repair": 0, "Needs Maintenance": 0, "Disposed": 0}
    by_location_type: Dict[str, Dict[str, Any]] = {
        "Lab": {"location_type": "Lab", "total": 0, "working": 0, "damaged": 0, "under_repair": 0, "needs_maintenance": 0, "disposed": 0},
        "Classroom": {"location_type": "Classroom", "total": 0, "working": 0, "damaged": 0, "under_repair": 0, "needs_maintenance": 0, "disposed": 0},
        "Facility": {"location_type": "Facility", "total": 0, "working": 0, "damaged": 0, "under_repair": 0, "needs_maintenance": 0, "disposed": 0},
    }
    by_lab: Dict[int, Dict[str, Any]] = {}
    for l in labs:
        rt = _infer_room_type(l.name, l.code, getattr(l, "room_type", None))
        by_lab[l.id] = {
            "lab_id": l.id,
            "name": l.name,
            "code": l.code,
            "room_type": rt,
            "department_name": dept_map.get(l.department_id, "AI & Data Science"),
            "total": 0, "working": 0, "damaged": 0, "under_repair": 0, "needs_maintenance": 0, "disposed": 0,
            "sample_asset_ids": [],
        }

    by_dept: Dict[str, Dict[str, int]] = {}
    by_category: Dict[str, Dict[str, int]] = {}

    for a in assets:
        bucket = _normalize_condition_bucket(a.status.value if hasattr(a.status, "value") else str(a.status), a.condition, a.is_active)
        totals["total"] += 1
        totals[bucket] += 1

        lab_obj = lab_map.get(a.lab_id)
        rt = _infer_room_type(lab_obj.name if lab_obj else "", lab_obj.code if lab_obj else "", getattr(lab_obj, "room_type", None) if lab_obj else None)
        b_key = bucket.lower().replace(" ", "_")
        by_location_type[rt]["total"] += 1
        by_location_type[rt][b_key] += 1

        if a.lab_id in by_lab:
            by_lab[a.lab_id]["total"] += 1
            by_lab[a.lab_id][b_key] += 1
            if len(by_lab[a.lab_id]["sample_asset_ids"]) < 5:
                by_lab[a.lab_id]["sample_asset_ids"].append({"asset_id": a.asset_id, "name": a.name, "qr_code": a.qr_code})

        dname = dept_map.get(a.department_id, "AI & Data Science")
        by_dept.setdefault(dname, {"total": 0, "working": 0, "damaged": 0, "under_repair": 0, "needs_maintenance": 0, "disposed": 0})
        by_dept[dname]["total"] += 1
        by_dept[dname][b_key] += 1

        cname = a.category or "General"
        by_category.setdefault(cname, {"total": 0, "working": 0, "damaged": 0, "under_repair": 0, "needs_maintenance": 0, "disposed": 0})
        by_category[cname]["total"] += 1
        by_category[cname][b_key] += 1

    for b in bulks:
        w = b.working_quantity or 0
        d = (b.damaged_quantity or 0) + (b.missing_quantity or 0)
        r = b.under_repair_quantity or 0
        t = b.total_quantity or (w + d + r)
        totals["total"] += t
        totals["Working"] += w
        totals["Damaged"] += d
        totals["Under Repair"] += r

        lab_obj = lab_map.get(b.lab_id)
        rt = _infer_room_type(lab_obj.name if lab_obj else "", lab_obj.code if lab_obj else "", getattr(lab_obj, "room_type", None) if lab_obj else None)
        by_location_type[rt]["total"] += t
        by_location_type[rt]["working"] += w
        by_location_type[rt]["damaged"] += d
        by_location_type[rt]["under_repair"] += r

        if b.lab_id in by_lab:
            by_lab[b.lab_id]["total"] += t
            by_lab[b.lab_id]["working"] += w
            by_lab[b.lab_id]["damaged"] += d
            by_lab[b.lab_id]["under_repair"] += r

        dname = dept_map.get(b.department_id, "AI & Data Science")
        by_dept.setdefault(dname, {"total": 0, "working": 0, "damaged": 0, "under_repair": 0, "needs_maintenance": 0, "disposed": 0})
        by_dept[dname]["total"] += t
        by_dept[dname]["working"] += w
        by_dept[dname]["damaged"] += d
        by_dept[dname]["under_repair"] += r

        cname = b.category or "Consumables and Supplies"
        by_category.setdefault(cname, {"total": 0, "working": 0, "damaged": 0, "under_repair": 0, "needs_maintenance": 0, "disposed": 0})
        by_category[cname]["total"] += t
        by_category[cname]["working"] += w
        by_category[cname]["damaged"] += d
        by_category[cname]["under_repair"] += r

    lab_rows = [r for r in by_lab.values() if r["room_type"] == "Lab"]
    classroom_rows = [r for r in by_lab.values() if r["room_type"] == "Classroom"]
    facility_rows = [r for r in by_lab.values() if r["room_type"] == "Facility"]

    work_pct = round((totals["Working"] / totals["total"]) * 100, 1) if totals["total"] else 0.0
    narrative = (
        f"Across your authorized scope, there are {totals['total']} total inventory units "
        f"({len(assets)} uniquely QR-tagged assets and {sum(b.total_quantity or 0 for b in bulks)} bulk stock units). "
        f"Currently {totals['Working']} units ({work_pct}%) are in Working condition, "
        f"{totals['Damaged']} are Damaged, {totals['Under Repair']} are Under Repair, "
        f"{totals['Needs Maintenance']} Need Maintenance, and {totals['Disposed']} are Disposed / E-Waste. "
        f"Laboratories hold {by_location_type['Lab']['total']} items, Classrooms hold {by_location_type['Classroom']['total']} items, "
        f"and Department Facilities hold {by_location_type['Facility']['total']} items."
    )

    return {
        "generated_at": datetime.utcnow().isoformat(),
        "generated_for_role": user.role.value,
        "plain_english_summary": narrative,
        "totals": totals,
        "location_type_summary": list(by_location_type.values()),
        "labs_inventory": lab_rows,
        "classrooms_inventory": classroom_rows,
        "facilities_inventory": facility_rows,
        "department_breakdown": [{"department": k, **v} for k, v in by_dept.items()],
        "category_breakdown": [{"category": k, **v} for k, v in sorted(by_category.items())],
    }


def analyze_equipment_failures(db: Session, user: User) -> Dict[str, Any]:
    """Identifies frequently damaged equipment, repeat failures, cumulative repair costs, and lifespan risk."""
    if user.role in [UserRole.ADMIN, UserRole.SERVER, UserRole.HOD, UserRole.PRINCIPAL, UserRole.TECHNICIAN]:
        lab_ids = [l.id for l in db.query(Laboratory).filter(Laboratory.is_active == True).all()]
    else:
        lab_ids = [l.id for l in user.assigned_labs if l.is_active]

    assets = db.query(Asset).filter(Asset.lab_id.in_(lab_ids)).all() if lab_ids else []
    faults = db.query(FaultReport).filter(FaultReport.lab_id.in_(lab_ids)).all() if lab_ids else []

    faults_by_asset: Dict[int, List[FaultReport]] = {}
    for f in faults:
        if f.asset_id:
            faults_by_asset.setdefault(f.asset_id, []).append(f)

    now = datetime.utcnow()
    asset_insights = []
    category_freq: Dict[str, Dict[str, Any]] = {}

    for a in assets:
        afaults = faults_by_asset.get(a.id, [])
        repair_count = len(afaults)
        defect_cnt = max(a.defect_count or 0, repair_count)
        total_repair_spend = 0.0
        for f in afaults:
            if f.repair_job and f.repair_job.repair_cost:
                total_repair_spend += float(f.repair_job.repair_cost)
            elif f.estimated_repair_cost:
                total_repair_spend += float(f.estimated_repair_cost)

        age_years = round((now - a.purchase_date).days / 365.25, 2) if a.purchase_date else None
        lifespan = getattr(a, "expected_lifespan_years", None)
        remaining_lifespan = round(lifespan - age_years, 2) if (lifespan is not None and age_years is not None) else None

        warranty_status = "Not Recorded"
        if a.warranty_expiry:
            warranty_status = "Active" if a.warranty_expiry >= now else "Expired"

        cat_key = a.category or "General"
        category_freq.setdefault(cat_key, {"category": cat_key, "total_faults": 0, "repeat_failure_assets": 0, "total_repair_cost": 0.0})
        category_freq[cat_key]["total_faults"] += defect_cnt
        category_freq[cat_key]["total_repair_cost"] = round(category_freq[cat_key]["total_repair_cost"] + total_repair_spend, 2)
        if defect_cnt >= 2:
            category_freq[cat_key]["repeat_failure_assets"] += 1

        if defect_cnt > 0 or total_repair_spend > 0 or (remaining_lifespan is not None and remaining_lifespan <= 1.0):
            risk_level = "Critical (E-Waste / Replace)" if defect_cnt >= 3 else (
                "High (Repeated Failure)" if defect_cnt >= 2 else (
                    "Moderate (Inspection Advised)" if remaining_lifespan is not None and remaining_lifespan <= 1.0 else "Low"
                )
            )
            advice = (
                f"{a.name} ({a.asset_id}) has {defect_cnt} recorded defect(s) and ₹{total_repair_spend:,.0f} in repair expenses. "
                + ("Recommended for replacement/e-waste review." if defect_cnt >= 3 else
                   "Repeated failures detected; evaluate Repair vs Replace before spending further." if defect_cnt == 2 else
                   "Monitor during scheduled lab maintenance.")
            )
            asset_insights.append({
                "id": a.id,
                "asset_id": a.asset_id,
                "name": a.name,
                "category": a.category,
                "lab_name": a.laboratory.name if a.laboratory else f"Lab {a.lab_id}",
                "defect_count": defect_cnt,
                "repair_count": repair_count,
                "previous_repair_expenses": round(total_repair_spend, 2),
                "purchase_cost": a.purchase_cost,
                "age_years": age_years,
                "expected_lifespan_years": lifespan,
                "remaining_lifespan_years": remaining_lifespan,
                "warranty_status": warranty_status,
                "risk_level": risk_level,
                "ai_recommendation": advice,
            })

    asset_insights.sort(key=lambda x: (x["defect_count"], x["previous_repair_expenses"]), reverse=True)
    repeat_assets = [x for x in asset_insights if x["defect_count"] >= 2]

    summary_text = (
        f"Failure analysis scanned {len(assets)} assets and {len(faults)} fault reports. "
        f"Identified {len(repeat_assets)} equipment item(s) with repeated failures (2+ defects). "
        + (f"Highest failure category: {max(category_freq.values(), key=lambda c: c['total_faults'])['category']}." if category_freq else "")
    )

    return {
        "generated_at": now.isoformat(),
        "plain_english_summary": summary_text,
        "frequent_failure_assets": asset_insights[:25],
        "repeat_failure_count": len(repeat_assets),
        "category_breakdown": sorted(category_freq.values(), key=lambda c: c["total_faults"], reverse=True),
    }


def analyze_repair_vs_replace(db: Session, payload: Dict[str, Any]) -> Dict[str, Any]:
    """Computes explainable AI Repair-vs-Replace recommendation grounded in actual age, expenses & warranty."""
    asset = None
    if payload.get("asset_id"):
        asset = db.query(Asset).filter(Asset.id == payload["asset_id"]).first()

    now = datetime.utcnow()
    prev_expenses = payload.get("previous_repair_expenses")
    age_years = payload.get("age_years")
    lifespan = payload.get("expected_lifespan_years")
    warranty_active = payload.get("warranty_active")
    recurring_faults = payload.get("recurring_faults_count")
    item_name = payload.get("item_name") or (asset.name if asset else "Equipment Item")

    if asset:
        faults = db.query(FaultReport).filter(FaultReport.asset_id == asset.id).all()
        if prev_expenses is None:
            prev_expenses = sum(
                float(f.repair_job.repair_cost) if (f.repair_job and f.repair_job.repair_cost) else float(f.estimated_repair_cost or 0)
                for f in faults
            )
        if recurring_faults is None:
            recurring_faults = max(asset.defect_count or 0, len(faults))
        if age_years is None and asset.purchase_date:
            age_years = round((now - asset.purchase_date).days / 365.25, 2)
        if lifespan is None:
            lifespan = getattr(asset, "expected_lifespan_years", None)
        if warranty_active is None and asset.warranty_expiry:
            warranty_active = asset.warranty_expiry >= now

    prev_expenses = float(prev_expenses or 0.0)
    repair_cost = float(payload.get("estimated_repair_cost") or 0.0)
    new_cost = float(payload.get("new_equipment_cost") or 0.0)
    recurring_faults = int(recurring_faults or 0)
    remaining_life = round(float(lifespan) - float(age_years), 2) if (lifespan is not None and age_years is not None) else None

    cumulative_repair = repair_cost + prev_expenses
    repair_ratio = (repair_cost / new_cost) if new_cost > 0 else 0.0
    cum_ratio = (cumulative_repair / new_cost) if new_cost > 0 else 0.0

    reasons: List[str] = []
    if warranty_active:
        recommendation = "Warranty Repair"
        reasons.append("The equipment is currently covered under active OEM warranty, minimizing out-of-pocket repair expenditure.")
    elif recurring_faults >= 3:
        recommendation = "Replace"
        reasons.append(f"Item has suffered {recurring_faults} defects (meets 3-strike institutional replacement threshold).")
    elif new_cost > 0 and cum_ratio >= 0.65:
        recommendation = "Replace"
        reasons.append(f"Cumulative repair cost (₹{cumulative_repair:,.0f}) exceeds 65% of a new unit's cost (₹{new_cost:,.0f}).")
    elif remaining_life is not None and remaining_life < 1.0:
        recommendation = "Replace"
        reasons.append(f"Remaining expected lifespan is only {max(0.0, remaining_life):.1f} year(s), making new procurement more economical.")
    elif new_cost > 0 and repair_ratio <= 0.55 and recurring_faults <= 1:
        recommendation = "Repair"
        reasons.append(
            f"Repair cost (₹{repair_cost:,.0f}) is {round(repair_ratio * 100, 1)}% of new replacement cost (₹{new_cost:,.0f}), "
            f"and there are no chronic recurring faults."
        )
    else:
        recommendation = "Replace" if (new_cost > 0 and repair_cost > new_cost * 0.6) else "Repair"
        reasons.append(
            f"Estimated repair cost is ₹{repair_cost:,.0f} vs new unit cost ₹{new_cost:,.0f} with {recurring_faults} prior defect(s)."
        )

    if remaining_life is not None:
        reasons.append(f"Estimated remaining lifespan: {max(0.0, remaining_life):.1f} year(s).")
    if prev_expenses > 0:
        reasons.append(f"Historical repair expenses on record: ₹{prev_expenses:,.0f}.")

    return {
        "item_name": item_name,
        "asset_id": asset.asset_id if asset else None,
        "estimated_repair_cost": round(repair_cost, 2),
        "previous_repair_expenses": round(prev_expenses, 2),
        "cumulative_repair_cost": round(cumulative_repair, 2),
        "new_equipment_cost": round(new_cost, 2),
        "cost_savings_if_repaired": round(new_cost - repair_cost, 2) if new_cost > 0 else None,
        "age_years": age_years,
        "expected_lifespan_years": lifespan,
        "remaining_lifespan_years": remaining_life,
        "warranty_active": warranty_active,
        "recurring_faults_count": recurring_faults,
        "recommendation": recommendation,
        "explanation": " ".join(reasons) + " Final decision remains with authorized HOD / Principal / Store In-charge.",
    }


def analyze_warranty_and_lifespan_health(db: Session, user: User, trigger_reminders: bool = False) -> Dict[str, Any]:
    """Identifies expiring warranties and equipment nearing end-of-lifespan; optionally dispatches reminders."""
    if user.role in [UserRole.ADMIN, UserRole.SERVER, UserRole.HOD, UserRole.PRINCIPAL, UserRole.TECHNICIAN]:
        labs = db.query(Laboratory).filter(Laboratory.is_active == True).all()
    else:
        labs = [l for l in user.assigned_labs if l.is_active]

    lab_ids = [l.id for l in labs]
    assets = db.query(Asset).filter(Asset.lab_id.in_(lab_ids), Asset.is_active == True).all() if lab_ids else []
    now = datetime.utcnow()

    expiring_warranties = []
    lifespan_alerts = []
    reminders_sent = 0

    for a in assets:
        rem_days = (a.warranty_expiry - now).days if a.warranty_expiry else None
        if rem_days is not None and 0 <= rem_days <= 30:
            expiring_warranties.append({
                "id": a.id,
                "asset_id": a.asset_id,
                "name": a.name,
                "lab_name": a.laboratory.name if a.laboratory else f"Lab {a.lab_id}",
                "warranty_expiry": a.warranty_expiry.strftime("%Y-%m-%d"),
                "days_remaining": rem_days,
                "suggestion": f"Warranty expires in {rem_days} day(s). Perform preventive inspection now so OEM claims remain eligible.",
            })
            if trigger_reminders:
                title = f"Warranty Expiry Reminder: {a.asset_id} ({rem_days}d left)"
                already = db.query(Notification).filter(Notification.title == title, Notification.created_at >= now - timedelta(days=3)).first()
                if not already:
                    for target_role in [UserRole.SERVER, UserRole.LAB_INSTRUCTOR]:
                        create_notification(
                            db,
                            title=title,
                            message=f"{a.name} ({a.asset_id}) warranty expires on {a.warranty_expiry.strftime('%Y-%m-%d')}. Schedule inspection before coverage ends.",
                            role=target_role,
                            link="/lifecycle",
                        )
                    reminders_sent += 1

        if a.purchase_date and getattr(a, "expected_lifespan_years", None):
            age_yrs = (now - a.purchase_date).days / 365.25
            exp_yrs = float(a.expected_lifespan_years)
            pct = (age_yrs / exp_yrs) * 100.0 if exp_yrs > 0 else 0.0
            if pct >= 80.0:
                advisory = "Replacement Planning Recommended" if pct >= 95.0 or (a.defect_count or 0) >= 2 else "Preventive Maintenance Inspection Required"
                lifespan_alerts.append({
                    "id": a.id,
                    "asset_id": a.asset_id,
                    "name": a.name,
                    "lab_name": a.laboratory.name if a.laboratory else f"Lab {a.lab_id}",
                    "age_years": round(age_yrs, 2),
                    "expected_lifespan_years": exp_yrs,
                    "lifespan_used_percent": round(pct, 1),
                    "defect_count": a.defect_count or 0,
                    "ai_suggestion": advisory,
                })
                if trigger_reminders:
                    title = f"Lifespan & Maintenance Advisory: {a.asset_id}"
                    already = db.query(Notification).filter(Notification.title == title, Notification.created_at >= now - timedelta(days=7)).first()
                    if not already:
                        for target_role in [UserRole.HOD, UserRole.SERVER]:
                            create_notification(
                                db,
                                title=title,
                                message=f"{a.name} ({a.asset_id}) has reached {round(pct, 1)}% of its {exp_yrs}-year expected lifespan ({advisory}).",
                                role=target_role,
                                link="/lifecycle",
                            )
                        reminders_sent += 1

    return {
        "checked_at": now.isoformat(),
        "expiring_warranties_count": len(expiring_warranties),
        "expiring_warranties": expiring_warranties,
        "end_of_lifespan_count": len(lifespan_alerts),
        "end_of_lifespan_alerts": lifespan_alerts,
        "reminders_dispatched": reminders_sent,
    }


def _extract_price_from_html(body: str) -> Optional[float]:
    """Extracts a real INR product price from JSON-LD, meta tags, or visible ₹/Rs. patterns. Never invents values."""
    # 1. JSON-LD "price": "12999" or 12999
    for pat in (
        r'"price"\s*:\s*"?([0-9][0-9,]*(?:\.[0-9]{1,2})?)"?',
        r'property=["\']product:price:amount["\'][^>]*content=["\']([0-9][0-9,]*(?:\.[0-9]{1,2})?)["\']',
        r'itemprop=["\']price["\'][^>]*content=["\']([0-9][0-9,]*(?:\.[0-9]{1,2})?)["\']',
        r'(?:₹|Rs\.?|INR)\s*([0-9][0-9,]{2,}(?:\.[0-9]{1,2})?)',
    ):
        matches = re.findall(pat, body, re.IGNORECASE)
        for m in matches:
            try:
                val = float(m.replace(",", ""))
                if 50 <= val <= 5000000:
                    return val
            except Exception:
                continue
    return None


def fetch_price_from_listing_url(db: Session, product_url: str, user: User) -> Dict[str, Any]:
    """
    Attempts to fetch the live verified INR price directly from a single Amazon India / Flipkart product URL.
    Never invents fake prices: returns status='blocked' if offline or protected by bot/CAPTCHA checks.
    """
    url = (product_url or "").strip()
    low = url.lower()
    if not (url.startswith("https://") or url.startswith("http://")):
        return {"status": "invalid", "price_inr": None, "is_live_verified": False, "message": "Invalid product URL."}
    if "amazon.in" not in low and "flipkart.com" not in low:
        return {"status": "unsupported", "price_inr": None, "is_live_verified": False, "message": "Only Amazon India & Flipkart URLs are supported."}

    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
            "Accept-Language": "en-IN,en;q=0.9",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=7) as resp:
            body = resp.read().decode("utf-8", errors="ignore")
        low_body = body.lower()
        if any(tok in low_body for tok in ("captcha", "enter the characters you see below", "verify you are human")):
            return {
                "status": "blocked",
                "price_inr": None,
                "is_live_verified": False,
                "product_url": url,
                "message": "Platform requires human verification (CAPTCHA). Open the link directly to view the price.",
            }
        parsed = _extract_price_from_html(body)
        if parsed is None:
            return {
                "status": "not_found",
                "price_inr": None,
                "is_live_verified": False,
                "product_url": url,
                "message": "Price could not be parsed automatically from the page. Open the link directly to check.",
            }
        rec = db.query(OnlinePriceCheck).filter(OnlinePriceCheck.product_url == url).order_by(OnlinePriceCheck.checked_at.desc()).first()
        if rec:
            rec.price_inr = parsed
            rec.is_live_verified = True
            rec.checked_at = datetime.utcnow()
            db.commit()
        return {
            "status": "ok",
            "price_inr": parsed,
            "is_live_verified": True,
            "product_url": url,
            "message": f"Verified price fetched: ₹{parsed:,.0f}",
        }
    except Exception:
        return {
            "status": "blocked",
            "price_inr": None,
            "is_live_verified": False,
            "product_url": url,
            "message": "Could not reach platform page automatically (offline or bot protection). Open the link to view the price.",
        }


def _fetch_live_web_listings(query: str) -> List[Dict[str, Any]]:
    """
    Attempts live public DuckDuckGo HTML search to discover verifiable Amazon India / Flipkart product pages and real ₹ prices.
    Strictly parses actual returned snippets/prices; NEVER invents prices or listings.
    """
    encoded = urllib.parse.quote_plus(f"{query} price INR site:amazon.in OR site:flipkart.com")
    url = f"https://html.duckduckgo.com/html/?q={encoded}"
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124.0 Safari/537.36"},
    )
    results: List[Dict[str, Any]] = []
    try:
        with urllib.request.urlopen(req, timeout=6) as resp:
            body = resp.read().decode("utf-8", errors="ignore")
        # Extract result links and snippets safely
        blocks = re.findall(r'<a[^>]*class="result__a"[^>]*href="([^"]+)"[^>]*>(.*?)</a>(.*?)(?=<div class="result|$)', body, re.DOTALL | re.IGNORECASE)
        for href, raw_title, tail in blocks[:8]:
            clean_title = re.sub(r"<[^>]+>", "", html.unescape(raw_title)).strip()
            clean_snippet = re.sub(r"<[^>]+>", " ", html.unescape(tail)).strip()
            clean_snippet = re.sub(r"\s+", " ", clean_snippet)[:240]

            actual_url = href
            if "uddg=" in href:
                parsed = urllib.parse.parse_qs(urllib.parse.urlparse(href).query)
                if "uddg" in parsed and parsed["uddg"]:
                    actual_url = parsed["uddg"][0]

            low_url = actual_url.lower()
            if "amazon.in" in low_url:
                source = "Amazon India"
            elif "flipkart.com" in low_url:
                source = "Flipkart"
            else:
                continue

            price_matches = re.findall(r"(?:₹|Rs\.?|INR)\s*([0-9][0-9,]*(?:\.[0-9]{1,2})?)", f"{clean_title} {clean_snippet}", re.IGNORECASE)
            parsed_price = None
            if price_matches:
                try:
                    val = float(price_matches[0].replace(",", ""))
                    if val >= 50:
                        parsed_price = val
                except Exception:
                    parsed_price = None

            mfg = clean_title.split()[0] if clean_title else "Check Listing"
            results.append({
                "product_name": clean_title[:180],
                "manufacturer": mfg,
                "source_platform": source,
                "price_inr": parsed_price,
                "product_url": actual_url[:480],
                "specs_summary": clean_snippet or "See product page for detailed specifications",
                "warranty_info": "Refer to vendor listing warranty terms",
                "is_live_verified": parsed_price is not None,
            })
    except Exception:
        return []
    return results


def compare_online_prices(
    db: Session,
    query_text: str,
    user: User,
    repair_cost_estimate: Optional[float] = None,
    asset_id: Optional[int] = None,
) -> Dict[str, Any]:
    """
    Searches verifiable online product listings (Amazon India, Flipkart) in INR and compares against repair cost.
    Never invents prices: if live price extraction fails (offline/anti-bot), provides verified direct search links cleanly.
    """
    q = (query_text or "").strip()
    now = datetime.utcnow()
    encoded_q = urllib.parse.quote_plus(q)

    live_results = _fetch_live_web_listings(q)
    saved_rows = []
    for item in live_results:
        rec = OnlinePriceCheck(
            search_query=q,
            product_name=item["product_name"],
            manufacturer=item["manufacturer"],
            source_platform=item["source_platform"],
            price_inr=item["price_inr"],
            currency="INR",
            product_url=item["product_url"],
            specs_summary=item["specs_summary"],
            warranty_info=item["warranty_info"],
            is_live_verified=item["is_live_verified"],
            linked_asset_id=asset_id,
            checked_by_id=user.id,
            checked_at=now,
        )
        db.add(rec)
        saved_rows.append(rec)

    if saved_rows:
        db.commit()

    priced_items = [r for r in live_results if r["price_inr"] is not None]
    cheapest = min(priced_items, key=lambda x: x["price_inr"]) if priced_items else None

    direct_search_links = [
        {"platform": "Amazon India", "search_url": f"https://www.amazon.in/s?k={encoded_q}"},
        {"platform": "Flipkart", "search_url": f"https://www.flipkart.com/search?q={encoded_q}"},
    ]

    comparison_note = None
    if cheapest and repair_cost_estimate is not None:
        diff = cheapest["price_inr"] - repair_cost_estimate
        if repair_cost_estimate > cheapest["price_inr"] * 0.7:
            comparison_note = (
                f"Cheapest verified online option is ₹{cheapest['price_inr']:,.0f} ({cheapest['source_platform']}). "
                f"Repair cost (₹{repair_cost_estimate:,.0f}) is over 70% of new purchase price — replacing may be advisable."
            )
        else:
            comparison_note = (
                f"Cheapest verified online option is ₹{cheapest['price_inr']:,.0f} ({cheapest['source_platform']}), "
                f"which is ₹{abs(diff):,.0f} {'more' if diff >= 0 else 'less'} than estimated repair (₹{repair_cost_estimate:,.0f})."
            )
    elif not priced_items:
        comparison_note = (
            "Live marketplace prices could not be parsed automatically right now (offline environment or marketplace bot protection). "
            "Use the verified direct search links or record an official vendor quotation — no fake prices were generated."
        )

    return {
        "query": q,
        "last_checked_at": now.isoformat(),
        "currency": "INR",
        "live_listings_count": len(live_results),
        "verified_priced_count": len(priced_items),
        "cheapest_option": cheapest,
        "listings": live_results,
        "direct_search_links": direct_search_links,
        "repair_cost_estimate": repair_cost_estimate,
        "comparison_summary": comparison_note,
    }
