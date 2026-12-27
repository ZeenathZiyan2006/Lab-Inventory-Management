"""
Authorized Laboratory PC Monitoring Agent (SMVITM Smart Inventory System).

PRIVACY & SAFETY GUARANTEES:
- Install ONLY with college administrator authorization on registered lab computers.
- Sends ONLY: device_code, current IP, connection state, optional OS username (if permitted).
- Does NOT capture keystrokes, passwords, private messages, screenshots, or browsing content.
- Authenticates via a per-device Bearer token issued by /api/network/agents/register.
"""
import getpass
import json
import os
import socket
import time
import urllib.error
import urllib.request

BACKEND_URL = os.getenv("SMVITM_BACKEND_URL", "http://127.0.0.1:8000").rstrip("/")
DEVICE_CODE = os.getenv("SMVITM_DEVICE_CODE", "").strip()
DEVICE_TOKEN = os.getenv("SMVITM_DEVICE_TOKEN", "").strip()
INTERVAL_SEC = int(os.getenv("SMVITM_HEARTBEAT_INTERVAL", "30"))
REPORT_OS_USER = os.getenv("SMVITM_REPORT_OS_USER", "false").lower() == "true"


def get_local_ip() -> str:
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("8.8.8.8", 80))
            return s.getsockname()[0]
    except Exception:
        return "127.0.0.1"


def send_heartbeat() -> None:
    if not DEVICE_CODE or not DEVICE_TOKEN:
        raise ValueError("Set SMVITM_DEVICE_CODE and SMVITM_DEVICE_TOKEN environment variables before running.")

    payload = {
        "device_code": DEVICE_CODE,
        "ip_address": get_local_ip(),
        "connection_state": "Connected",
        "logged_in_user_id": getpass.getuser() if REPORT_OS_USER else None,
        "logged_in_user_name": getpass.getuser() if REPORT_OS_USER else None,
        "logged_in_role": "Lab User" if REPORT_OS_USER else "Unknown",
        "identity_verified": REPORT_OS_USER,
        "auth_source": "OS-Agent",
    }
    req = urllib.request.Request(
        f"{BACKEND_URL}/api/network/agents/heartbeat",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {DEVICE_TOKEN}",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=10) as resp:
        print(f"[{time.strftime('%H:%M:%S')}] Heartbeat sent -> HTTP {resp.status}")


def main() -> None:
    print(f"SMVITM Authorized Lab Monitoring Agent started for {DEVICE_CODE} (interval={INTERVAL_SEC}s)")
    while True:
        try:
            send_heartbeat()
        except (urllib.error.URLError, Exception) as exc:
            print(f"[{time.strftime('%H:%M:%S')}] Heartbeat retry pending: {exc}")
        time.sleep(INTERVAL_SEC)


if __name__ == "__main__":
    main()
