"""
Centralized Network Monitoring, Examination Network Control & AI-Based Security Module.
Extends existing /api/network router with:
- Pluggable infrastructure adapter honesty (Demonstration / Read-Only / Live Enforced)
- Per-device hashed-token authentication for authorized PC monitoring agents
- Configurable heartbeat interval & offline threshold (Online / Offline / Unknown)
- Per-lab 3-mode Network Operating Modes (NORMAL_LAB, EXAMINATION, RESTRICTED_OFFLINE)
- Student/staff authentication session tracking ('Unknown User' fallback when unverified)
- AI-assisted security alert scoring (advisory, never auto-punitive)
- Append-oriented NetworkAuditLog
- Strict backend RBAC across SERVER, ADMIN, PRINCIPAL, HOD, LAB_INSTRUCTOR (denies EXTERNAL_HOD)
"""
import hashlib
import json
import secrets
import uuid
from datetime import datetime
from typing import List, Optional

from fastapi import APIRouter, Depends, Header, HTTPException, Query, status
from sqlalchemy import desc
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.permissions import get_current_user, require_roles
from app.models.models import (
    Asset,
    AssetTelemetry,
    ComputerHeartbeat,
    Laboratory,
    MonitoringAgent,
    NetworkAuditLog,
    NetworkAuthenticationSession,
    NetworkDeviceSession,
    NetworkModePolicy,
    NetworkPolicyConfig,
    NetworkPolicyViolation,
    User,
    UserRole,
)
from app.schemas.schemas import (
    MonitoringAgentHeartbeatRequest,
    MonitoringAgentRegisterRequest,
    NetworkActivityIngest,
    NetworkExamModeUpdate,
    NetworkIssueReportRequest,
    NetworkModeApplyRequest,
    NetworkViolationInvestigate,
    NetworkDeviceUpdateRequest,
)
from app.services.audit_service import log_audit
from app.services.network_adapter import get_active_network_adapter
from app.services.network_ai_alerts import analyze_network_activity
from app.services.notification_service import create_notification

router = APIRouter(prefix="/network", tags=["Server & Wi-Fi Network Monitoring"])

VALID_MODES = {"NORMAL_LAB", "EXAMINATION", "RESTRICTED_OFFLINE"}
VIEW_ROLES = [UserRole.SERVER, UserRole.ADMIN, UserRole.PRINCIPAL, UserRole.HOD, UserRole.LAB_INSTRUCTOR]
ADMIN_CONTROL_ROLES = [UserRole.SERVER, UserRole.ADMIN]
MODE_CONTROL_ROLES = [UserRole.SERVER, UserRole.ADMIN, UserRole.HOD]


def _hash_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def _log_network_audit(
    db: Session,
    action: str,
    target_type: str,
    target_id: Optional[str] = None,
    user: Optional[User] = None,
    lab_id: Optional[int] = None,
    previous_value: Optional[str] = None,
    new_value: Optional[str] = None,
    result: str = "Success",
    source_of_event: str = "Web Dashboard",
):
    db.add(NetworkAuditLog(
        user_id=user.id if user else None,
        user_email=user.email if user else None,
        action=action,
        target_type=target_type,
        target_id=str(target_id) if target_id is not None else None,
        lab_id=lab_id,
        previous_value=previous_value,
        new_value=new_value,
        result=result,
        source_of_event=source_of_event,
        created_at=datetime.utcnow(),
    ))


def _allowed_lab_ids_for_user(user: User, db: Session) -> Optional[List[int]]:
    """Returns None for unrestricted institutional roles, or scoped lab IDs for restricted roles."""
    if user.role in (UserRole.SERVER, UserRole.ADMIN, UserRole.PRINCIPAL):
        return None
    if user.role == UserRole.HOD:
        if user.department_id:
            return [l.id for l in db.query(Laboratory).filter(Laboratory.department_id == user.department_id).all()]
        return [l.id for l in db.query(Laboratory).filter(Laboratory.is_active == True).all()]
    if user.role == UserRole.LAB_INSTRUCTOR:
        return [l.id for l in user.assigned_labs]
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="Access denied: You do not have permission to access Network Monitoring.",
    )


def _get_or_init_policy_config(db: Session) -> NetworkPolicyConfig:
    cfg = db.query(NetworkPolicyConfig).first()
    if not cfg:
        adapter = get_active_network_adapter()
        cfg = NetworkPolicyConfig(
            exam_mode_enabled=False,
            exam_session_name="Regular Academic Lab Schedule",
            blocked_categories_json=json.dumps(["Gaming", "Streaming", "Social Media", "Unauthorized VPN"]),
            firewall_source_note=adapter.display_name,
        )
        db.add(cfg)
        db.commit()
        db.refresh(cfg)
    return cfg


