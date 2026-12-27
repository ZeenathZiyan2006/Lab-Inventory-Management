from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from typing import List, Optional
from app.core.database import get_db
from app.core.permissions import require_roles
from app.models.models import AuditLog, User, UserRole
from app.schemas.schemas import AuditLogResponse

router = APIRouter(prefix="/audit", tags=["Audit Logs"])

@router.get("", response_model=List[AuditLogResponse])
def get_audit_logs(
    limit: int = Query(100, le=300),
    action: Optional[str] = Query(None),
    asset_code: Optional[str] = Query(None),
    lab_name: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([UserRole.ADMIN, UserRole.SERVER]))
):
    query = db.query(AuditLog)
    if action:
        query = query.filter(AuditLog.action.ilike(f"%{action.strip()}%"))
    if asset_code:
        query = query.filter(
            (AuditLog.asset_code.ilike(f"%{asset_code.strip()}%")) |
            (AuditLog.details.ilike(f"%{asset_code.strip()}%"))
        )
    if lab_name:
        query = query.filter(
            (AuditLog.lab_name.ilike(f"%{lab_name.strip()}%")) |
            (AuditLog.details.ilike(f"%{lab_name.strip()}%"))
        )
    return query.order_by(AuditLog.timestamp.desc()).limit(limit).all()
