"""Complaint history and configured SLA lookups."""
from src.tools.data_access import load_data


def get_previous_complaints(customer_id: str, service_id: str | None = None) -> list[dict]:
    """Return complaints for a customer, optionally filtered by service."""
    return [
        x for x in load_data("complaints.json")
        if x["customer_id"] == customer_id
        and (service_id is None or x["service_id"] == service_id)
    ]


def check_sla(complaint_id: str) -> dict | None:
    """Return priority-based configured SLA targets; no breach calculation."""
    complaint = next((x for x in load_data("complaints.json") if x["complaint_id"] == complaint_id), None)
    if complaint is None:
        return None
    targets = load_data("sla_rules.json").get(complaint["priority"])
    if targets is None:
        return None
    return {"complaint_id": complaint_id, "priority": complaint["priority"],
            "status": complaint["status"], "created_on": complaint["created_on"],
            **targets, "note": "Configured targets only; breach is not calculated."}