def _get_or_init_mode_policy(db: Session, lab_id: Optional[int] = None) -> NetworkModePolicy:
    policy = db.query(NetworkModePolicy).filter(NetworkModePolicy.lab_id == lab_id).first()
    if not policy:
        adapter = get_active_network_adapter()
        policy = NetworkModePolicy(
            lab_id=lab_id,
            mode="NORMAL_LAB",
            session_name="Regular Academic Lab Schedule",
            allowed_services_json=json.dumps(["Educational Websites", "College Email", "Programming Documentation", "Local Lab Servers"]),
            blocked_categories_json=json.dumps(["Gaming", "Streaming", "Social Media", "Unauthorized VPN"]),
            heartbeat_interval_sec=30,
            offline_threshold_sec=120,
            adapter_mode=adapter.adapter_mode,
            enforcement_status="Simulated (Demo Mode — Not Enforced on Firewall)" if adapter.adapter_mode == "demonstration" else "Read-Only Monitoring",
        )
        db.add(policy)
        db.commit()
        db.refresh(policy)
    return policy


def _ensure_initial_network_devices(db: Session):
    if db.query(NetworkDeviceSession).count() > 0:
        return
    pcs = db.query(Asset).filter(Asset.category.ilike("%Computing%"), Asset.is_active == True).limit(12).all()
    for idx, pc in enumerate(pcs):
        telem = db.query(AssetTelemetry).filter(AssetTelemetry.asset_id == pc.id).first()
        is_on = telem.is_online if telem else (idx % 5 != 0)
        db.add(NetworkDeviceSession(
            device_code=pc.asset_id,
            device_name=pc.name,
            device_type="Lab Workstation",
            connection_type="Ethernet",
            mac_address=f"00:1A:4B:77:{10 + idx:02X}:{20 + idx:02X}",
            ip_address=(telem.ip_address if telem and telem.ip_address else f"10.10.{pc.lab_id}.{10 + idx}"),
            asset_id=pc.id,
            lab_id=pc.lab_id,
            account_identifier="Unknown User",
            account_name="Unknown User",
            account_role="Unverified (Demo)",
            ap_or_switch_name=f"SW-AIDS-L{pc.lab_id}",
            is_online=bool(is_on),
            bandwidth_mbps=round(4.5 + (idx * 2.1), 1) if is_on else 0.0,
            duration_minutes=45 + idx * 12 if is_on else 0,
            current_activity="Demo Academic Session (Not Live Log)" if is_on else "Powered Off (Demo)",
            policy_status="Compliant",
        ))
    db.commit()


def _compute_device_status(session: NetworkDeviceSession, agent: Optional[MonitoringAgent], offline_threshold_sec: int) -> str:
    """Computes Online / Offline / Unknown based strictly on heartbeat threshold."""
    if agent and agent.last_heartbeat_at:
        age = (datetime.utcnow() - agent.last_heartbeat_at).total_seconds()
        return "Online" if age <= offline_threshold_sec else "Offline"
    if not agent:
        return "Unknown" if not session.is_online else "Online"
    return "Unknown"


