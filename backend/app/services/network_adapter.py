"""
Pluggable Network Infrastructure Adapter Interface.

Honestly distinguishes between three operational modes:
1. demonstration  : Simulated policy state stored in DB only. NO real firewall/router blocking occurs.
2. read_only      : Connected for SNMP / Syslog monitoring only. Policy enforcement is NOT performed.
3. live_enforced  : Connected to an authorized college firewall/router/DNS API (vendor driver required).

Never claims a network restriction is enforced unless a real live adapter confirms success.
"""
import os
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


def get_active_network_adapter() -> BaseNetworkAdapter:
    """
    Selects the network adapter from environment configuration.
    Defaults honestly to DemoNetworkAdapter when no college hardware integration env vars exist.
    """
    configured = os.getenv("NETWORK_ADAPTER_MODE", "demonstration").strip().lower()
    if configured == "read_only":
        return ReadOnlySNMPAdapter()
    # Placeholder for future vendor-specific drivers (FortiGate, Sophos, pfSense, MikroTik, Aruba)
    return DemoNetworkAdapter()
