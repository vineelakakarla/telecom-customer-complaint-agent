from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from dotenv import load_dotenv

load_dotenv()

from src.models.schemas import ComplaintCreate, JiraConfirmation, CSRActions, ChatRequest
from src.tools.complaint_repository import (
    init_db, create_complaint, get_complaint, list_complaints, update_investigation,
    dashboard, save_jira, save_csr_action,
)
from src.workflows.complaint_graph import run_complaint_workflow
from src.integrations.jira_client import create_escalation_ticket, add_jira_comment

app = FastAPI(title='Telecom CSR Complaint Workspace API', version='4.0.0')
app.add_middleware(
    CORSMiddleware,
    allow_origins=['*'], allow_credentials=False, allow_methods=['*'], allow_headers=['*']
)


@app.on_event('startup')
def startup():
    init_db()


@app.get('/health')
def health():
    return {'status': 'ok', 'service': 'csr-complaints'}


@app.get('/dashboard')
def get_dashboard():
    return dashboard()


@app.get('/complaints')
def complaints(assigned_csr: str | None = None, category: str | None = None,
               priority: str | None = None, status: str | None = None, q: str | None = None):
    return list_complaints(assigned_csr, category, priority, status, q)


@app.get('/complaints/{complaint_id}')
def complaint_detail(complaint_id: str):
    item = get_complaint(complaint_id)
    if not item:
        raise HTTPException(404, 'Complaint not found')
    return item


@app.post('/complaints')
def register_complaint(payload: ComplaintCreate):
    if payload.priority.upper() not in {'LOW', 'MEDIUM', 'HIGH', 'URGENT'}:
        raise HTTPException(422, 'Priority must be LOW, MEDIUM, HIGH, or URGENT')
    # Registration deliberately does NOT call the AI. CSR must click Run Agent.
    return create_complaint(payload)


@app.post('/complaints/{complaint_id}/investigate')
def investigate_complaint(complaint_id: str):
    row = get_complaint(complaint_id)
    if not row:
        raise HTTPException(404, 'Complaint not found')
    if row.get('status') == 'Escalated':
        raise HTTPException(409, 'An escalated complaint cannot be investigated again.')
    try:
        result = run_complaint_workflow(row['complaint'], row['customer_id'], row['priority'])
        saved = update_investigation(
            complaint_id,
            result.get('category', 'other'),
            result,
            result.get('linked_complaints', []),
        )
        return saved
    except Exception as exc:
        raise HTTPException(500, f'Investigation failed: {exc}') from exc


@app.post('/complaints/{complaint_id}/csr-action')
def csr_action(complaint_id: str, payload: CSRActions):
    """Execute the CSR decision. This is the only post-investigation decision endpoint.

    Resolve       -> Resolved
    In Progress   -> In Progress
    Escalate      -> create Jira -> Escalated
    """
    row = get_complaint(complaint_id)
    if not row:
        raise HTTPException(404, 'Complaint not found')
    if not row.get('investigation'):
        raise HTTPException(409, 'Run the AI investigation before submitting a CSR decision.')
    if row.get('status') != 'Waiting For Approval':
        raise HTTPException(409, 'The complaint must be Waiting For Approval before the CSR submits a decision.')

    if payload.decision == 'resolve':
        saved = save_csr_action(
            complaint_id, 'resolve', payload.comment, payload.customer_response, 'Resolved'
        )
        return {'action': 'resolved', 'status': saved['status'], 'complaint': saved}

    if payload.decision == 'in_progress':
        saved = save_csr_action(
            complaint_id, 'in_progress', payload.comment, payload.customer_response, 'In Progress'
        )
        return {'action': 'in_progress', 'status': saved['status'], 'complaint': saved}

    # Escalation is performed as part of the same CSR submission.
    result = row.get('investigation') or {}
    description = (
        f"Customer: {row['customer_id']} / {row['customer_name']}\n"
        f"Contact: {row.get('contact_number', '')}\n"
        f"Priority: {row['priority']}\n"
        f"Complaint: {row['complaint']}\n"
        f"AI category: {result.get('category', row.get('category'))}\n"
        f"Issue type: {result.get('issue_type', '')}\n"
        f"Likely cause: {result.get('likely_cause', '')}\n"
        f"Findings: {'; '.join(result.get('findings', []))}\n"
        f"Recommended action: {result.get('recommended_action', '')}\n"
        f"Escalation reason: {result.get('escalation_reason', payload.comment or 'CSR approved escalation.')}\n"
        f"Customer response: {payload.customer_response or ''}\n"
    )
    try:
        ticket = create_escalation_ticket(
            f"{complaint_id} - {result.get('category', row.get('category', 'Complaint'))}",
            description,
            complaint=row,
        )
    except Exception as exc:
        # Keep the complaint in Waiting For Approval if Jira creation fails.
        raise HTTPException(502, f'Jira ticket creation failed; complaint remains Waiting For Approval: {exc}') from exc

    saved = save_csr_action(
        complaint_id, 'escalate', payload.comment, payload.customer_response, 'Waiting For Approval'
    )
    saved = save_jira(complaint_id, ticket)

    # If a real Jira issue was created, add the CSR's note as an internal comment.
    if ticket.get('mode') not in {'dry_run'} and ticket.get('ticket_key'):
        try:
            add_jira_comment(
                ticket['ticket_key'],
                payload.comment or 'Escalation approved by CSR.',
                public=False,
            )
        except Exception:
            # Jira creation succeeded; a secondary comment failure should not undo escalation.
            pass

    return {
        'action': 'escalated',
        'status': saved['status'],
        'ticket': ticket,
        'complaint': saved,
    }


# Kept for backwards compatibility with earlier UI builds. The new UI does not call it;
# escalation is now completed directly by the CSR decision submission above.
@app.post('/complaints/{complaint_id}/jira')
def legacy_jira_confirmation(complaint_id: str, payload: JiraConfirmation):
    row = get_complaint(complaint_id)
    if not row:
        raise HTTPException(404, 'Complaint not found')
    if not payload.confirmed:
        raise HTTPException(400, 'Use the CSR decision form to choose In Progress instead of escalation.')
    if row.get('status') != 'Waiting For Approval':
        raise HTTPException(409, 'Complaint must be Waiting For Approval before Jira escalation.')
    result = row.get('investigation') or {}
    description = (
        f"Customer: {row['customer_id']} / {row['customer_name']}\n"
        f"Priority: {row['priority']}\nComplaint: {row['complaint']}\n"
        f"AI category: {result.get('category', row.get('category'))}\n"
        f"Findings: {'; '.join(result.get('findings', []))}\n"
    )
    try:
        ticket = create_escalation_ticket(
            f"{complaint_id} - {result.get('category', row.get('category'))}",
            description,
            complaint=row,
        )
    except Exception as exc:
        raise HTTPException(502, f'Jira ticket creation failed: {exc}') from exc
    saved = save_jira(complaint_id, ticket)
    return {'created': True, 'ticket': ticket, 'complaint': saved}


@app.post('/chat')
def chat(req: ChatRequest):
    return run_complaint_workflow(req.message, req.customer_id, 'LOW')