@router.get("/overview")
def get_network_monitoring_overview(
    lab_id: Optional[int] = Query(None),
    connection_type: Optional[str] = Query(None),
    status_filter: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(VIEW_ROLES)),
):
    """Returns centralized PC & Wi-Fi status, active lab modes, auth sessions, alerts & adapter status."""
    allowed_labs = _allowed_lab_ids_for_user(current_user, db)
    if lab_id is not None and allowed_labs is not None and lab_id not in allowed_labs:
        raise HTTPException(status_code=403, detail="Access denied to this laboratory's network monitoring data.")

    _ensure_initial_network_devices(db)
    cfg = _get_or_init_policy_config(db)
    global_mode = _get_or_init_mode_policy(db, None)
    adapter = get_active_network_adapter()

    sess_q = db.query(NetworkDeviceSession)
    if allowed_labs is not None:
        sess_q = sess_q.filter(NetworkDeviceSession.lab_id.in_(allowed_labs) if allowed_labs else False)
    if lab_id:
        sess_q = sess_q.filter(NetworkDeviceSession.lab_id == lab_id)
    if connection_type:
        sess_q = sess_q.filter(NetworkDeviceSession.connection_type.ilike(connection_type))
    sessions = sess_q.order_by(desc(NetworkDeviceSession.is_online), desc(NetworkDeviceSession.last_seen_at)).all()

    agents_by_asset = {a.asset_id: a for a in db.query(MonitoringAgent).all()}

    devices_payload = []
    online_count = 0
    offline_count = 0
    unknown_count = 0
    wifi_count = 0
    total_bw = 0.0

    for s in sessions:
        agent = agents_by_asset.get(s.asset_id) if s.asset_id else None
        computed_status = _compute_device_status(s, agent, global_mode.offline_threshold_sec)
        if status_filter and computed_status.lower() != status_filter.lower():
            continue
        if computed_status == "Online":
            online_count += 1
            total_bw += s.bandwidth_mbps or 0.0
            if (s.connection_type or "").lower() == "wi-fi":
                wifi_count += 1
        elif computed_status == "Offline":
            offline_count += 1
        else:
            unknown_count += 1

        devices_payload.append({
            "id": s.id,
            "device_code": s.device_code,
            "device_name": s.device_name,
            "device_type": s.device_type,
            "connection_type": s.connection_type,
            "mac_address": s.mac_address,
            "ip_address": s.ip_address,
            "asset_id": s.asset_id,
            "lab_id": s.lab_id,
            "lab_name": s.laboratory.name if s.laboratory else (f"Lab {s.lab_id}" if s.lab_id else "Campus Wi-Fi"),
            "account_identifier": s.account_identifier or "Unknown User",
            "account_name": s.account_name or "Unknown User",
            "account_role": s.account_role,
            "ap_or_switch_name": s.ap_or_switch_name,
            "is_online": computed_status == "Online",
            "status_label": computed_status,
            "has_registered_agent": agent is not None,
            "last_heartbeat_at": (
                agent.last_heartbeat_at.isoformat() if agent and agent.last_heartbeat_at
                else (s.last_seen_at.isoformat() if s.last_seen_at else None)
            ),
            "data_source": "Live Agent" if (agent and not agent.is_demo) else "Demo / Simulated",
            "bandwidth_mbps": s.bandwidth_mbps,
            "duration_minutes": s.duration_minutes,
            "current_activity": s.current_activity,
            "policy_status": s.policy_status,
            "connected_at": s.connected_at.isoformat() if s.connected_at else None,
            "last_seen_at": s.last_seen_at.isoformat() if s.last_seen_at else None,
        })

    viol_q = db.query(NetworkPolicyViolation)
    if allowed_labs is not None:
        viol_q = viol_q.filter(NetworkPolicyViolation.lab_id.in_(allowed_labs) if allowed_labs else False)
    if lab_id:
        viol_q = viol_q.filter(NetworkPolicyViolation.lab_id == lab_id)
    violations = viol_q.order_by(desc(NetworkPolicyViolation.detected_at)).limit(50).all()

    open_alerts = sum(1 for v in violations if v.investigation_status in ("Open Alert", "Under Investigation"))

    auth_q = db.query(NetworkAuthenticationSession).filter(NetworkAuthenticationSession.is_active == True)
    if allowed_labs is not None:
        auth_q = auth_q.filter(NetworkAuthenticationSession.lab_id.in_(allowed_labs) if allowed_labs else False)
    if lab_id:
        auth_q = auth_q.filter(NetworkAuthenticationSession.lab_id == lab_id)
    active_auth_sessions = auth_q.order_by(desc(NetworkAuthenticationSession.login_at)).limit(50).all()

    lab_policies = db.query(NetworkModePolicy).all()

    return {
        "integration_status": adapter.get_integration_status(),
        "summary": {
            "total_registered_devices": len(devices_payload),
            "online_devices": online_count,
            "offline_devices": offline_count,
            "unknown_devices": unknown_count,
            "wifi_connected_clients": wifi_count,
            "authenticated_users": len(active_auth_sessions),
            "total_active_bandwidth_mbps": round(total_bw, 2),
            "open_policy_alerts": open_alerts,
            "exam_mode_enabled": global_mode.mode == "EXAMINATION" or cfg.exam_mode_enabled,
            "active_network_mode": global_mode.mode,
            "heartbeat_interval_sec": global_mode.heartbeat_interval_sec,
            "offline_threshold_sec": global_mode.offline_threshold_sec,
        },
        "policy_config": {
            "mode": global_mode.mode,
            "exam_mode_enabled": global_mode.mode == "EXAMINATION" or cfg.exam_mode_enabled,
            "exam_session_name": global_mode.session_name or cfg.exam_session_name,
            "allowed_services": json.loads(global_mode.allowed_services_json or "[]"),
            "blocked_categories": json.loads(global_mode.blocked_categories_json or cfg.blocked_categories_json or "[]"),
            "adapter_mode": adapter.adapter_mode,
            "enforcement_status": global_mode.enforcement_status,
            "firewall_source_note": adapter.display_name,
            "updated_at": global_mode.updated_at.isoformat() if global_mode.updated_at else None,
        },
        "lab_modes": [
            {
                "id": p.id,
                "lab_id": p.lab_id,
                "lab_name": p.laboratory.name if p.laboratory else "Global Default",
                "mode": p.mode,
                "session_name": p.session_name,
                "exam_start_at": p.exam_start_at.isoformat() if p.exam_start_at else None,
                "exam_end_at": p.exam_end_at.isoformat() if p.exam_end_at else None,
                "allowed_services": json.loads(p.allowed_services_json or "[]"),
                "blocked_categories": json.loads(p.blocked_categories_json or "[]"),
                "adapter_mode": p.adapter_mode,
                "enforcement_status": p.enforcement_status,
                "heartbeat_interval_sec": p.heartbeat_interval_sec,
                "offline_threshold_sec": p.offline_threshold_sec,
                "updated_at": p.updated_at.isoformat() if p.updated_at else None,
            }
            for p in lab_policies
            if allowed_labs is None or p.lab_id is None or p.lab_id in allowed_labs
        ],
        "active_sessions": [
            {
                "id": a.id,
                "device_code": a.device_code,
                "user_identifier": a.user_identifier,
                "user_name": a.user_name,
                "role_label": a.role_label,
                "auth_source": a.auth_source,
                "auth_status": a.auth_status,
                "lab_name": a.laboratory.name if a.laboratory else "Unknown Lab",
                "login_at": a.login_at.isoformat() if a.login_at else None,
                "bytes_sent": a.bytes_sent,
                "bytes_received": a.bytes_received,
            }
            for a in active_auth_sessions
        ],
        "devices": devices_payload,
        "violations": [
            {
                "id": v.id,
                "incident_code": v.incident_code,
                "device_code": v.device_code,
                "device_name": v.device_name,
                "ip_address": v.ip_address,
                "account_identifier": v.account_identifier or "Unknown User",
                "account_name": v.account_name or "Unknown User",
                "lab_name": v.laboratory.name if v.laboratory else "Campus Network",
                "violation_category": v.violation_category,
                "detected_service_or_domain": v.detected_service_or_domain,
                "severity": v.severity,
                "exam_mode_active": v.exam_mode_active,
                "bandwidth_mbps": v.bandwidth_mbps,
                "source_of_evidence": getattr(v, "source_of_evidence", None) or "Network Policy Log",
                "detection_reason": getattr(v, "detection_reason", None),
                "is_verified_event": bool(getattr(v, "is_verified_event", False)),
                "ai_confidence": getattr(v, "ai_confidence", None),
                "ai_explanation": getattr(v, "ai_explanation", None),
                "network_mode_at_event": getattr(v, "network_mode_at_event", None) or ("EXAMINATION" if v.exam_mode_active else "NORMAL_LAB"),
                "resolution_decision": getattr(v, "resolution_decision", None),
                "investigation_status": v.investigation_status,
                "investigation_notes": v.investigation_notes,
                "investigated_by_name": v.investigated_by.full_name if v.investigated_by else None,
                "detected_at": v.detected_at.isoformat() if v.detected_at else None,
                "resolved_at": v.resolved_at.isoformat() if v.resolved_at else None,
            }
            for v in violations
        ],
    }


