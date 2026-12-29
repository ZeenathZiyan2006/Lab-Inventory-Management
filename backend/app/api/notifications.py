import re
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List, Dict, Any, Optional
from app.core.config import settings
from app.core.database import get_db
from app.core.permissions import get_current_user
from app.models.models import Notification, User, UserRole
from app.schemas.schemas import NotificationResponse
from app.services.notification_service import get_dispatched_emails

router = APIRouter(prefix="/notifications", tags=["Notifications"])

REF_CODE_RE = re.compile(r"\b((?:EXT|INT|TRF|EXCH|PO|PR|FLT|EW)-[A-Z0-9-]+)\b", re.IGNORECASE)


def _extract_reference_code(title: str, message: str) -> Optional[str]:
    m = REF_CODE_RE.search(f"{title or ''} {message or ''}")
    return m.group(1).upper() if m else None


def _derive_category(title: str, link: str) -> str:
    low_t = (title or "").lower()
    low_l = (link or "").lower()
    if "network" in low_l or "network policy" in low_t:
        return "Network Alert"
    if "purchase" in low_l or "request" in low_l and "exchange" not in low_l:
        return "Purchase Request"
    if "fault" in low_l or "repair" in low_t:
        return "Fault & Repair"
    if "ewaste" in low_l or "e-waste" in low_t:
        return "E-Waste"
    if "exchange" in low_l or "exch-" in low_t:
        return "Lab Exchange"
    if "transfer" in low_l or "ext-" in low_t or "int-" in low_t or "trf-" in low_t:
        if "approved" in low_t or "sanction" in low_t:
            return "Approval"
        if "reject" in low_t:
            return "Rejection"
        return "Transfer Request"
    if "approved" in low_t:
        return "Approval"
    if "reject" in low_t:
        return "Rejection"
    return "Institutional Alert"


@router.get("/emails", response_model=List[Dict[str, Any]])
def get_user_emails(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Retrieves all institutional mailbox messages (persistent DB notifications + dispatched emails) for the authenticated user."""
    if current_user.role in [UserRole.ADMIN, UserRole.SERVER]:
        raw_emails = list(get_dispatched_emails(None))
        notif_rows = db.query(Notification).order_by(Notification.created_at.desc()).limit(50).all()
    else:
        raw_emails = list(get_dispatched_emails(current_user.email))
        notif_rows = (
            db.query(Notification)
            .filter(
                (Notification.user_id == current_user.id)
                | (Notification.role == current_user.role)
                | ((Notification.user_id == None) & (Notification.role == None))
            )
            .order_by(Notification.created_at.desc())
            .limit(50)
            .all()
        )

    notif_read_map = {n.id: bool(n.is_read) for n in notif_rows}
    seen_notif_ids = set()
    from_addr = settings.SMTP_FROM_EMAIL if getattr(settings, "SMTP_FROM_EMAIL", None) else "inventory-alerts@sode-edu.in"
    combined: List[Dict[str, Any]] = []

    for e in raw_emails:
        nid = e.get("notification_id")
        if nid:
            seen_notif_ids.add(nid)
        subj = e.get("subject", "")
        body = e.get("body", "")
        lnk = e.get("link") or "/transfers"
        combined.append({
            **e,
            "is_read": notif_read_map.get(nid, False) if nid else False,
            "category": _derive_category(subj, lnk),
            "reference_code": _extract_reference_code(subj, body),
            "sort_key": e.get("sent_at", ""),
        })

    for n in notif_rows:
        if n.id in seen_notif_ids:
            continue
        lnk = n.link or "/transfers"
        sent_str = n.created_at.strftime("%Y-%m-%d %H:%M:%S UTC") if n.created_at else ""
        target_label = current_user.email if n.user_id == current_user.id or not n.role else f"{current_user.email} ({n.role.value})"
        combined.append({
            "id": 100000 + n.id,
            "to_email": target_label,
            "to_name": current_user.full_name,
            "from_email": from_addr,
            "subject": n.title,
            "body": n.message,
            "link": lnk,
            "sent_at": sent_str,
            "status": "Delivered to Institutional Mailbox",
            "notification_id": n.id,
            "is_read": bool(n.is_read),
            "category": _derive_category(n.title, lnk),
            "reference_code": _extract_reference_code(n.title, n.message),
            "sort_key": sent_str,
        })

    combined.sort(key=lambda item: item.get("sort_key", ""), reverse=True)
    return combined[:50]


@router.get("", response_model=List[NotificationResponse])
def get_user_notifications(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    notifications = db.query(Notification).filter(
        (Notification.user_id == current_user.id) |
        (Notification.role == current_user.role) |
        ((Notification.user_id == None) & (Notification.role == None))
    ).order_by(Notification.created_at.desc()).limit(40).all()

    return notifications

@router.put("/{notification_id}/read")
def mark_notification_read(
    notification_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    notif = db.query(Notification).filter(Notification.id == notification_id).first()
    if notif:
        notif.is_read = True
        db.commit()
    return {"message": "Notification marked as read"}

@router.put("/mark-all-read")
def mark_all_notifications_read(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    db.query(Notification).filter(
        ((Notification.user_id == current_user.id) | (Notification.role == current_user.role)),
        Notification.is_read == False
    ).update({"is_read": True}, synchronize_session=False)
    db.commit()
    return {"message": "All notifications marked as read"}
