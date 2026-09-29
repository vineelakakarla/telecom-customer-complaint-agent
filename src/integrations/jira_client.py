"""Optional Jira REST adapter; dry-run is enabled by default."""
import os
import requests


def create_escalation_ticket(summary: str, description: str) -> dict:
    """Create Jira issue only when credentials exist and dry-run is disabled."""
    dry_run = os.getenv("JIRA_DRY_RUN", "true").lower() != "false"
    base = os.getenv("JIRA_BASE_URL", "").rstrip("/")
    email = os.getenv("JIRA_EMAIL", "")
    token = os.getenv("JIRA_API_TOKEN", "")
    project = os.getenv("JIRA_PROJECT_KEY", "")
    if dry_run or not all([base, email, token, project]):
        return {"mode": "demo", "ticket_key": "DEMO-ESCALATION",
                "message": "Demo escalation created; Jira was not contacted."}
    payload = {"fields": {
        "project": {"key": project},
        "summary": summary,
        "description": {"type": "doc", "version": 1, "content": [
            {"type": "paragraph", "content": [{"type": "text", "text": description}]}
        ]},
        "issuetype": {"name": "Task"}
    }}
    response = requests.post(f"{base}/rest/api/3/issue", json=payload,
                             auth=(email, token), timeout=20)
    response.raise_for_status()
    return {"mode": "jira", "ticket_key": response.json().get("key")}
