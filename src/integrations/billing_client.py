"""HTTP adapter for Project 1 billing investigation."""
import os
import requests


def investigate_billing(customer_id: str, complaint: str) -> dict:
    """Call Project 1 if configured; otherwise return a labeled demo result."""
    base = os.getenv("PROJECT1_BILLING_API_URL", "").strip()
    path = os.getenv("PROJECT1_BILLING_API_PATH", "/billing/investigate")
    if not base:
        return {"mode": "demo_mock",
                "finding": "Project 1 billing agent is not connected yet.",
                "evidence": ["PROJECT1_BILLING_API_URL is not configured."],
                "recommended_action": "Connect Project 1 and repeat the investigation."}
    response = requests.post(
        f"{base.rstrip('/')}/{path.lstrip('/')}",
        json={"customer_id": customer_id, "complaint": complaint},
        timeout=float(os.getenv("PROJECT1_TIMEOUT_SECONDS", "20")),
    )
    response.raise_for_status()
    result = response.json()
    result.setdefault("mode", "project1_api")
    return result
