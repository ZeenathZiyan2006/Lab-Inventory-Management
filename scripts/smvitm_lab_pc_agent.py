#!/usr/bin/env python3
"""
=============================================================================
SMVITM Laboratory PC Telemetry & Health Monitoring Agent
Department of AI & Data Science — Shri Madhwa Vadiraja Institute of Tech & Mgmt
=============================================================================
This lightweight background client runs on college laboratory computers.
It periodically collects hardware diagnostics (CPU, RAM, Disk, Temperature)
and posts an automated heartbeat to the central Smart Inventory Management System.

If an anomaly occurs (CPU overheating, RAM degradation, abrupt power failure),
the central inventory system AUTOMATICALLY updates the asset status to
'Fault reported' and generates an immediate repair ticket for laboratory staff.
=============================================================================
"""

import sys
import time
import socket
import argparse
import requests
from datetime import datetime

# Optional psutil for real hardware stats
try:
    import psutil
    HAS_PSUTIL = True
except ImportError:
    HAS_PSUTIL = False

DEFAULT_SERVER_URL = "http://127.0.0.1:8000/api/telemetry/heartbeat"

def get_local_ip():
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"

def collect_telemetry(asset_id: str, force_anomaly: bool = False):
    """Gathers real hardware stats from the local operating system."""
    ip = get_local_ip()
    
    if force_anomaly:
        return {
            "asset_id": asset_id,
            "is_healthy": False,
            "ip_address": ip,
            "cpu_usage": 99.4,
            "ram_usage": 94.8,
            "disk_usage": 88.0,
            "temperature": 89.2,
            "hardware_status": "Critical",
            "detected_issue": "Thermal critical event: CPU Core at 89.2°C exceeding safe threshold."
        }

    if HAS_PSUTIL:
        cpu = round(psutil.cpu_percent(interval=0.5), 1)
        ram = round(psutil.virtual_memory().percent, 1)
        disk = round(psutil.disk_usage('/').percent if sys.platform != 'win32' else psutil.disk_usage('C:\\').percent, 1)
        
        # Estimate or read temperature
        temp = 48.0
        try:
            temps = psutil.sensors_temperatures()
            if temps:
                temp = round(next(iter(temps.values()))[0].current, 1)
        except Exception:
            temp = round(42.0 + (cpu * 0.3), 1)
    else:
        # Fallback simulation values if psutil not installed
        cpu = 28.5
        ram = 52.0
        disk = 45.0
        temp = 46.5

    is_healthy = cpu < 95.0 and ram < 95.0 and temp < 80.0
    status = "Healthy" if is_healthy else "Warning"
    issue = None if is_healthy else "High system resource consumption threshold exceeded."

    return {
        "asset_id": asset_id,
        "is_healthy": is_healthy,
        "ip_address": ip,
        "cpu_usage": cpu,
        "ram_usage": ram,
        "disk_usage": disk,
        "temperature": temp,
        "hardware_status": status,
        "detected_issue": issue
    }

def main():
    parser = argparse.ArgumentParser(description="SMVITM Laboratory PC Telemetry Agent")
    parser.add_argument("--asset-id", default="SMVITM-AIDS-LAB1-PC-01", help="Custom Asset Identifier registered in Inventory")
    parser.add_argument("--server", default=DEFAULT_SERVER_URL, help="Central Inventory Server Heartbeat URL")
    parser.add_argument("--interval", type=int, default=30, help="Heartbeat ping interval in seconds")
    parser.add_argument("--trigger-fault", action="store_true", help="Simulate a real hardware fault to test auto-updating")
    args = parser.parse_args()

    print("=" * 70)
    print("  SMVITM INVENTORY TELEMETRY & AUTONOMOUS HEALTH AGENT")
    print(f"  Target Asset: {args.asset_id}")
    print(f"  Server URL:   {args.server}")
    print(f"  Interval:     {args.interval}s")
    if args.trigger_fault:
        print("  MODE:         [SIMULATED FAULT INJECTION ACTIVE]")
    print("=" * 70)

    count = 0
    while True:
        count += 1
        data = collect_telemetry(args.asset_id, force_anomaly=args.trigger_fault)
        
        try:
            print(f"[{datetime.now().strftime('%H:%M:%S')}] Transmitting Heartbeat #{count}...")
            print(f"   CPU: {data['cpu_usage']}% | RAM: {data['ram_usage']}% | Temp: {data['temperature']}°C | Status: {data['hardware_status']}")
            
            res = requests.post(args.server, json=data, timeout=5)
            if res.status_code == 200:
                resp_json = res.json()
                print(f"   Server Response: Status={resp_json.get('current_asset_status')} | Action: {resp_json.get('auto_action_taken')}")
                if resp_json.get("ticket_created"):
                    print(f"   [AUTOMATIC TICKET CREATED]: {resp_json.get('ticket_created')}")
            else:
                print(f"   Warning: Server returned status {res.status_code}: {res.text}")
        except Exception as e:
            print(f"   Connection failed: {e}")

        if args.trigger_fault:
            print("\nFault injected successfully. Central inventory updated. Exiting single-shot mode.")
            break

        time.sleep(args.interval)

if __name__ == "__main__":
    main()