@router.get("/modes")
def list_network_modes(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(VIEW_ROLES)),
):
    allowed_labs = _allowed_lab_ids_for_user(current_user, db)
    _get_or_init_mode_policy(db, None)
    policies = db.query(NetworkModePolicy).all()
    return [
        {
            "id": p.id,
            "lab_id": p.lab_id,
            "lab_name": p.laboratory.name if p.laboratory else "Global Default",
            "mode": p.mode,
            "session_name": p.session_name,
            "exam_start_at": p.exam_start_at.isoformat() if p.exam_start_at else None,
            "exam_end_at": p.exam_end_at.isoformat() if p.exam_end_at else None,
            "allowed_services": json.loads(p.allowed_services_json or "[]"),
            "blocked_categories": json.loads(p.blocked_categories_json or "[]"),
            "adapter_mode": p.adapter_mode,
            "enforcement_status": p.enforcement_status,
            "heartbeat_interval_sec": p.heartbeat_interval_sec,
            "offline_threshold_sec": p.offline_threshold_sec,
            "updated_at": p.updated_at.isoformat() if p.updated_at else None,
        }
        for p in policies
        if allowed_labs is None or p.lab_id is None or p.lab_id in allowed_labs
    ]


@router.post("/test-connection")
def test_network_connection(
    current_user: User = Depends(require_roles(MODE_CONTROL_ROLES)),
):
    """Tests connectivity to the configured server-side firewall/router adapter without exposing credentials."""
    adapter = get_active_network_adapter()
    return adapter.test_connection()


@router.post("/modes/apply")
def apply_network_mode(
    payload: NetworkModeApplyRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(MODE_CONTROL_ROLES)),
):
    """Applies one of the 3 operating modes (NORMAL_LAB, EXAMINATION, RESTRICTED_OFFLINE) safely with audit logging."""
    if not payload.confirm_change:
        raise HTTPException(status_code=400, detail="Explicit confirmation is required before changing network mode.")
    mode_upper = payload.mode.strip().upper()
    if mode_upper not in VALID_MODES:
        raise HTTPException(status_code=400, detail=f"Invalid mode. Must be one of: {sorted(VALID_MODES)}")

    lab_code = "GLOBAL"
    if payload.lab_id is not None:
        lab = db.query(Laboratory).filter(Laboratory.id == payload.lab_id).first()
        if not lab:
            raise HTTPException(status_code=404, detail="Laboratory not found.")
        lab_code = lab.code

    policy = _get_or_init_mode_policy(db, payload.lab_id)
    prev_mode = policy.mode
    allowed = payload.allowed_services if payload.allowed_services is not None else json.loads(policy.allowed_services_json or "[]")
    blocked = payload.blocked_categories if payload.blocked_categories is not None else json.loads(policy.blocked_categories_json or "[]")

    adapter = get_active_network_adapter()
    enforcement = adapter.apply_mode(lab_code, mode_upper, allowed, blocked)

    if enforcement.error:
        _log_network_audit(
            db,
            action="MODE_APPLY_FAILED",
            target_type="NetworkModePolicy",
            target_id=lab_code,
            user=current_user,
            lab_id=payload.lab_id,
            previous_value=prev_mode,
            new_value=mode_upper,
            result="failed",
            source_of_event=enforcement.adapter_mode,
        )
        db.commit()
        raise HTTPException(status_code=502, detail=enforcement.error)

    policy.mode = mode_upper
    policy.session_name = payload.session_name or (
        "Regular Academic Lab Schedule" if mode_upper == "NORMAL_LAB"
        else ("Active Examination Session" if mode_upper == "EXAMINATION" else "Restricted / Local LAN Only")
    )
    policy.exam_start_at = payload.exam_start_at
    policy.exam_end_at = payload.exam_end_at
    policy.allowed_services_json = json.dumps(allowed)
    policy.blocked_categories_json = json.dumps(blocked)
    if payload.heartbeat_interval_sec is not None:
        policy.heartbeat_interval_sec = payload.heartbeat_interval_sec
    if payload.offline_threshold_sec is not None:
        policy.offline_threshold_sec = payload.offline_threshold_sec
    policy.adapter_mode = enforcement.adapter_mode
    policy.enforcement_status = enforcement.status_label
    policy.last_error = enforcement.error
    policy.updated_by_id = current_user.id
    policy.updated_at = datetime.utcnow()

    # Keep legacy global NetworkPolicyConfig synchronized when updating global policy
    if payload.lab_id is None:
        cfg = _get_or_init_policy_config(db)
        cfg.exam_mode_enabled = mode_upper == "EXAMINATION"
        cfg.exam_session_name = policy.session_name
        cfg.blocked_categories_json = json.dumps(blocked)
        cfg.firewall_source_note = adapter.display_name
        cfg.updated_by_id = current_user.id
        cfg.updated_at = datetime.utcnow()

    _log_network_audit(
        db,
        action="NETWORK_MODE_CHANGED",
        target_type="Laboratory" if payload.lab_id else "GlobalPolicy",
        target_id=lab_code,
        user=current_user,
        lab_id=payload.lab_id,
        previous_value=prev_mode,
        new_value=f"{mode_upper} ({enforcement.status_label})",
        result="Success" if enforcement.error is None else "Failed",
    )
    db.commit()

    return {
        "lab_id": payload.lab_id,
        "lab_code": lab_code,
        "previous_mode": prev_mode,
        "mode": policy.mode,
        "session_name": policy.session_name,
        "adapter_mode": enforcement.adapter_mode,
        "enforced_on_hardware": enforcement.enforced,
        "enforcement_status": enforcement.status_label,
        "message": enforcement.message,
    }


