"""
Pluggable Network Infrastructure Adapter Interface.

Honestly distinguishes between three operational modes:
1. demonstration  : Simulated policy state stored in DB only. NO real firewall/router blocking occurs.
2. read_only      : Connected for SNMP / Syslog monitoring only. Policy enforcement is NOT performed.
3. live_enforced  : Connected to an authorized college firewall/router/DNS API (vendor driver required).

Never claims a network restriction is enforced unless a real live adapter confirms success.
"""
import json
import os
import ssl
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import List, Optional


@dataclass
class AdapterEnforcementResult:
    adapter_mode: str
    enforced: bool
    status_label: str
    message: str
    error: Optional[str] = None


class BaseNetworkAdapter:
    adapter_mode: str = "demonstration"
    display_name: str = "Demonstration Mode (Software Only)"

    def apply_mode(
        self,
        lab_code: str,
        mode: str,
        allowed_services: List[str],
        blocked_categories: List[str],
    ) -> AdapterEnforcementResult:
        raise NotImplementedError

    def test_connection(self) -> dict:
        return {
            "ok": False,
            "adapter_mode": self.adapter_mode,
            "status_label": "Demo mode",
            "message": "No real firewall or router is configured (set NETWORK_ADAPTER_MODE=live_enforced and FIREWALL_API_URL on the server).",
            "latency_ms": None,
        }

    def get_integration_status(self) -> dict:
        return {
            "adapter_mode": self.adapter_mode,
            "display_name": self.display_name,
            "live_firewall_connected": self.adapter_mode == "live_enforced",
            "read_only_monitoring_connected": self.adapter_mode in ("read_only", "live_enforced"),
            "disclaimer": (
                "No real college firewall, router, RADIUS, or Active Directory integration is currently configured. "
                "Mode switches and alerts operate in Demonstration / Software Mode only."
                if self.adapter_mode == "demonstration"
                else "Connected to authorized college network infrastructure."
            ),
        }


class DemoNetworkAdapter(BaseNetworkAdapter):
    adapter_mode = "demonstration"
    display_name = "Demonstration Mode (Not Enforced on Firewall)"

    def apply_mode(
        self,
        lab_code: str,
        mode: str,
        allowed_services: List[str],
        blocked_categories: List[str],
    ) -> AdapterEnforcementResult:
        mode_labels = {
            "NORMAL_LAB": "Normal Lab Mode",
            "EXAMINATION": "Examination Mode",
            "RESTRICTED_OFFLINE": "Restricted / Offline Mode",
        }
        label = mode_labels.get(mode, mode)
        return AdapterEnforcementResult(
            adapter_mode="demonstration",
            enforced=False,
            status_label="Simulated (Demo Mode — Not Enforced on Firewall)",
            message=(
                f"{label} saved for {lab_code} in software database only. "
                "Connect an authorized firewall/router/DNS API to enforce restrictions on live lab traffic."
            ),
        )


class ReadOnlySNMPAdapter(BaseNetworkAdapter):
    adapter_mode = "read_only"
    display_name = "Connected Read-Only (SNMP / Syslog Monitoring)"

    def apply_mode(
        self,
        lab_code: str,
        mode: str,
        allowed_services: List[str],
        blocked_categories: List[str],
    ) -> AdapterEnforcementResult:
        return AdapterEnforcementResult(
            adapter_mode="read_only",
            enforced=False,
            status_label="Read-Only Mode (Cannot Modify Firewall)",
            message=(
                f"Infrastructure is configured in read-only monitoring mode. "
                f"Policy '{mode}' for {lab_code} requires write-capable firewall API credentials."
            ),
        )


