"""Polished Streamlit CSR workspace; communicates with FastAPI over HTTP."""
import os
import requests
import streamlit as st
from dotenv import load_dotenv

load_dotenv()
API_URL = os.getenv("COMPLAINT_API_URL", "http://localhost:8000").rstrip("/")

st.set_page_config(page_title="Telecom Care AI", page_icon="📡", layout="wide")

# CSS adds a gradient hero, clean cards, and a dark sidebar.
st.markdown("""
<style>
.stApp{background:linear-gradient(135deg,#f4f7fb,#eef3ff)}
[data-testid="stSidebar"]{background:#101b35}
[data-testid="stSidebar"] *{color:#f4f7ff!important}
.hero{padding:1.4rem 1.6rem;border-radius:18px;color:white;background:linear-gradient(110deg,#172554,#2563eb 65%,#06b6d4);margin-bottom:1rem}
.hero h1{margin:0;font-size:2rem}.hero p{margin:.45rem 0 0;opacity:.92}
.card{background:white;border:1px solid #e2e8f0;border-radius:14px;padding:1rem}
</style>
""", unsafe_allow_html=True)

if "result" not in st.session_state:
    st.session_state.result = None

with st.sidebar:
    st.markdown("## 📡 Telecom Care AI")
    st.caption("CSR complaint investigation")
    customer_id = st.text_input("Customer ID (optional)", placeholder="CUST001")
    st.markdown("### Sample scenarios")
    if st.button("Network outage", use_container_width=True):
        st.session_state.sample = "My internet has been down for three days. I already complained twice."
    if st.button("Unexpected bill", use_container_width=True):
        st.session_state.sample = "My bill is much higher this month. Why?"
    if st.button("Activation delay", use_container_width=True):
        st.session_state.sample = "My broadband upgrade has not been activated."
    st.divider()
    st.caption("Synthetic demo data only")

st.markdown('<div class="hero"><h1>Customer Complaint Resolution</h1><p>Investigate the issue, review evidence, and prepare the next action.</p></div>', unsafe_allow_html=True)
cols = st.columns(3)
for col, heading, text in zip(cols, ["01 · Understand", "02 · Investigate", "03 · Resolve / escalate"],
                              ["Classify the concern", "Check telecom records", "Recommend next action"]):
    col.markdown(f'<div class="card"><h4>{heading}</h4><p>{text}</p></div>', unsafe_allow_html=True)

st.write("")
left, right = st.columns([1.2, .8], gap="large")
with left:
    st.subheader("Complaint details")
    complaint = st.text_area("Customer complaint", value=st.session_state.pop("sample", ""),
                             height=170, placeholder="Describe the customer's issue...")
    investigate = st.button("🔎 Investigate complaint", type="primary", use_container_width=True)
with right:
    st.subheader("Investigation workflow")
    st.info("FastAPI receives the request. LangGraph coordinates classification, lookups, decision, and response.")
    st.markdown("**Categories:** Billing · Connectivity · Activation · Roaming · Previous complaint · Other")
    st.markdown("**Guardrails:** No automatic refunds, account changes, or service changes.")

if investigate:
    if len(complaint.strip()) < 3:
        st.warning("Enter a complaint first.")
    else:
        with st.spinner("Investigating..."):
            try:
                res = requests.post(f"{API_URL}/chat",
                    json={"message": complaint, "customer_id": customer_id.strip() or None}, timeout=60)
                res.raise_for_status()
                st.session_state.result = res.json()
            except requests.RequestException as exc:
                st.error(f"Cannot reach backend at {API_URL}. Start FastAPI and check the forwarded port. {exc}")

result = st.session_state.result
if result:
    st.divider()
    st.header("Investigation result")
    a, b, c = st.columns(3)
    a.metric("Category", result["category"].replace("_", " ").title())
    b.metric("Customer", result.get("customer_id") or "Not identified")
    c.metric("Escalation", "Required" if result.get("escalation_required") else "Not flagged")
    if result.get("clarification_question"):
        st.warning(result["clarification_question"])
    st.subheader("Summary")
    st.write(result.get("summary", ""))
    findings_col, action_col = st.columns([1.2, .8])
    with findings_col:
        st.subheader("Findings")
        for item in result.get("findings", []):
            st.markdown(f"- {item}")
    with action_col:
        st.subheader("Recommended next action")
        st.success(result.get("recommended_action", "Review manually."))
    if result.get("escalation"):
        st.subheader("Escalation")
        st.json(result["escalation"])
    with st.expander("Evidence"):
        for item in result.get("evidence", []):
            st.markdown(f"**{item.get('source', 'Evidence')}**")
            st.json(item.get("detail"))
    with st.expander("Workflow trace"):
        for step in result.get("workflow_trace", []):
            st.markdown(f"- {step}")
    st.caption(f"Request ID: {result.get('request_id')}")