@router.post("/agents/register")
def register_monitoring_agent(
    payload: MonitoringAgentRegisterRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(ADMIN_CONTROL_ROLES)),
):
    """Registers an authorized PC monitoring agent and returns a one-time Bearer device token (only hash stored)."""
    asset = db.query(Asset).filter(Asset.id == payload.asset_id).first()
    if not asset:
        raise HTTPException(status_code=404, detail="Inventory asset not found.")

    raw_token = f"smvitm_agent_{secrets.token_urlsafe(32)}"
    token_hash = _hash_token(raw_token)

    agent = db.query(MonitoringAgent).filter(MonitoringAgent.asset_id == asset.id).first()
    if agent:
        agent.token_hash = token_hash
        agent.hostname = payload.hostname or agent.hostname
        agent.mac_address = payload.mac_address or agent.mac_address
        agent.agent_version = payload.agent_version or agent.agent_version
        agent.is_active = True
        agent.is_demo = payload.is_demo
        action = "AGENT_TOKEN_ROTATED"
    else:
        agent = MonitoringAgent(
            asset_id=asset.id,
            device_code=asset.asset_id,
            token_hash=token_hash,
            hostname=payload.hostname or asset.name,
            mac_address=payload.mac_address,
            agent_version=payload.agent_version or "1.0.0",
            is_active=True,
            is_demo=payload.is_demo,
            registered_by_id=current_user.id,
        )
        db.add(agent)
        action = "AGENT_REGISTERED"

    _log_network_audit(
        db,
        action=action,
        target_type="MonitoringAgent",
        target_id=asset.asset_id,
        user=current_user,
        lab_id=asset.lab_id,
        new_value=f"hostname={agent.hostname}, demo={agent.is_demo}",
    )
    db.commit()
    db.refresh(agent)

    return {
        "agent_id": agent.id,
        "asset_id": asset.id,
        "device_code": agent.device_code,
        "device_token": raw_token,
        "warning": "Store this device token securely on the authorized lab PC. It will not be shown again.",
    }