class LiveFirewallAdapter(BaseNetworkAdapter):
    """
    Generic REST connector for campus firewalls/routers (FortiGate, Sophos, pfSense, MikroTik, Aruba).
    Credentials are read STRICTLY from server environment variables — never sent to the frontend.
    Never falls back to demo data if the firewall call fails.
    """
    adapter_mode = "live_enforced"
    display_name = "Live Firewall Connector"

    def __init__(self):
        self.vendor = os.getenv("FIREWALL_VENDOR", "generic").strip().lower()
        self.api_url = os.getenv("FIREWALL_API_URL", "").strip().rstrip("/")
        self.api_token = os.getenv("FIREWALL_API_TOKEN", "").strip()
        self.verify_ssl = os.getenv("FIREWALL_VERIFY_SSL", "true").strip().lower() not in ("0", "false", "no")
        self.display_name = f"Live ({self.vendor.title()} Firewall)"

    def _ssl_context(self):
        if self.verify_ssl:
            return None
        ctx = ssl.create_default_context()
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
        return ctx

    def test_connection(self) -> dict:
        if not self.api_url or not self.api_token:
            return {
                "ok": False,
                "adapter_mode": "live_enforced",
                "status_label": "Error",
                "message": "Server is missing FIREWALL_API_URL or FIREWALL_API_TOKEN environment variables.",
                "latency_ms": None,
            }
        t0 = time.monotonic()
        req = urllib.request.Request(
            f"{self.api_url}/health",
            headers={"Authorization": f"Bearer {self.api_token}", "Accept": "application/json"},
            method="GET",
        )
        try:
            with urllib.request.urlopen(req, timeout=6, context=self._ssl_context()) as resp:
                ms = int((time.monotonic() - t0) * 1000)
                return {
                    "ok": 200 <= resp.status < 300,
                    "adapter_mode": "live_enforced",
                    "status_label": "Live",
                    "message": f"Connected to {self.vendor.title()} firewall ({resp.status}) in {ms} ms.",
                    "latency_ms": ms,
                }
        except Exception as exc:
            return {
                "ok": False,
                "adapter_mode": "live_enforced",
                "status_label": "Error",
                "message": f"Firewall connection failed: {exc}",
                "latency_ms": None,
            }

    def apply_mode(
        self,
        lab_code: str,
        mode: str,
        allowed_services: List[str],
        blocked_categories: List[str],
    ) -> AdapterEnforcementResult:
        if not self.api_url or not self.api_token:
            err = "FIREWALL_API_URL or FIREWALL_API_TOKEN is not configured on the server."
            return AdapterEnforcementResult(
                adapter_mode="live_enforced",
                enforced=False,
                status_label="Failed (Missing Server Config)",
                message=err,
                error=err,
            )
        payload = json.dumps({
            "lab_code": lab_code,
            "mode": mode,
            "allowed_services": allowed_services,
            "blocked_categories": blocked_categories,
        }).encode("utf-8")
        req = urllib.request.Request(
            f"{self.api_url}/policies/apply",
            data=payload,
            headers={
                "Authorization": f"Bearer {self.api_token}",
                "Content-Type": "application/json",
                "Accept": "application/json",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=8, context=self._ssl_context()) as resp:
                if 200 <= resp.status < 300:
                    return AdapterEnforcementResult(
                        adapter_mode="live_enforced",
                        enforced=True,
                        status_label="Applied",
                        message=f"Mode '{mode}' confirmed applied by {self.vendor.title()} firewall for {lab_code}.",
                    )
                err = f"Firewall returned HTTP {resp.status}."
                return AdapterEnforcementResult(
                    adapter_mode="live_enforced",
                    enforced=False,
                    status_label="Failed",
                    message=err,
                    error=err,
                )
        except Exception as exc:
            err = f"Firewall failed to apply '{mode}' for {lab_code}: {exc}"
            return AdapterEnforcementResult(
                adapter_mode="live_enforced",
                enforced=False,
                status_label="Failed",
                message=err,
                error=err,
            )


def get_active_network_adapter() -> BaseNetworkAdapter:
    """
    Selects the network adapter from environment configuration.
    Defaults honestly to DemoNetworkAdapter when no college hardware integration env vars exist.
    """
    configured = os.getenv("NETWORK_ADAPTER_MODE", "demonstration").strip().lower()
    if configured == "live_enforced":
        return LiveFirewallAdapter()
    if configured == "read_only":
        return ReadOnlySNMPAdapter()
    return DemoNetworkAdapter()
