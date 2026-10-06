"""SQLite persistence for the manual CSR complaint workflow."""
import json
import os
import sqlite3
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

from src.tools.data_access import ROOT, load_data

DB_PATH = Path(os.getenv("DATABASE_PATH", str(ROOT / "data" / "complaints.db")))
DB_PATH.parent.mkdir(parents=True, exist_ok=True)

STATUS_VALUES = {"Open", "In Progress", "Resolved", "Escalated", "Waiting For Approval"}
CATEGORY_VALUES = {
    "billing", "account", "network_connectivity", "service_activation",
    "roaming", "previous_complaint", "other", "unknown"
}

DEMO_CUSTOMERS = [
    ("CUST001", "Arun Kumar", "+91-9000000001"), ("CUST002", "Priya Sharma", "+91-9000000002"),
    ("CUST003", "Maya Rao", "+91-9000000003"), ("CUST004", "Rahul Mehta", "+91-9000000004"),
    ("CUST005", "Sneha Reddy", "+91-9000000005"), ("CUST006", "Vikram Singh", "+91-9000000006"),
    ("CUST007", "Ananya Iyer", "+91-9000000007"), ("CUST008", "Karan Patel", "+91-9000000008"),
    ("CUST009", "Neha Joshi", "+91-9000000009"), ("CUST010", "Rohit Verma", "+91-9000000010"),
    ("CUST011", "Divya Nair", "+91-9000000011"), ("CUST012", "Sanjay Rao", "+91-9000000012"),
]

CATEGORY_CASES = {
    "billing": [
        "Bill is much higher than expected this month",
        "I was charged twice for the same service",
        "My discount disappeared from the latest invoice",
        "Why is my data usage charge so high?",
        "There is a payment on my bill that I do not recognize",
        "My monthly invoice contains an unexpected charge",
    ],
    "account": [
        "I cannot update the email address on my account",
        "Please change the contact number linked to my account",
        "My account details are showing incorrect information",
        "I am unable to access my customer account",
        "My account is blocked",
        "I need help updating my customer profile",
    ],
    "network_connectivity": [
        "My internet has been down since yesterday",
        "Mobile data is very slow in my area",
        "Calls are dropping repeatedly",
        "WiFi keeps disconnecting every few minutes",
        "There is no signal at my location",
        "My broadband connection is unstable",
    ],
    "service_activation": [
        "My new broadband service is still not active",
        "I upgraded my plan but the new service is not active",
        "SIM activation is still pending",
        "The requested service was not activated on the promised date",
        "My new connection installation is delayed",
        "My replacement SIM has not been activated",
    ],
    "roaming": [
        "Roaming is not working while I am travelling",
        "I was charged unexpectedly while roaming",
        "International calls are failing",
        "Mobile data stopped working after I arrived abroad",
        "I cannot use my phone while overseas",
    ],
    "previous_complaint": [
        "I already complained twice and the issue is still not fixed",
        "This is my third complaint about the same problem",
        "Nobody has responded to my earlier complaint",
        "I keep contacting support for the same issue",
        "The issue from my previous complaint is still unresolved",
    ],
    "other": [
        "I need help with a telecom service issue",
        "I have a general question about my service",
        "I need help with my telecom account",
        "I am not sure which telecom team should handle my issue",
    ],
}
PRIORITIES = ["LOW", "MEDIUM", "HIGH", "URGENT"]


def connect():
    c = sqlite3.connect(DB_PATH)
    c.row_factory = sqlite3.Row
    return c


def _record(r):
    if not r:
        return None
    d = dict(r)
    for key, empty in (("investigation", {}), ("linked_complaints", []), ("jira_ticket", None), ("comments", [])):
        raw = d.get(key)
        try:
            d[key] = json.loads(raw) if raw else empty
        except (TypeError, json.JSONDecodeError):
            d[key] = empty
    return d


def _append_comment_in_connection(c, cid, body, author="AI Agent", kind="internal"):
    row = c.execute("SELECT comments FROM complaints WHERE complaint_id=?", (cid,)).fetchone()
    comments = []
    if row and row[0]:
        try:
            comments = json.loads(row[0])
        except json.JSONDecodeError:
            comments = []
    comments.append({
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "author": author,
        "kind": kind,
        "body": body,
    })
    c.execute("UPDATE complaints SET comments=?, updated_at=? WHERE complaint_id=?",
              (json.dumps(comments), datetime.now(timezone.utc).isoformat(), cid))
    return comments


