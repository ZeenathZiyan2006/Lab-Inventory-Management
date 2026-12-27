"""
AI-Assisted Network Security Event Analysis Service.

Clearly distinguishes:
- Verified network events (from authorized logs / policies)
- AI-assisted suspicions (heuristic risk analysis requiring human administrator review)

Advisory only: never automatically accuses, penalizes, or disconnects a student.
"""
from typing import Optional, Tuple

PROHIBITED_SERVICE_KEYWORDS = {
    "Gaming": [
        "steam", "valorant", "pubg", "bgmi", "epic games", "roblox",
        "twitch", "riot games", "discord gaming", "minecraft", "fortnite",
    ],
    "Streaming": [
        "netflix", "hotstar", "primevideo", "spotify web", "sony liv",
        "zee5", "jio cinema", "disney+",
    ],
    "Social Media": [
        "instagram", "tiktok", "snapchat", "facebook", "reddit", "twitter", "x.com",
    ],
    "Unauthorized VPN": [
        "protonvpn", "nordvpn", "hola vpn", "tor browser", "proxy tunnel", "psiphon",
    ],
}


def analyze_network_activity(
    service_or_domain: str,
    network_mode: str,
    blocked_categories: set,
    bandwidth_mbps: float,
    identity_verified: bool,
    source_of_evidence: str = "Network Policy Log",
) -> Tuple[Optional[str], str, float, str, bool]:
    """
    Evaluates a network event against active lab policy.
    Returns:
      (detected_category, severity, ai_confidence, ai_explanation, is_verified_event)
    """
    service_low = (service_or_domain or "").lower()
    matched_cat = None
    matched_kw = None

    for cat, keywords in PROHIBITED_SERVICE_KEYWORDS.items():
        if cat not in blocked_categories and network_mode == "NORMAL_LAB":
            # Always watch Gaming & VPN even in normal mode if explicitly restricted
            if cat not in ("Gaming", "Unauthorized VPN"):
                continue
        for kw in keywords:
            if kw in service_low:
                matched_cat = cat
                matched_kw = kw
                break
        if matched_cat:
            break

    if matched_cat:
        is_exam = network_mode == "EXAMINATION"
        is_restricted = network_mode == "RESTRICTED_OFFLINE"
        if is_exam or is_restricted or matched_cat == "Unauthorized VPN":
            severity = "Critical"
            confidence = 0.92
        elif matched_cat == "Gaming":
            severity = "High"
            confidence = 0.88
        else:
            severity = "Medium"
            confidence = 0.78

        explanation = (
            f"Rule match on keyword '{matched_kw}' under category '{matched_cat}' "
            f"while lab mode was '{network_mode}'. Evidence source: {source_of_evidence}. "
            + (
                "Identity was verified by auth source."
                if identity_verified
                else "Account identity was NOT verified; administrator review is required before attributing this event."
            )
        )
        is_verified = source_of_evidence.lower() not in ("demo", "simulated", "manual test")
        return matched_cat, severity, confidence, explanation, is_verified

    # Check high bandwidth anomaly during Examination or Restricted/Offline mode (advisory AI suspicion)
    if network_mode in ("EXAMINATION", "RESTRICTED_OFFLINE") and bandwidth_mbps >= 40.0:
        explanation = (
            f"Elevated bandwidth ({bandwidth_mbps:.1f} Mbps) observed during '{network_mode}' mode. "
            "This is an AI-assisted anomaly flag only (not proof of misconduct) and requires administrator review."
        )
        return "Unusual Bandwidth Activity", "Medium", 0.62, explanation, False

    return None, "Low", 0.0, "Activity appears consistent with configured academic policy.", False
