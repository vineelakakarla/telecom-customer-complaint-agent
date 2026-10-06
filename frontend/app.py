"""CSR dashboard and manual complaint investigation workspace."""
import os
import html
import requests
import pandas as pd
import plotly.express as px
import streamlit as st
from dotenv import load_dotenv

load_dotenv()
API = os.getenv("COMPLAINT_API_URL", "http://localhost:8000").rstrip("/")
DEFAULT_CSR = os.getenv("DEFAULT_CSR_ID", "CSR-001")

st.set_page_config(
    page_title="Telecom Care | CSR Workspace",
    page_icon="📡",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');
html, body, [class*="css"], .stApp { font-family: Inter, Arial, sans-serif; }
.stApp { background:#f5f7fb; color:#172033; }
.block-container { max-width:1480px; padding-top:1.25rem; padding-bottom:2.5rem; }
[data-testid="stSidebar"] { background:#10213e; }
[data-testid="stSidebar"] * { color:#f6f8fc !important; }
.hero { background:linear-gradient(110deg,#10213e,#275dad 70%,#1596b8); color:#fff; padding:1.35rem 1.55rem; border-radius:18px; margin-bottom:1.15rem; }
.hero h1 { color:#fff; margin:0; font-size:1.85rem; font-weight:700; }
.hero p { color:#eaf2ff; margin:.35rem 0 0; font-size:.95rem; }
.kpi { background:#fff; border:1px solid #e1e7ef; border-radius:14px; padding:1rem 1.1rem; min-height:105px; box-shadow:0 2px 8px rgba(16,33,62,.04); }
.kpi .label { color:#66758b; font-size:.82rem; font-weight:600; }.kpi .value { color:#14213d; font-size:1.85rem; font-weight:700; margin-top:.35rem; }.kpi .sub { color:#8490a2; font-size:.76rem; margin-top:.15rem; }
.detail-card,.section-card { background:#fff; border:1px solid #dfe6ef; border-radius:12px; padding:1rem 1.1rem; box-shadow:0 1px 5px rgba(16,33,62,.025); }
.detail-label { color:#68778c; font-size:.78rem; font-weight:600; margin-bottom:.35rem; }
.detail-value { color:#17233d; font-size:1.03rem; line-height:1.45; font-weight:650; overflow-wrap:anywhere; word-break:break-word; }
.detail-body { color:#25324a; font-size:.95rem; line-height:1.65; white-space:pre-wrap; overflow-wrap:anywhere; word-break:break-word; }
.complaint-card { padding:1.25rem 1.3rem; }
.complaint-text { color:#1f2b42; font-size:1rem; line-height:1.7; white-space:pre-wrap; overflow-wrap:anywhere; word-break:break-word; }
.ticket-header { background:#fff; border:1px solid #dfe6ef; border-radius:16px; padding:1.2rem 1.35rem; margin:.35rem 0 1rem; box-shadow:0 2px 8px rgba(16,33,62,.035); }
.ticket-title-row { display:flex; align-items:flex-start; justify-content:space-between; gap:1rem; }
.ticket-id { color:#17233d; font-size:1.65rem; line-height:1.15; font-weight:700; }
.ticket-customer { color:#5f6f84; font-size:.95rem; margin-top:.35rem; }
.ticket-badges { display:flex; align-items:center; gap:.5rem; flex-wrap:wrap; justify-content:flex-end; }
.badge { display:inline-block; padding:.4rem .72rem; border-radius:999px; font-size:.76rem; line-height:1; font-weight:700; border:1px solid transparent; white-space:nowrap; }
.status-open { background:#eef4ff;color:#2458a6;border-color:#cdddf8; }.status-in-progress { background:#edf4ff;color:#315f9f;border-color:#cfdef3; }.status-resolved { background:#edf8f1;color:#26734d;border-color:#cce8d8; }.status-escalated { background:#fff1ed;color:#b5472d;border-color:#f2c8bc; }.status-waiting { background:#fff7df;color:#8a6400;border-color:#ecd99a; }.priority-badge { background:#f2f4f8;color:#3c4658;border-color:#dfe4eb; }
.ticket-row { background:#fff; border:1px solid #dfe6ef; border-radius:12px; padding:.9rem 1rem; margin-bottom:.65rem; }
.ticket-row-id { font-weight:700;color:#17233d;font-size:.98rem; }.ticket-row-meta { color:#66758b;font-size:.82rem;margin-top:.28rem; }.ticket-row-complaint { color:#25324a;font-size:.9rem;margin-top:.42rem;white-space:nowrap;overflow:hidden;text-overflow:ellipsis; }
.action-card { background:#fff; border:1px solid #dfe6ef; border-radius:14px; padding:1rem 1.1rem; margin-top:1rem; }.action-note { color:#66758b;font-size:.83rem;margin-bottom:.65rem; }
.comment-card { border-left:4px solid #b8c7dd; background:#fff; border-top:1px solid #e1e7ef; border-right:1px solid #e1e7ef; border-bottom:1px solid #e1e7ef; border-radius:9px; padding:.8rem 1rem; margin:.55rem 0; }
.comment-head { display:flex; justify-content:space-between; gap:1rem; color:#5f6f84; font-size:.78rem; font-weight:600; margin-bottom:.35rem; }
.comment-body { color:#25324a; font-size:.9rem; line-height:1.55; white-space:pre-wrap; overflow-wrap:anywhere; }
.info-strip { background:#eef5ff; border:1px solid #d2e2fb; color:#284d7e; border-radius:10px; padding:.8rem 1rem; font-size:.88rem; line-height:1.5; }
</style>
""", unsafe_allow_html=True)


def api(method, path, **kwargs):
    response = requests.request(method, f"{API}{path}", timeout=120, **kwargs)
    response.raise_for_status()
    return response.json()


def show_api_error(exc):
    st.error(f"Could not reach the complaint API at {API}. Confirm FastAPI is running. Details: {exc}")


def pretty(value):
    if value in (None, "", "unknown"):
        return "Not classified"
    return str(value).replace("_", " ").title()


def esc(value):
    return html.escape(str(value if value not in (None, "") else "—"))


def render_header(title, subtitle):
    st.markdown(f'<div class="hero"><h1>{esc(title)}</h1><p>{esc(subtitle)}</p></div>', unsafe_allow_html=True)


def status_badge(status):
    cls = {
        "Open": "open",
        "In Progress": "in-progress",
        "Resolved": "resolved",
        "Escalated": "escalated",
        "Waiting For Approval": "waiting",
    }.get(status, "open")
    return f'<span class="badge status-{cls}">{esc(status)}</span>'


def render_long_card(label, value, css_class="detail-body"):
    st.markdown(
        f'<div class="detail-card"><div class="detail-label">{esc(label)}</div><div class="{css_class}">{esc(value)}</div></div>',
        unsafe_allow_html=True,
    )


def render_comments(comments):
    if not comments:
        st.caption("No comments yet.")
        return
    for idx, comment in enumerate(reversed(comments), 1):
        author = comment.get("author", "System")
        kind = pretty(comment.get("kind", "internal"))
        timestamp = comment.get("timestamp", "")
        body = comment.get("body", "")
        st.markdown(
            f'<div class="comment-card"><div class="comment-head"><span>{esc(author)} · {esc(kind)}</span><span>{esc(timestamp)}</span></div><div class="comment-body">{esc(body)}</div></div>',
            unsafe_allow_html=True,
        )


with st.sidebar:
    st.markdown("# 📡 Telecom Care")
    st.caption("CSR complaint workspace")
    st.markdown("---")
    page = st.radio("Navigation", ["Dashboard", "List of complaints"], label_visibility="collapsed")
    st.markdown("---")
    csr = st.text_input("Assigned CSR", value=DEFAULT_CSR)
    st.caption("AI investigation is always started manually from a ticket.")

# ---------------------------------------------------------------------------
# Dashboard
# ---------------------------------------------------------------------------
if page == "Dashboard":
    render_header("Customer Care Dashboard", "Operational view of complaint volume, status and category distribution")
    try:
        d = api("GET", "/dashboard")
        statuses = d.get("statuses", {})
        total = d.get("total", 0)
        status_order = ["Open", "In Progress", "Resolved", "Escalated", "Waiting For Approval"]
        cards = [
            ("Total tickets", total, "All complaints"),
            ("Open", statuses.get("Open", 0), "New / active tickets"),
            ("In Progress", statuses.get("In Progress", 0), "CSR working on the issue"),
            ("Resolved", statuses.get("Resolved", 0), "Completed complaints"),
            ("Escalated", statuses.get("Escalated", 0), "CSR-approved Jira escalation"),
        ]
        cols = st.columns(5)
        for col, (label, value, sub) in zip(cols, cards):
            col.markdown(f'<div class="kpi"><div class="label">{esc(label)}</div><div class="value">{value:,}</div><div class="sub">{esc(sub)}</div></div>', unsafe_allow_html=True)

        st.write("")
        status_frame = pd.DataFrame([{"Status": s, "Tickets": statuses.get(s, 0)} for s in status_order])
        left, right = st.columns([1.05, 1.7])
        with left:
            fig = px.pie(status_frame, names="Status", values="Tickets", hole=.55, title="Status distribution")
            fig.update_layout(margin=dict(l=10, r=10, t=55, b=10), legend_title_text="")
            st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})
        with right:
            fig = px.bar(status_frame, x="Status", y="Tickets", text="Tickets", title="Tickets by status")
            fig.update_layout(margin=dict(l=10, r=10, t=55, b=10), xaxis_title="", yaxis_title="Tickets")
            fig.update_traces(textposition="outside")
            st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})

        st.subheader("Complaint category breakdown")
        breakdown = d.get("by_category", {})
        if breakdown:
            category_rows = []
            for category, values in breakdown.items():
                category_rows.append({
                    "Category": pretty(category),
                    "Total": values.get("total", 0),
                    "Open": values.get("Open", 0),
                    "In Progress": values.get("In Progress", 0),
                    "Resolved": values.get("Resolved", 0),
                    "Escalated": values.get("Escalated", 0),
                    "Waiting For Approval": values.get("Waiting For Approval", 0),
                })
            category_frame = pd.DataFrame(category_rows).sort_values("Total", ascending=False)
            chart_data = category_frame.melt(
                id_vars="Category",
                value_vars=["Open", "In Progress", "Resolved", "Escalated", "Waiting For Approval"],
                var_name="Status",
                value_name="Tickets",
            )
            fig = px.bar(
                chart_data, x="Category", y="Tickets", color="Status", barmode="stack",
                text_auto=True, title="Tickets by complaint category and status",
            )
            fig.update_layout(margin=dict(l=10, r=10, t=55, b=10), xaxis_title="", yaxis_title="Tickets", legend_title="")
            st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})
            st.dataframe(category_frame, use_container_width=True, hide_index=True)
        else:
            st.info("No complaints are currently available.")
    except Exception as exc:
        show_api_error(exc)

# ---------------------------------------------------------------------------
# Complaint list + manual investigation + CSR decision
# ---------------------------------------------------------------------------
else:
    render_header("Complaint Management", "Open a ticket, run the AI manually, review the investigation, then submit the CSR decision")

    with st.expander("＋ Create new complaint", expanded=False):
        st.caption("Creating a complaint does not invoke the AI. The CSR decides when to run the investigation.")
        with st.form("new_complaint_form", clear_on_submit=True):
            a, b = st.columns(2)
            cust_id = a.text_input("Customer ID *", placeholder="CUST002")
            cust_name = b.text_input("Customer name *", placeholder="Customer full name")
            contact = a.text_input("Contact number *", placeholder="+91 ...")
            priority = b.selectbox("Priority", ["LOW", "MEDIUM", "HIGH", "URGENT"], index=0)
            complaint_text = st.text_area("Complaint description *", height=140, placeholder="Describe the issue as reported by the customer...")
            submitted = st.form_submit_button("Create complaint", type="primary", use_container_width=True)
        if submitted:
            if not all([cust_id.strip(), cust_name.strip(), contact.strip(), complaint_text.strip()]):
                st.warning("Please complete all required fields.")
            else:
                try:
                    created = api("POST", "/complaints", json={
                        "customer_id": cust_id, "customer_name": cust_name, "contact_number": contact,
                        "priority": priority, "complaint": complaint_text, "assigned_csr": csr,
                    })
                    st.session_state["selected_complaint"] = created["complaint_id"]
                    st.success(f"Complaint {created['complaint_id']} created. Run the agent when ready.")
                    st.rerun()
                except Exception as exc:
                    show_api_error(exc)

    st.subheader("Complaint list")
    f1, f2, f3, f4 = st.columns([1.25, 1, 1.35, 1.5])
    categories = ["All", "unknown", "billing", "account", "network_connectivity", "service_activation", "roaming", "previous_complaint", "other"]
    cat = f1.selectbox("Category", categories, format_func=pretty, key="filter_cat")
    pri = f2.selectbox("Priority", ["All", "LOW", "MEDIUM", "HIGH", "URGENT"], key="filter_pri")
    status = f3.selectbox("Status", ["All", "Open", "In Progress", "Resolved", "Escalated", "Waiting For Approval"], key="filter_status")
    query = f4.text_input("Search", placeholder="Complaint ID, customer or description")

    try:
        rows = api("GET", "/complaints", params={"assigned_csr": csr, "category": cat, "priority": pri, "status": status, "q": query})
        if not rows:
            st.info("No complaints match the selected filters.")
        else:
            page_size = 10
            total_pages = max(1, (len(rows) + page_size - 1) // page_size)
            current_page = st.number_input(
                "Page", min_value=1, max_value=total_pages,
                value=min(st.session_state.get("complaint_page", 1), total_pages), step=1, key="complaint_page"
            )
            start = (current_page - 1) * page_size
            visible = rows[start:start + page_size]
            st.caption(f"Showing {start + 1}-{start + len(visible)} of {len(rows)} complaint(s). Use View to inspect a ticket or Run Agent to investigate it manually.")

            for item in visible:
                cid = item["complaint_id"]
                st.markdown(
                    f'''<div class="ticket-row"><div class="ticket-row-id">{esc(cid)} · {esc(item["customer_name"])}</div>
                    <div class="ticket-row-meta">{esc(item["customer_id"])} &nbsp;·&nbsp; {esc(pretty(item.get("category", "unknown")))} &nbsp;·&nbsp; {esc(item["priority"])} &nbsp;·&nbsp; {status_badge(item["status"])}</div>
                    <div class="ticket-row-complaint">{esc(item["complaint"])}</div></div>''',
                    unsafe_allow_html=True,
                )
                c1, c2, c3 = st.columns([1, 1, 5])
                if c1.button("View", key=f"view_{cid}", use_container_width=True):
                    st.session_state["selected_complaint"] = cid
                    st.rerun()
                can_run = item["status"] in {"Open", "In Progress"}
                if c2.button("Run Agent", key=f"run_{cid}", use_container_width=True, disabled=not can_run):
                    try:
                        with st.spinner(f"Running investigation for {cid}..."):
                            api("POST", f"/complaints/{cid}/investigate")
                        st.session_state["selected_complaint"] = cid
                        st.rerun()
                    except Exception as exc:
                        show_api_error(exc)

            selected_id = st.session_state.get("selected_complaint")
            row_ids = {r["complaint_id"] for r in rows}
            if selected_id and selected_id in row_ids:
                item = next(r for r in rows if r["complaint_id"] == selected_id)
                inv = item.get("investigation") or {}
                category_label = pretty(item.get("category", "unknown"))
                status_label = item.get("status", "Open")
                priority_label = item.get("priority", "LOW")

                st.markdown("---")
                st.markdown(
                    f'''<div class="ticket-header"><div class="ticket-title-row"><div>
                    <div class="ticket-id">{esc(item["complaint_id"])}</div>
                    <div class="ticket-customer">{esc(item["customer_name"])} · {esc(item["customer_id"])}</div>
                    </div><div class="ticket-badges">{status_badge(status_label)}<span class="badge priority-badge">{esc(priority_label)}</span></div>
                    </div></div>''',
                    unsafe_allow_html=True,
                )

                # Keep short metadata in compact cards. Long fields are rendered full-width below.
                c1, c2, c3, c4 = st.columns(4)
                c1.markdown(f'<div class="detail-card"><div class="detail-label">Customer ID</div><div class="detail-value">{esc(item.get("customer_id"))}</div></div>', unsafe_allow_html=True)
                c2.markdown(f'<div class="detail-card"><div class="detail-label">Contact</div><div class="detail-value">{esc(item.get("contact_number"))}</div></div>', unsafe_allow_html=True)
                c3.markdown(f'<div class="detail-card"><div class="detail-label">Category</div><div class="detail-value">{esc(category_label)}</div></div>', unsafe_allow_html=True)
                c4.markdown(f'<div class="detail-card"><div class="detail-label">Previous same-category complaints</div><div class="detail-value">{len(item.get("linked_complaints") or [])}</div></div>', unsafe_allow_html=True)

                st.markdown("### Customer complaint")
                render_long_card("Complaint description", item.get("complaint"))

                if not inv:
                    st.markdown('<div class="info-strip"><b>No AI investigation yet.</b> This ticket has not been analyzed. Click <b>Run Agent</b> beside the ticket or use the button below.</div>', unsafe_allow_html=True)
                    if item["status"] in {"Open", "In Progress"}:
                        if st.button("▶ Run AI Investigation", type="primary", key=f"detail_run_{selected_id}", use_container_width=True):
                            try:
                                with st.spinner(f"Investigating {selected_id}..."):
                                    api("POST", f"/complaints/{selected_id}/investigate")
                                st.rerun()
                            except Exception as exc:
                                show_api_error(exc)
                else:
                    st.markdown("### AI investigation result")
                    # Long AI fields are full-width to prevent truncation in metric/card columns.
                    render_long_card("AI category / issue type", inv.get("issue_type") or category_label, "detail-value")
                    render_long_card("Likely cause", inv.get("likely_cause") or "Not verified; CSR review required.")
                    render_long_card("Investigation summary", inv.get("summary") or "Investigation result prepared for CSR review.")

                    findings = inv.get("findings", [])
                    if findings:
                        st.markdown("#### Findings")
                        st.markdown(
                            '<div class="detail-card">' + ''.join(f'<div class="detail-body">• {esc(x)}</div>' for x in findings) + '</div>',
                            unsafe_allow_html=True,
                        )

                    st.markdown("#### Recommended action")
                    render_long_card("Agent recommendation", inv.get("recommended_action") or "CSR review required.")
                    st.markdown("#### Suggested customer response")
                    render_long_card("Response prepared by the agent", inv.get("sample_customer_response") or "Review the investigation and prepare the appropriate customer response.")

                    linked = item.get("linked_complaints") or []
                    if linked:
                        st.markdown("#### Previous complaints in the same category")
                        st.caption("Open a linked complaint to inspect its details.")
                        cols = st.columns(min(4, len(linked)))
                        for i, lid in enumerate(linked):
                            if cols[i % len(cols)].button(lid, key=f"linked_{selected_id}_{lid}", use_container_width=True):
                                st.session_state["selected_complaint"] = lid
                                st.rerun()

                    evidence = inv.get("evidence") or []
                    if evidence:
                        with st.expander("Investigation evidence", expanded=False):
                            for i, ev in enumerate(evidence, 1):
                                source = ev.get("source", "Source")
                                with st.expander(f"Evidence {i} · {source}"):
                                    detail = ev.get("detail", {})
                                    if isinstance(detail, str):
                                        st.text(detail)
                                    else:
                                        st.json(detail)

                    trace = inv.get("workflow_trace") or []
                    if trace:
                        with st.expander("Agent workflow trace", expanded=False):
                            for step in trace:
                                st.markdown(f"- {esc(step)}")

                    # The investigation itself moves the ticket to Waiting For Approval.
                    # The CSR's submitted choice performs the next action.
                    if item["status"] == "Waiting For Approval":
                        st.markdown("### CSR decision")
                        st.markdown(
                            '<div class="action-card"><div class="action-note"><b>Review the AI investigation before submitting.</b> Nothing is resolved, moved to In Progress, or escalated until the CSR submits one of the three decisions below.</div></div>',
                            unsafe_allow_html=True,
                        )
                        decision = st.radio(
                            "What should happen to this complaint?",
                            ["Resolve and answer customer", "Move to In Progress", "Escalate to Jira"],
                            key=f"decision_{selected_id}",
                        )
                        dmap = {
                            "Resolve and answer customer": "resolve",
                            "Move to In Progress": "in_progress",
                            "Escalate to Jira": "escalate",
                        }
                        default_response = inv.get("sample_customer_response", "")
                        customer_response = st.text_area(
                            "Customer response",
                            value=default_response,
                            help="For Resolve, this is the response sent/recorded for the customer. For other decisions it is optional.",
                            key=f"response_{selected_id}",
                        )
                        csr_comment = st.text_area(
                            "CSR comment / internal note",
                            placeholder="Add the reason for your decision...",
                            key=f"comment_{selected_id}",
                        )
                        if st.button("Submit CSR decision", type="primary", key=f"submit_decision_{selected_id}", use_container_width=True):
                            try:
                                with st.spinner("Applying CSR decision..."):
                                    result = api(
                                        "POST",
                                        f"/complaints/{selected_id}/csr-action",
                                        json={"decision": dmap[decision], "comment": csr_comment, "customer_response": customer_response},
                                    )
                                if dmap[decision] == "escalate":
                                    ticket = result.get("ticket", {})
                                    if ticket.get("mode") == "dry_run":
                                        st.warning("Escalation workflow completed in Jira dry-run mode. No real Jira issue was created. Set JIRA_DRY_RUN=false when ready for the real Jira test.")
                                    else:
                                        st.success(f"Jira ticket created: {ticket.get('ticket_key', 'created')}")
                                else:
                                    st.success(f"Complaint updated to {result.get('status')}")
                                st.rerun()
                            except Exception as exc:
                                show_api_error(exc)

                    # Once a decision has been executed, show the resulting action clearly.
                    if item.get("csr_decision"):
                        st.markdown("### CSR submitted action")
                        action_label = {
                            "resolve": "Resolved",
                            "in_progress": "Moved to In Progress",
                            "escalate": "Escalated",
                        }.get(item.get("csr_decision"), pretty(item.get("csr_decision")))
                        render_long_card("Action taken", action_label, "detail-value")
                        if item.get("csr_comment"):
                            render_long_card("CSR internal comment", item.get("csr_comment"))
                        if item.get("customer_response"):
                            render_long_card("Customer response", item.get("customer_response"))

                    if item.get("jira_ticket"):
                        jt = item["jira_ticket"]
                        if jt.get("mode") == "dry_run":
                            st.warning(f"Jira dry-run: {jt.get('ticket_key', 'DRY-RUN-ESCALATION')}. No external Jira issue exists yet.")
                        else:
                            st.success(f"Jira ticket created: {jt.get('ticket_key', 'created')}")

                st.markdown("### Ticket comments")
                render_comments(item.get("comments") or [])
    except Exception as exc:
        show_api_error(exc)