def _seed_demo_complaints(c, target_count=80):
    """Create realistic raw complaints only; no AI investigation is pre-generated."""
    current = c.execute("SELECT COUNT(*) FROM complaints").fetchone()[0]
    if current >= target_count:
        return
    categories = list(CATEGORY_CASES.keys())
    existing_ids = {r[0] for r in c.execute("SELECT complaint_id FROM complaints").fetchall()}
    start_no = 4
    added = 0
    for idx in range(start_no, target_count + 1):
        complaint_id = f"CMP{idx:03d}"
        if complaint_id in existing_ids:
            continue
        customer_id, customer_name, phone = DEMO_CUSTOMERS[(idx - start_no) % len(DEMO_CUSTOMERS)]
        category = categories[(idx - start_no) % len(categories)]
        complaint = CATEGORY_CASES[category][(idx - start_no) % len(CATEGORY_CASES[category])]

        # Deliberate raw test scenarios: these contain no AI result, but give the CSR
        # reproducible tickets that should exercise network-outage and repeat-complaint
        # escalation paths when the agent is run manually.
        if idx in {10, 25, 40, 55, 70}:
            customer_id, customer_name, phone = DEMO_CUSTOMERS[0]  # CUST001 / HYD broadband
            category = "network_connectivity"
            complaint = "My internet has been down for three days and I already contacted support."
        elif idx in {18, 36, 54, 72}:
            customer_id, customer_name, phone = DEMO_CUSTOMERS[0]
            category = "previous_complaint"
            complaint = "I already complained twice and the same internet issue is still not fixed."
        priority = PRIORITIES[(idx * 3) % len(PRIORITIES)]
        created = (datetime(2026, 9, 29, tzinfo=timezone.utc) - timedelta(days=(idx * 3) % 45, hours=idx % 8)).isoformat()
        # Raw tickets are deliberately Open. A few historical records are Resolved, but
        # they contain no AI result, no fake escalation, and no fake Jira ticket.
        status = "Resolved" if idx % 17 == 0 else "Open"
        values = (
            complaint_id, customer_id, customer_name, phone, priority, complaint,
            "unknown", status, "CSR-001", created, "{}", "[]", None,
            None, None, None, None, "[]"
        )
        c.execute(
            "INSERT INTO complaints (complaint_id,customer_id,customer_name,contact_number,priority,complaint,category,status,assigned_csr,created_at,investigation,linked_complaints,jira_ticket,csr_decision,csr_comment,customer_response,updated_at,comments) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            values,
        )
        added += 1
        if current + added >= target_count:
            break


def _reset_legacy_ai_data(c):
    """Clean legacy automatic-investigation/escalation data and prevent orphan escalations."""
    c.execute("CREATE TABLE IF NOT EXISTS app_meta (key TEXT PRIMARY KEY, value TEXT)")
    done = c.execute("SELECT value FROM app_meta WHERE key='manual_agent_reset_v2' ").fetchone()
    if not done:
        # Existing seed data may contain AI-generated fields from v1-v4. Clear those fields so
        # every ticket must be deliberately investigated by the CSR.
        c.execute("""UPDATE complaints SET
            category='unknown',
            status=CASE WHEN status='Resolved' THEN 'Resolved' ELSE 'Open' END,
            investigation='{}', linked_complaints='[]', jira_ticket=NULL,
            csr_decision=NULL, csr_comment=NULL, customer_response=NULL,
            updated_at=NULL, comments='[]'
        """)
        c.execute("INSERT OR REPLACE INTO app_meta(key,value) VALUES('manual_agent_reset_v2','done')")

    # A complaint must never be shown as Escalated unless this application has a real
    # Jira issue key stored for it. Older/demo versions could have stored Escalated
    # without a Jira issue (especially when dry-run mode was enabled). Reset those
    # orphan escalations to Open so the CSR can deliberately investigate them again.
    rows = c.execute("SELECT complaint_id, jira_ticket FROM complaints WHERE status='Escalated'").fetchall()
    repaired = 0
    for complaint_id, raw_ticket in rows:
        real_ticket_key = None
        try:
            ticket = json.loads(raw_ticket) if raw_ticket else {}
            if isinstance(ticket, dict) and ticket.get('ticket_key') and ticket.get('mode') != 'dry_run':
                real_ticket_key = ticket.get('ticket_key')
        except (TypeError, json.JSONDecodeError):
            pass
        if not real_ticket_key:
            c.execute("""UPDATE complaints SET
                status='Open', jira_ticket=NULL, csr_decision=NULL,
                csr_comment=NULL, customer_response=NULL, updated_at=NULL
                WHERE complaint_id=?""", (complaint_id,))
            repaired += 1
    if repaired:
        c.execute("INSERT OR REPLACE INTO app_meta(key,value) VALUES('orphan_escalation_repair_v1',?)",
                  (str(repaired),))


