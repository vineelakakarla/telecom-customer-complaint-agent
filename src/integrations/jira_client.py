"""Jira integration for CSR-approved escalations.

Jira Service Management request creation is preferred when JIRA_SERVICE_DESK_ID and
JIRA_REQUEST_TYPE_ID are configured. Otherwise the adapter falls back to Jira's
platform issue endpoint. Keep JIRA_DRY_RUN=true until credentials are verified.
"""
import os
import requests


def _config():
    return {
        "dry_run": os.getenv("JIRA_DRY_RUN", "true").lower() != "false",
        "base": os.getenv("JIRA_BASE_URL", "").rstrip("/"),
        "email": os.getenv("JIRA_EMAIL", ""),
        "token": os.getenv("JIRA_API_TOKEN", ""),
        "project": os.getenv("JIRA_PROJECT_KEY", ""),
        "service_desk_id": os.getenv("JIRA_SERVICE_DESK_ID", ""),
        "request_type_id": os.getenv("JIRA_REQUEST_TYPE_ID", ""),
    }


def _auth(cfg):
    return (cfg["email"], cfg["token"])


def _discover_jsm_ids(cfg):
    """Discover the service desk and generic Complaint request type from the project key."""
    service_desk_id = cfg["service_desk_id"]
    request_type_id = cfg["request_type_id"]
    if not service_desk_id and cfg["project"]:
        response = requests.get(
            f"{cfg['base']}/rest/servicedeskapi/servicedesk/projectKey:{cfg['project']}",
            auth=_auth(cfg), headers={"Accept": "application/json"}, timeout=20,
        )
        response.raise_for_status()
        service_desk_id = str(response.json().get("id", ""))
    if service_desk_id and not request_type_id:
        name = os.getenv("JIRA_REQUEST_TYPE_NAME", "Complaint")
        response = requests.get(
            f"{cfg['base']}/rest/servicedeskapi/servicedesk/{service_desk_id}/requesttype",
            params={"searchQuery": name, "limit": 50, "includeHiddenRequestTypesInSearch": "true"},
            auth=_auth(cfg), headers={"Accept": "application/json"}, timeout=20,
        )
        response.raise_for_status()
        values = response.json().get("values", [])
        exact = next((x for x in values if str(x.get("name", "")).strip().lower() == name.strip().lower()), None)
        selected = exact or (values[0] if values else None)
        request_type_id = str(selected.get("id")) if selected else ""
    return service_desk_id, request_type_id


def _get_request_type_fields(cfg, service_desk_id, request_type_id):
    response = requests.get(
        f"{cfg['base']}/rest/servicedeskapi/servicedesk/{service_desk_id}/requesttype/{request_type_id}/field",
        auth=_auth(cfg), headers={"Accept": "application/json"}, timeout=20,
    )
    response.raise_for_status()
    return response.json().get("requestTypeFields", [])


def create_escalation_ticket(summary: str, description: str, complaint: dict | None = None) -> dict:
    cfg = _config()
    if cfg["dry_run"] or not all([cfg["base"], cfg["email"], cfg["token"], cfg["project"]]):
        return {"mode": "dry_run", "ticket_key": "DRY-RUN-ESCALATION", "message": "Dry-run mode: Jira was not contacted."}

    # Preferred path for the Jira Service Management project/request type.
    service_desk_id, request_type_id = _discover_jsm_ids(cfg)
    if service_desk_id and request_type_id:
        fields = {"summary": summary, "description": description}
        fields_meta = _get_request_type_fields(cfg, service_desk_id, request_type_id)
        values_by_name = {
            "customer id": (complaint or {}).get("customer_id"),
            "customer name": (complaint or {}).get("customer_name"),
            "complaint category": (complaint or {}).get("category"),
            "category": (complaint or {}).get("category"),
            "priority": (complaint or {}).get("priority"),
            "escalation reason": ((complaint or {}).get("investigation") or {}).get("escalation_reason"),
            "previous complaints": ", ".join((complaint or {}).get("linked_complaints") or []),
            "previous same-category complaints": ", ".join((complaint or {}).get("linked_complaints") or []),
        }
        explicit_mappings = {
            os.getenv("JIRA_FIELD_CUSTOMER_ID", ""): (complaint or {}).get("customer_id"),
            os.getenv("JIRA_FIELD_CATEGORY", ""): (complaint or {}).get("category"),
            os.getenv("JIRA_FIELD_PRIORITY", ""): (complaint or {}).get("priority"),
            os.getenv("JIRA_FIELD_ESCALATION_REASON", ""): ((complaint or {}).get("investigation") or {}).get("escalation_reason"),
        }
        for field in fields_meta:
            field_id = field.get("fieldId")
            name = str(field.get("name", "")).strip().lower()
            if field_id in {"summary", "description"}:
                continue
            value = explicit_mappings.get(field_id)
            if value is None:
                value = values_by_name.get(name)
            if value is not None:
                fields[field_id] = value
        # The request type may require fields not represented above. Jira will return
        # a precise validation error; the UI surfaces it to the CSR rather than creating
        # a misleading local success record.
        payload = {
            "serviceDeskId": service_desk_id,
            "requestTypeId": request_type_id,
            "requestFieldValues": fields,
        }
        response = requests.post(
            f"{cfg['base']}/rest/servicedeskapi/request",
            json=payload, auth=_auth(cfg), headers={"Accept": "application/json"}, timeout=20,
        )
        response.raise_for_status()
        body = response.json()
        return {"mode": "jira_service_management", "ticket_key": body.get("issueKey"), "issue_id": body.get("issueId"), "service_desk_id": service_desk_id, "request_type_id": request_type_id, "raw": body}

    # Fallback for Jira projects where the REST issue endpoint is the configured route.
    payload = {"fields": {
        "project": {"key": cfg["project"]},
        "summary": summary,
        "description": {"type": "doc", "version": 1, "content": [
            {"type": "paragraph", "content": [{"type": "text", "text": description}]}
        ]},
        "issuetype": {"name": os.getenv("JIRA_ISSUE_TYPE_NAME", "Task")}
    }}
    response = requests.post(
        f"{cfg['base']}/rest/api/3/issue", json=payload,
        auth=_auth(cfg), headers={"Accept": "application/json"}, timeout=20,
    )
    response.raise_for_status()
    body = response.json()
    return {"mode": "jira_platform", "ticket_key": body.get("key"), "issue_id": body.get("id")}


def add_jira_comment(issue_key: str | None, body: str, public: bool = False) -> dict:
    cfg = _config()
    if cfg["dry_run"] or not issue_key or not all([cfg["base"], cfg["email"], cfg["token"]]):
        return {"mode": "dry_run", "commented": False}
    payload = {
        "body": {"type": "doc", "version": 1, "content": [
            {"type": "paragraph", "content": [{"type": "text", "text": body}]}
        ]},
        "properties": []
    }
    # Public/internal visibility for JSM comments can vary by account permissions.
    if public:
        payload["properties"] = [{"key": "sd.public.comment", "value": {"internal": False}}]
    else:
        payload["properties"] = [{"key": "sd.public.comment", "value": {"internal": True}}]
    response = requests.post(
        f"{cfg['base']}/rest/api/3/issue/{issue_key}/comment",
        json=payload, auth=_auth(cfg), headers={"Accept": "application/json"}, timeout=20,
    )
    response.raise_for_status()
    return {"mode": "jira", "commented": True, "id": response.json().get("id")}
