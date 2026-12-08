from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy import func
from typing import Dict, Any, List
from app.core.database import get_db
from app.core.permissions import get_current_user, require_roles
from app.models.models import (
    Asset, BulkInventory, FaultReport, RepairJob, TransferRequest, PurchaseRequest,
    Laboratory, User, UserRole, AssetStatus, FaultStatus, TransferStatus, PurchaseStatus, AuditLog,
    LabExchangeRequest, ExchangeType, ExchangeStatus, ExchangeMessage, Notification
)

router = APIRouter(prefix="/reports", tags=["Reports and Dashboards"])

@router.get("/dashboard-stats")
def get_dashboard_stats(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
) -> Dict[str, Any]:
    """Provides role-customized, real database-backed aggregate metrics."""
    # Scope check
    if current_user.role in [UserRole.ADMIN, UserRole.SERVER, UserRole.HOD, UserRole.PRINCIPAL, UserRole.TECHNICIAN]:
        authorized_labs = db.query(Laboratory).all()
    elif current_user.role == UserRole.EXTERNAL_HOD:
        authorized_labs = []
    else:
        authorized_labs = current_user.assigned_labs
    
    auth_lab_ids = [l.id for l in authorized_labs]

    # Universal stock aggregations
    assets_working = db.query(Asset).filter(Asset.lab_id.in_(auth_lab_ids), Asset.status == AssetStatus.WORKING, Asset.is_active == True).count() if auth_lab_ids else 0
    assets_fault = db.query(Asset).filter(Asset.lab_id.in_(auth_lab_ids), Asset.status == AssetStatus.FAULT_REPORTED, Asset.is_active == True).count() if auth_lab_ids else 0
    assets_repair = db.query(Asset).filter(Asset.lab_id.in_(auth_lab_ids), Asset.status == AssetStatus.UNDER_REPAIR, Asset.is_active == True).count() if auth_lab_ids else 0
    assets_damaged = db.query(Asset).filter(Asset.lab_id.in_(auth_lab_ids), Asset.status == AssetStatus.DAMAGED, Asset.is_active == True).count() if auth_lab_ids else 0
    assets_missing = db.query(Asset).filter(Asset.lab_id.in_(auth_lab_ids), Asset.status == AssetStatus.MISSING, Asset.is_active == True).count() if auth_lab_ids else 0
    total_assets = assets_working + assets_fault + assets_repair + assets_damaged + assets_missing

    # Bulk quantities
    bulk_working = db.query(func.coalesce(func.sum(BulkInventory.working_quantity), 0)).filter(BulkInventory.lab_id.in_(auth_lab_ids)).scalar() if auth_lab_ids else 0
    bulk_damaged = db.query(func.coalesce(func.sum(BulkInventory.damaged_quantity), 0)).filter(BulkInventory.lab_id.in_(auth_lab_ids)).scalar() if auth_lab_ids else 0
    bulk_missing = db.query(func.coalesce(func.sum(BulkInventory.missing_quantity), 0)).filter(BulkInventory.lab_id.in_(auth_lab_ids)).scalar() if auth_lab_ids else 0
    bulk_repair = db.query(func.coalesce(func.sum(BulkInventory.under_repair_quantity), 0)).filter(BulkInventory.lab_id.in_(auth_lab_ids)).scalar() if auth_lab_ids else 0

    # Faults
    open_faults = db.query(FaultReport).filter(
        FaultReport.lab_id.in_(auth_lab_ids),
        FaultReport.status.notin_([FaultStatus.CLOSED, FaultStatus.RESOLVED])
    ).count() if auth_lab_ids else 0

    # Pending approvals
    pending_transfers = db.query(TransferRequest).filter(TransferRequest.status == TransferStatus.PENDING_APPROVAL).count()
    pending_purchases = db.query(PurchaseRequest).filter(PurchaseRequest.status == PurchaseStatus.PENDING_APPROVAL).count()

    # Low stock bulk items count
    low_stock_items = db.query(BulkInventory).filter(
        BulkInventory.lab_id.in_(auth_lab_ids),
        BulkInventory.working_quantity < BulkInventory.min_threshold
    ).count() if auth_lab_ids else 0

    # Technician specific stats
    tech_assigned = 0
    tech_in_progress = 0
    if current_user.role == UserRole.TECHNICIAN:
        tech_assigned = db.query(RepairJob).filter(RepairJob.technician_id == current_user.id, RepairJob.status == FaultStatus.ASSIGNED).count()
        tech_in_progress = db.query(RepairJob).filter(RepairJob.technician_id == current_user.id, RepairJob.status == FaultStatus.IN_PROGRESS).count()

    # Category breakdown for charts
    category_counts = db.query(
        Asset.category,
        func.count(Asset.id)
    ).filter(Asset.lab_id.in_(auth_lab_ids), Asset.is_active == True).group_by(Asset.category).all()

    category_data = [{"category": c[0], "count": c[1]} for c in category_counts]

    # Lab breakdown
    lab_breakdown = []
    for lab in authorized_labs:
        lab_assets = db.query(Asset).filter(Asset.lab_id == lab.id, Asset.is_active == True).count()
        lab_faults = db.query(FaultReport).filter(FaultReport.lab_id == lab.id, FaultReport.status.notin_([FaultStatus.CLOSED])).count()
        lab_breakdown.append({
            "lab_id": lab.id,
            "name": lab.name,
            "code": lab.code,
            "total_assets": lab_assets,
            "open_faults": lab_faults
        })

    # Lab Equipment Exchange metrics (Internal & External)
    all_exchanges = db.query(LabExchangeRequest).all()
    if current_user.role == UserRole.EXTERNAL_HOD:
        visible_exchanges = [e for e in all_exchanges if e.exchange_type == ExchangeType.EXTERNAL and e.sender_hod_id == current_user.id]
    elif current_user.role == UserRole.HOD:
        visible_exchanges = [
            e for e in all_exchanges
            if (e.exchange_type == ExchangeType.INTERNAL and (e.sender_hod_id == current_user.id or e.receiving_hod_id == current_user.id))
            or (e.exchange_type == ExchangeType.EXTERNAL and (e.our_hod_id is None or e.our_hod_id == current_user.id))
        ]
    elif current_user.role == UserRole.PRINCIPAL:
        visible_exchanges = [e for e in all_exchanges if e.forwarded_to_principal_at is not None]
    elif current_user.role == UserRole.LAB_INSTRUCTOR:
        visible_exchanges = [e for e in all_exchanges if e.assigned_instructor_id == current_user.id]
    else:
        visible_exchanges = all_exchanges

    unread_notifs = db.query(Notification).filter(
        ((Notification.user_id == current_user.id) | (Notification.role == current_user.role)),
        Notification.is_read == False
    ).count()
    visible_ids = [e.id for e in visible_exchanges]
    total_exchange_msgs = db.query(ExchangeMessage).filter(ExchangeMessage.exchange_id.in_(visible_ids)).count() if visible_ids else 0
    msgs_from_our_hod = db.query(ExchangeMessage).filter(
        ExchangeMessage.exchange_id.in_(visible_ids),
        ExchangeMessage.sender_role == UserRole.HOD.value
    ).count() if visible_ids else 0

    internal_ex = [e for e in visible_exchanges if e.exchange_type == ExchangeType.INTERNAL]
    external_ex = [e for e in visible_exchanges if e.exchange_type == ExchangeType.EXTERNAL]

    exchange_stats = {
        "internal_total": len(internal_ex),
        "external_total": len(external_ex),
        "internal_active": sum(1 for e in internal_ex if e.status not in [ExchangeStatus.COMPLETED, ExchangeStatus.CANCELLED, ExchangeStatus.REJECTED_BY_HOD, ExchangeStatus.REJECTED_BY_PRINCIPAL]),
        "external_received": len(external_ex),
        "forwarded_to_principal": sum(1 for e in visible_exchanges if e.forwarded_to_principal_at is not None and e.status in [ExchangeStatus.FORWARDED_TO_PRINCIPAL, ExchangeStatus.PENDING_PRINCIPAL_APPROVAL]),
        "principal_decisions": sum(1 for e in visible_exchanges if e.principal_decision in ["Approved", "Rejected"]),
        "principal_awaiting": sum(1 for e in visible_exchanges if e.forwarded_to_principal_at is not None and e.status in [ExchangeStatus.FORWARDED_TO_PRINCIPAL, ExchangeStatus.PENDING_PRINCIPAL_APPROVAL]),
        "principal_approved": sum(1 for e in visible_exchanges if e.principal_decision == "Approved"),
        "principal_rejected": sum(1 for e in visible_exchanges if e.principal_decision == "Rejected"),
        "additional_info_required": sum(1 for e in visible_exchanges if e.status == ExchangeStatus.ADDITIONAL_INFO_REQUIRED),
        "approved_awaiting_instructor": sum(1 for e in visible_exchanges if e.status == ExchangeStatus.APPROVED_BY_PRINCIPAL and e.assigned_instructor_id is None),
        "instructor_internal_instructions": len(internal_ex),
        "instructor_external_approved": sum(1 for e in external_ex if e.principal_decision == "Approved"),
        "instructor_pending_confirmations": sum(1 for e in visible_exchanges if e.status in [ExchangeStatus.FORWARDED_TO_LAB_INSTRUCTOR, ExchangeStatus.INSTRUCTOR_CONFIRMATION_PENDING]),
        "in_progress": sum(1 for e in visible_exchanges if e.status in [ExchangeStatus.EXCHANGE_CONFIRMED, ExchangeStatus.EXCHANGE_IN_PROGRESS]),
        "completed": sum(1 for e in visible_exchanges if e.status == ExchangeStatus.COMPLETED),
        "messages_and_notifications": unread_notifs + total_exchange_msgs,
        "messages_from_our_hod": msgs_from_our_hod,
        "unread_notifications": unread_notifs,
    }

    return {
        "role": current_user.role.value,
        "total_assets": total_assets,
        "assets_working": assets_working,
        "assets_fault": assets_fault,
        "assets_repair": assets_repair,
        "assets_damaged": assets_damaged,
        "assets_missing": assets_missing,
        "bulk_working": bulk_working,
        "bulk_damaged": bulk_damaged,
        "bulk_missing": bulk_missing,
        "bulk_repair": bulk_repair,
        "open_faults": open_faults,
        "low_stock_items": low_stock_items,
        "pending_transfers": pending_transfers,
        "pending_purchases": pending_purchases,
        "tech_assigned": tech_assigned,
        "tech_in_progress": tech_in_progress,
        "category_data": category_data,
        "lab_breakdown": lab_breakdown,
        "exchange_stats": exchange_stats,
    }