def init_db():
    with connect() as c:
        c.execute('''CREATE TABLE IF NOT EXISTS complaints (
          complaint_id TEXT PRIMARY KEY, customer_id TEXT, customer_name TEXT, contact_number TEXT,
          priority TEXT, complaint TEXT, category TEXT, status TEXT, assigned_csr TEXT, created_at TEXT,
          investigation TEXT, linked_complaints TEXT, jira_ticket TEXT,
          csr_decision TEXT, csr_comment TEXT, customer_response TEXT, updated_at TEXT, comments TEXT)''')
        existing_cols = {r[1] for r in c.execute("PRAGMA table_info(complaints)").fetchall()}
        for col, ddl in {
            "csr_decision": "TEXT", "csr_comment": "TEXT", "customer_response": "TEXT",
            "updated_at": "TEXT", "comments": "TEXT",
        }.items():
            if col not in existing_cols:
                c.execute(f"ALTER TABLE complaints ADD COLUMN {col} {ddl}")
        count = c.execute("SELECT COUNT(*) FROM complaints").fetchone()[0]
        if count == 0:
            customers = {x['customer_id']: x for x in load_data('customers.json')}
            for x in load_data('complaints.json'):
                cust = customers.get(x['customer_id'], {})
                c.execute(
                    """INSERT INTO complaints
                    (complaint_id,customer_id,customer_name,contact_number,priority,complaint,category,status,assigned_csr,created_at,investigation,linked_complaints,jira_ticket,csr_decision,csr_comment,customer_response,updated_at,comments)
                    VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                    (
                        x['complaint_id'], x['customer_id'], cust.get('name', 'Demo Customer'), 'Not provided',
                        str(x.get('priority', 'LOW')).upper(), x['description'], 'unknown', 'Open', 'CSR-001',
                        x.get('created_on', datetime.now().date().isoformat()), '{}', '[]', None, None, None, None, None, '[]'
                    ),
                )
        _reset_legacy_ai_data(c)
        _seed_demo_complaints(c, target_count=80)


def list_complaints(assigned_csr=None, category=None, priority=None, status=None, q=None):
    sql = "SELECT * FROM complaints WHERE 1=1"
    args = []
    for col, val in [('assigned_csr', assigned_csr), ('category', category), ('priority', priority), ('status', status)]:
        if val and val != 'All':
            sql += f" AND {col}=?"
            args.append(val)
    if q:
        sql += " AND (complaint_id LIKE ? OR customer_id LIKE ? OR customer_name LIKE ? OR complaint LIKE ?)"
        args += [f'%{q}%'] * 4
    sql += " ORDER BY created_at DESC, complaint_id DESC"
    with connect() as c:
        return [_record(r) for r in c.execute(sql, args).fetchall()]


def get_complaint(cid):
    with connect() as c:
        return _record(c.execute("SELECT * FROM complaints WHERE complaint_id=?", (cid,)).fetchone())


def create_complaint(payload):
    cid = 'CMP-' + uuid.uuid4().hex[:8].upper()
    now = datetime.now(timezone.utc).isoformat()
    row = {
        "complaint_id": cid, "customer_id": payload.customer_id.strip().upper(),
        "customer_name": payload.customer_name.strip(), "contact_number": payload.contact_number.strip(),
        "priority": (payload.priority or 'LOW').upper(), "complaint": payload.complaint.strip(),
        "category": "unknown", "status": "Open", "assigned_csr": payload.assigned_csr or os.getenv('DEFAULT_CSR_ID', 'CSR-001'),
        "created_at": now, "investigation": {}, "linked_complaints": [], "jira_ticket": None,
        "csr_decision": None, "csr_comment": None, "customer_response": None, "updated_at": now,
        "comments": [{"timestamp": now, "author": payload.assigned_csr or os.getenv('DEFAULT_CSR_ID', 'CSR-001'), "kind": "system", "body": "Complaint created. AI investigation has not been run."}],
    }
    with connect() as c:
        c.execute(
            """INSERT INTO complaints
            (complaint_id,customer_id,customer_name,contact_number,priority,complaint,category,status,assigned_csr,created_at,investigation,linked_complaints,jira_ticket,csr_decision,csr_comment,customer_response,updated_at,comments)
            VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            tuple(json.dumps(row[k]) if k in ('investigation','linked_complaints','jira_ticket','comments') else row[k] for k in (
                'complaint_id','customer_id','customer_name','contact_number','priority','complaint','category','status','assigned_csr','created_at','investigation','linked_complaints','jira_ticket','csr_decision','csr_comment','customer_response','updated_at','comments'
            )),
        )
    return row