@router.post("/agents/heartbeat")
def receive_agent_heartbeat(
    payload: MonitoringAgentHeartbeatRequest,
    authorization: Optional[str] = Header(None),
    db: Session = Depends(get_db),
):
    """Authenticated endpoint for authorized lab PC monitoring agents (Bearer device token required)."""
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Missing or invalid Bearer device token.")
    raw_token = authorization.split(" ", 1)[1].strip()
    agent = db.query(MonitoringAgent).filter(
        MonitoringAgent.device_code == payload.device_code.strip(),
        MonitoringAgent.is_active == True,
    ).first()
    if not agent or not secrets.compare_digest(agent.token_hash, _hash_token(raw_token)):
        raise HTTPException(status_code=401, detail="Unauthorized device agent credential.")

    now = datetime.utcnow()
    agent.last_heartbeat_at = now

    verified_user_id = payload.logged_in_user_id if payload.identity_verified and payload.logged_in_user_id else "Unknown User"
    verified_name = payload.logged_in_user_name if payload.identity_verified and payload.logged_in_user_name else "Unknown User"

    db.add(ComputerHeartbeat(
        agent_id=agent.id,
        asset_id=agent.asset_id,
        ip_address=payload.ip_address,
        connection_state=payload.connection_state,
        logged_in_user_id=verified_user_id,
        identity_verified=bool(payload.identity_verified),
        source="demo" if agent.is_demo else "agent",
        received_at=now,
    ))

    # Sync NetworkDeviceSession
    sess = db.query(NetworkDeviceSession).filter(NetworkDeviceSession.device_code == agent.device_code).first()
    if not sess:
        asset = db.query(Asset).filter(Asset.id == agent.asset_id).first()
        sess = NetworkDeviceSession(
            device_code=agent.device_code,
            device_name=asset.name if asset else agent.device_code,
            device_type="Lab Workstation",
            connection_type="Ethernet",
            asset_id=agent.asset_id,
            lab_id=asset.lab_id if asset else None,
            connected_at=now,
        )
        db.add(sess)
    sess.ip_address = payload.ip_address or sess.ip_address
    sess.is_online = True
    sess.last_seen_at = now
    sess.account_identifier = verified_user_id
    sess.account_name = verified_name
    sess.account_role = payload.logged_in_role if payload.identity_verified else "Unverified"

    # Maintain active auth session record
    active_auth = db.query(NetworkAuthenticationSession).filter(
        NetworkAuthenticationSession.device_code == agent.device_code,
        NetworkAuthenticationSession.is_active == True,
    ).first()
    if active_auth and active_auth.user_identifier != verified_user_id:
        active_auth.is_active = False
        active_auth.logout_at = now
        active_auth = None
    if not active_auth:
        db.add(NetworkAuthenticationSession(
            asset_id=agent.asset_id,
            device_code=agent.device_code,
            user_identifier=verified_user_id,
            user_name=verified_name,
            role_label=payload.logged_in_role if payload.identity_verified else "Unknown",
            auth_source="Demo" if agent.is_demo else (payload.auth_source or "OS-Agent"),
            auth_status="Connected",
            lab_id=sess.lab_id,
            login_at=now,
            bytes_sent=payload.bytes_sent or 0.0,
            bytes_received=payload.bytes_received or 0.0,
            is_active=True,
        ))
    else:
        active_auth.bytes_sent = payload.bytes_sent or active_auth.bytes_sent
        active_auth.bytes_received = payload.bytes_received or active_auth.bytes_received

    db.commit()
    return {"status": "ok", "device_code": agent.device_code, "received_at": now.isoformat(), "identity_verified": bool(payload.identity_verified)}


@router.post("/issues/report")
def report_network_issue(
    payload: NetworkIssueReportRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(VIEW_ROLES)),
):
    """Allows Lab Instructors, HODs, and Admins to report connectivity/network problems."""
    allowed_labs = _allowed_lab_ids_for_user(current_user, db)
    if allowed_labs is not None and payload.lab_id not in allowed_labs:
        raise HTTPException(status_code=403, detail="You are not authorized to report issues for this laboratory.")

    inc_code = f"NET-RPT-{datetime.utcnow().strftime('%Y%m%d')}-{uuid.uuid4().hex[:4].upper()}"
    v = NetworkPolicyViolation(
        incident_code=inc_code,
        device_code=payload.device_code or f"LAB-{payload.lab_id}",
        device_name=payload.title,
        lab_id=payload.lab_id,
        violation_category="Reported Network Issue",
        detected_service_or_domain=payload.title,
        severity=payload.severity,
        exam_mode_active=False,
        source_of_evidence=f"Staff Report ({current_user.role.value})",
        detection_reason=payload.description,
        is_verified_event=True,
        investigation_status="Open Alert",
        detected_at=datetime.utcnow(),
    )
    db.add(v)
    _log_network_audit(
        db,
        action="NETWORK_ISSUE_REPORTED",
        target_type="NetworkIssue",
        target_id=inc_code,
        user=current_user,
        lab_id=payload.lab_id,
        new_value=f"{payload.title} ({payload.severity})",
    )
    db.commit()
    return {"incident_code": inc_code, "status": "Open Alert"}


@router.get("/audit-logs")
def get_network_audit_logs(
    limit: int = Query(100, ge=1, le=500),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([UserRole.SERVER, UserRole.ADMIN, UserRole.PRINCIPAL])),
):
    """Read-only append-oriented network administration & enforcement audit logs."""
    rows = db.query(NetworkAuditLog).order_by(desc(NetworkAuditLog.created_at)).limit(limit).all()
    return [
        {
            "id": r.id,
            "user_email": r.user_email or "Agent / System",
            "action": r.action,
            "target_type": r.target_type,
            "target_id": r.target_id,
            "lab_name": r.laboratory.name if r.laboratory else None,
            "previous_value": r.previous_value,
            "new_value": r.new_value,
            "result": r.result,
            "source_of_event": r.source_of_event,
            "created_at": r.created_at.isoformat() if r.created_at else None,
        }
        for r in rows
    ]


@router.get("/reports/summary")
def get_network_reports_summary(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([UserRole.SERVER, UserRole.ADMIN, UserRole.PRINCIPAL, UserRole.HOD])),
):
    allowed_labs = _allowed_lab_ids_for_user(current_user, db)
    viol_q = db.query(NetworkPolicyViolation)
    if allowed_labs is not None:
        viol_q = viol_q.filter(NetworkPolicyViolation.lab_id.in_(allowed_labs) if allowed_labs else False)
    violations = viol_q.all()
    by_category = {}
    by_status = {}
    for v in violations:
        by_category[v.violation_category] = by_category.get(v.violation_category, 0) + 1
        by_status[v.investigation_status] = by_status.get(v.investigation_status, 0) + 1
    return {
        "total_incidents": len(violations),
        "verified_events": sum(1 for v in violations if getattr(v, "is_verified_event", False)),
        "ai_assisted_suspicions": sum(1 for v in violations if not getattr(v, "is_verified_event", False)),
        "by_category": by_category,
        "by_status": by_status,
        "adapter_status": get_active_network_adapter().get_integration_status(),
    }


