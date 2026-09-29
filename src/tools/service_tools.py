"""Service status and network incident lookups."""
from src.tools.data_access import load_data


def get_service_status(service_id: str) -> dict | None:
    """Return service record by ID."""
    return next((x for x in load_data("services.json") if x["service_id"] == service_id), None)


def check_network_incidents(service_id: str) -> list[dict]:
    """Find incidents matching service type, region, and active/monitoring state."""
    service = get_service_status(service_id)
    if service is None:
        return []
    return [
        incident for incident in load_data("network_incidents.json")
        if incident["service_type"] == service["service_type"]
        and incident["region"] == service["region"]
        and incident["status"] in {"active", "monitoring"}
    ]