def update_investigation(cid, category, result, linked):
    """Persist investigation, add the agent comment, and move the ticket to approval."""
    now = datetime.now(timezone.utc).isoformat()
    result = dict(result)
    comment_lines = [
        f"AI investigation completed. Category: {result.get('issue_type') or category or 'Unknown'}.",
        f"Summary: {result.get('summary') or 'Investigation result prepared for CSR review.'}",
        f"Likely cause: {result.get('likely_cause') or 'Not verified; CSR review required.'}",
        f"Recommended action: {result.get('recommended_action') or 'CSR review required.'}",
    ]
    with connect() as c:
        c.execute("UPDATE complaints SET category=?, status='Waiting For Approval', investigation=?, linked_complaints=?, updated_at=? WHERE complaint_id=?",
                  (category, json.dumps(result), json.dumps(linked), now, cid))
        _append_comment_in_connection(c, cid, "\n".join(comment_lines), author="AI Agent", kind="investigation")
    return get_complaint(cid)


def save_csr_action(cid, decision, comment, customer_response, status):
    now = datetime.now(timezone.utc).isoformat()
    decision_labels = {"resolve": "Resolve", "in_progress": "Move to In Progress", "escalate": "Escalate"}
    body = f"CSR decision: {decision_labels.get(decision, decision)}."
    if comment:
        body += f" Internal note: {comment}"
    if customer_response:
        body += f" Customer response: {customer_response}"
    with connect() as c:
        c.execute("UPDATE complaints SET csr_decision=?, csr_comment=?, customer_response=?, status=?, updated_at=? WHERE complaint_id=?",
                  (decision, comment, customer_response, status, now, cid))
        _append_comment_in_connection(c, cid, body, author="CSR", kind="csr_action")
    return get_complaint(cid)


def save_jira(cid, ticket):
    now = datetime.now(timezone.utc).isoformat()
    ticket_key = ticket.get('ticket_key') if ticket else None
    body = f"Escalation approved. Jira ticket: {ticket_key or 'created'}."
    if ticket and ticket.get('mode') == 'dry_run':
        body += " Jira dry-run mode is enabled; no external Jira issue was created."
    # Escalated is a real final status only when Jira returned an actual issue key.
    # Dry-run mode must never make the complaint look escalated because no Jira ticket exists.
    real_ticket_created = bool(
        ticket and ticket.get('ticket_key') and ticket.get('mode') != 'dry_run'
    )
    next_status = 'Escalated' if real_ticket_created else 'Waiting For Approval'
    with connect() as c:
        c.execute("UPDATE complaints SET jira_ticket=?, status=?, updated_at=? WHERE complaint_id=?",
                  (json.dumps(ticket), next_status, now, cid))
        _append_comment_in_connection(c, cid, body, author="CSR / Jira", kind="escalation")
    return get_complaint(cid)


def dashboard():
    rows = list_complaints()
    statuses = {s: sum(r['status'] == s for r in rows) for s in STATUS_VALUES}
    categories = {}
    for r in rows:
        k = r['category'] or 'unknown'
        d = categories.setdefault(k, {"total": 0, **{s: 0 for s in STATUS_VALUES}})
        d['total'] += 1
        d[r['status']] = d.get(r['status'], 0) + 1
    return {"total": len(rows), "statuses": statuses, "by_category": categories}


def update_status(cid, status):
    if status not in STATUS_VALUES:
        raise ValueError(f'Unsupported status: {status}')
    now = datetime.now(timezone.utc).isoformat()
    with connect() as c:
        c.execute("UPDATE complaints SET status=?, updated_at=? WHERE complaint_id=?", (status, now, cid))
    return get_complaint(cid)