@router.post("/exam-mode")
def update_exam_network_policy(
    payload: NetworkExamModeUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(ADMIN_CONTROL_ROLES)),
):
    """Backward-compatible global exam-mode toggle synchronized with NetworkModePolicy."""
    return apply_network_mode(
        NetworkModeApplyRequest(
            lab_id=None,
            mode="EXAMINATION" if payload.exam_mode_enabled else "NORMAL_LAB",
            session_name=payload.exam_session_name,
            blocked_categories=payload.blocked_categories,
            confirm_change=True,
        ),
        db=db,
        current_user=current_user,
    )


@router.post("/ingest-activity")
def ingest_network_activity_event(
    payload: NetworkActivityIngest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(ADMIN_CONTROL_ROLES)),
):
    """Processes managed Wi-Fi AP / Firewall log activity with AI-assisted evidence scoring."""
    global_mode = _get_or_init_mode_policy(db, payload.lab_id)
    blocked_cats = set(json.loads(global_mode.blocked_categories_json or "[]"))

    session = db.query(NetworkDeviceSession).filter(NetworkDeviceSession.device_code == payload.device_code.strip()).first()
    if not session:
        linked_asset = db.query(Asset).filter(Asset.asset_id == payload.device_code.strip()).first()
        session = NetworkDeviceSession(
            device_code=payload.device_code.strip(),
            device_name=payload.device_name or (linked_asset.name if linked_asset else payload.device_code.strip()),
            device_type=payload.device_type or "Wi-Fi Client",
            connection_type=payload.connection_type or "Wi-Fi",
            mac_address=payload.mac_address,
            ip_address=payload.ip_address,
            asset_id=linked_asset.id if linked_asset else None,
            lab_id=payload.lab_id or (linked_asset.lab_id if linked_asset else None),
            connected_at=datetime.utcnow(),
        )
        db.add(session)

    session.account_identifier = payload.account_identifier or session.account_identifier or "Unknown User"
    session.account_name = payload.account_name or session.account_name or "Unknown User"
    session.account_role = payload.account_role or session.account_role
    session.ap_or_switch_name = payload.ap_or_switch_name or session.ap_or_switch_name
    session.ip_address = payload.ip_address or session.ip_address
    session.bandwidth_mbps = payload.bandwidth_mbps
    session.duration_minutes = payload.duration_minutes
    session.current_activity = payload.accessed_service_or_domain or "General Academic Traffic"
    session.is_online = True
    session.last_seen_at = datetime.utcnow()

    adapter = get_active_network_adapter()
    evidence_src = "Demo / Manual Test" if adapter.adapter_mode == "demonstration" else "Managed Firewall / AP Log"
    detected_cat, sev, ai_conf, ai_expl, is_verified = analyze_network_activity(
        service_or_domain=payload.accessed_service_or_domain or "",
        network_mode=global_mode.mode,
        blocked_categories=blocked_cats,
        bandwidth_mbps=payload.bandwidth_mbps,
        identity_verified=bool(payload.account_identifier and payload.account_identifier != "Unknown User"),
        source_of_evidence=evidence_src,
    )

    violation_created = None
    if detected_cat:
        is_exam_breach = global_mode.mode == "EXAMINATION"
        v_cat = f"Exam Policy Breach ({detected_cat})" if is_exam_breach else f"Restricted {detected_cat}"
        session.policy_status = "Violation Detected"
        inc_code = f"NET-INC-{datetime.utcnow().strftime('%Y%m%d')}-{uuid.uuid4().hex[:4].upper()}"
        violation_created = NetworkPolicyViolation(
            incident_code=inc_code,
            session_id=session.id,
            device_code=session.device_code,
            device_name=session.device_name,
            ip_address=session.ip_address,
            account_identifier=session.account_identifier,
            account_name=session.account_name,
            lab_id=session.lab_id,
            violation_category=v_cat,
            detected_service_or_domain=payload.accessed_service_or_domain or "Unknown Service",
            severity=sev,
            exam_mode_active=is_exam_breach,
            bandwidth_mbps=payload.bandwidth_mbps,
            source_of_evidence=evidence_src,
            detection_reason=f"Matched rule during {global_mode.mode}",
            is_verified_event=is_verified,
            ai_confidence=ai_conf,
            ai_explanation=ai_expl,
            network_mode_at_event=global_mode.mode,
            investigation_status="Open Alert",
            detected_at=datetime.utcnow(),
        )
        db.add(violation_created)
        db.commit()
        db.refresh(violation_created)

        for r in [UserRole.SERVER, UserRole.ADMIN]:
            create_notification(
                db,
                title=f"Network Policy Alert [{sev}]: {v_cat}",
                message=(
                    f"Device {session.device_code} ({session.account_name}) accessed "
                    f"'{payload.accessed_service_or_domain}' [{evidence_src}]."
                ),
                role=r,
                link="/network",
                send_email=False,
            )

        _log_network_audit(
            db,
            action="SECURITY_ALERT_CREATED",
            target_type="NetworkPolicyViolation",
            target_id=inc_code,
            user=current_user,
            lab_id=session.lab_id,
            new_value=f"{v_cat} ({sev}, verified={is_verified})",
            source_of_event=evidence_src,
        )
    else:
        session.policy_status = "Compliant"
    db.commit()

    return {
        "device_code": session.device_code,
        "policy_status": session.policy_status,
        "violation_detected": violation_created is not None,
        "incident_code": violation_created.incident_code if violation_created else None,
        "violation_id": violation_created.id if violation_created else None,
        "violation": {
            "id": violation_created.id,
            "incident_code": violation_created.incident_code,
            "device_code": violation_created.device_code,
            "account_name": violation_created.account_name,
            "account_identifier": violation_created.account_identifier,
            "detected_service_or_domain": violation_created.detected_service_or_domain,
            "detected_at": violation_created.detected_at.isoformat() if violation_created.detected_at else None,
            "severity": violation_created.severity,
            "investigation_status": violation_created.investigation_status,
            "violation_category": violation_created.violation_category,
            "source_of_evidence": violation_created.source_of_evidence,
        } if violation_created else None,
        "exam_mode_active": global_mode.mode == "EXAMINATION",
        "network_mode": global_mode.mode,
    }


@router.post("/violations/{violation_id}/investigate")
def investigate_network_violation(
    violation_id: int,
    payload: NetworkViolationInvestigate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(ADMIN_CONTROL_ROLES)),
):
    v = db.query(NetworkPolicyViolation).filter(NetworkPolicyViolation.id == violation_id).first()
    if not v:
        raise HTTPException(status_code=404, detail="Network incident not found")

    prev_status = v.investigation_status
    v.investigation_status = payload.investigation_status.strip()
    v.investigation_notes = payload.investigation_notes.strip()
    v.resolution_decision = payload.resolution_decision
    v.investigated_by_id = current_user.id
    if v.investigation_status in ("Resolved", "Escalated"):
        v.resolved_at = datetime.utcnow()

    if v.session_id and v.investigation_status == "Resolved":
        sess = db.query(NetworkDeviceSession).filter(NetworkDeviceSession.id == v.session_id).first()
        if sess:
            sess.policy_status = "Compliant"

    _log_network_audit(
        db,
        action="ALERT_INVESTIGATED",
        target_type="NetworkPolicyViolation",
        target_id=v.incident_code,
        user=current_user,
        lab_id=v.lab_id,
        previous_value=prev_status,
        new_value=f"{v.investigation_status}: {v.investigation_notes}",
    )
    db.commit()
    db.refresh(v)

    log_audit(
        db,
        "NETWORK_VIOLATION_INVESTIGATED",
        "NetworkPolicyViolation",
        str(v.id),
        current_user,
        details=f"{v.incident_code} -> {v.investigation_status}: {v.investigation_notes}",
        asset_code=v.device_code,
    )
    return {
        "incident_code": v.incident_code,
        "investigation_status": v.investigation_status,
        "investigation_notes": v.investigation_notes,
        "resolution_decision": v.resolution_decision,
        "investigated_by_name": current_user.full_name,
    }


@router.put("/devices/{device_id}")
def update_network_device(
    device_id: int,
    payload: NetworkDeviceUpdateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(ADMIN_CONTROL_ROLES)),
):
    """Allows authorized Admin/Server to edit registered network device metadata."""
    sess = db.query(NetworkDeviceSession).filter(NetworkDeviceSession.id == device_id).first()
    if not sess:
        raise HTTPException(status_code=404, detail="Registered network device not found.")

    prev = f"{sess.device_name}, {sess.ip_address}, {sess.connection_type}, {sess.account_identifier}"
    if payload.device_name is not None:
        sess.device_name = payload.device_name.strip()
    if payload.connection_type is not None:
        sess.connection_type = payload.connection_type.strip()
    if payload.ip_address is not None:
        sess.ip_address = payload.ip_address.strip() or None
    if payload.mac_address is not None:
        sess.mac_address = payload.mac_address.strip() or None
    if payload.ap_or_switch_name is not None:
        sess.ap_or_switch_name = payload.ap_or_switch_name.strip() or None
    if payload.account_identifier is not None:
        sess.account_identifier = payload.account_identifier.strip() or "Unknown User"
    if payload.account_name is not None:
        sess.account_name = payload.account_name.strip() or "Unknown User"
    if payload.policy_status is not None:
        sess.policy_status = payload.policy_status.strip()

    _log_network_audit(
        db,
        action="NETWORK_DEVICE_UPDATED",
        target_type="NetworkDeviceSession",
        target_id=sess.device_code,
        user=current_user,
        lab_id=sess.lab_id,
        previous_value=prev,
        new_value=f"{sess.device_name}, {sess.ip_address}, {sess.connection_type}, {sess.account_identifier}",
    )
    db.commit()
    return {"id": sess.id, "device_code": sess.device_code, "device_name": sess.device_name, "ip_address": sess.ip_address}
