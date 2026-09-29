"""LangGraph workflow: classify -> investigate -> decide -> respond."""
import os
import re
import uuid
from typing import TypedDict, Any
from langgraph.graph import StateGraph, START, END

from src.tools.customer_tools import get_customer_details, get_customer_services
from src.tools.service_tools import get_service_status, check_network_incidents
from src.tools.complaint_tools import get_previous_complaints, check_sla
from src.tools.knowledge_tools import retrieve_knowledge
from src.integrations.billing_client import investigate_billing
from src.integrations.jira_client import create_escalation_ticket


class ComplaintState(TypedDict, total=False):
    """Shared values passed from one graph node to the next."""
    message: str
    customer_id: str | None
    category: str
    request_id: str
    findings: list[str]
    evidence: list[dict[str, Any]]
    recommended_action: str
    escalation_required: bool
    escalation: dict[str, Any] | None
    clarification_question: str | None
    workflow_trace: list[str]
    summary: str


def classify_complaint(message: str) -> str:
    """Use LangChain ChatOpenAI when configured; otherwise use keyword rules."""
    # LangChain is optional at runtime: no API key means deterministic demo mode.
    if os.getenv("OPENAI_API_KEY", "").strip():
        try:
            from langchain_openai import ChatOpenAI
            model = ChatOpenAI(
                model=os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
                temperature=0,
            )
            prompt = (
                "Classify the telecom complaint into exactly one category: "
                "billing, network_connectivity, service_activation, roaming, "
                "previous_complaint, unknown. Return only the category name. "
                f"Complaint: {message}"
            )
            candidate = str(model.invoke(prompt).content).strip().lower()
            allowed = {"billing", "network_connectivity", "service_activation",
                       "roaming", "previous_complaint", "unknown"}
            if candidate in allowed:
                return candidate
        except Exception:
            # A provider/API issue should not prevent the demo workflow from running.
            pass

    text = message.lower()
    if any(w in text for w in ["bill", "charged", "charge", "invoice", "payment"]):
        return "billing"
    if any(w in text for w in ["activate", "activation", "upgrade", "not active"]):
        return "service_activation"
    if any(w in text for w in ["roaming", "travel", "abroad"]):
        return "roaming"
    if any(w in text for w in ["internet", "network", "signal", "data", "connection", "slow", "down", "disconnect"]):
        return "network_connectivity"
    if any(w in text for w in ["complained", "complaint", "not fixed", "again", "unresolved"]):
        return "previous_complaint"
    return "unknown"


def identify_customer(state: ComplaintState):
    """Use supplied ID, or match a CUST### token in complaint text."""
    customer_id = state.get("customer_id")
    if not customer_id:
        match = re.search(r"\bCUST\d{3}\b", state["message"].upper())
        customer_id = match.group(0) if match else None
    return customer_id, get_customer_details(customer_id) if customer_id else None


def classify_node(state: ComplaintState) -> dict:
    """Set category, request ID, and initial trace."""
    trace = list(state.get("workflow_trace", []))
    category = classify_complaint(state["message"])
    trace.append(f"Classified as {category}.")
    return {"category": category, "request_id": state.get("request_id") or str(uuid.uuid4()),
            "workflow_trace": trace, "findings": list(state.get("findings", [])),
            "evidence": list(state.get("evidence", []))}


def investigate_node(state: ComplaintState) -> dict:
    """Run category-specific lookups and collect evidence."""
    trace = list(state.get("workflow_trace", []))
    findings = list(state.get("findings", []))
    evidence = list(state.get("evidence", []))
    customer_id, customer = identify_customer(state)

    if state["category"] == "billing":
        if not customer_id:
            return {"customer_id": None, "clarification_question": "Please provide a customer ID to investigate the bill.",
                    "findings": findings, "evidence": evidence,
                    "workflow_trace": trace + ["Customer ID needed for billing investigation."]}
        result = investigate_billing(customer_id, state["message"])
        findings.append(result.get("finding", "No billing finding returned."))
        evidence.extend({"source": "Project 1 billing", "detail": x} for x in result.get("evidence", []))
        trace.append(f"Billing adapter called in {result.get('mode', 'unknown')} mode.")
        return {"customer_id": customer_id, "findings": findings, "evidence": evidence,
                "recommended_action": result.get("recommended_action", "Review billing findings."),
                "workflow_trace": trace}

    if state["category"] == "unknown":
        return {"customer_id": customer_id,
                "clarification_question": "Is this about billing, connectivity, activation, roaming, or another issue?",
                "findings": findings, "evidence": evidence,
                "recommended_action": "Clarify the complaint before investigation.",
                "workflow_trace": trace + ["Unknown category; clarification requested."]}

    if not customer_id or not customer:
        return {"customer_id": customer_id,
                "clarification_question": "Please provide a valid customer ID, such as CUST001, so I can find the service.",
                "findings": findings, "evidence": evidence,
                "recommended_action": "Identify the customer before continuing.",
                "workflow_trace": trace + ["Customer identification required."]}

    findings.append(f"Customer identified: {customer['name']} ({customer_id}).")
    evidence.append({"source": "Customer record", "detail": {"customer_id": customer_id, "account_id": customer["account_id"]}})
    services = get_customer_services(customer_id)
    if not services:
        findings.append("No service records were found.")
        return {"customer_id": customer_id, "findings": findings, "evidence": evidence,
                "recommended_action": "CSR should verify account/service association.",
                "workflow_trace": trace + ["No associated services."]}

    service = next((s for s in services if s["service_type"] == "broadband"), services[0])
    status = get_service_status(service["service_id"])
    findings.append(f"Service {service['service_id']} is {service['status']} ({service['service_type']}).")
    evidence.append({"source": "Service record", "detail": status or service})
    incidents = check_network_incidents(service["service_id"])
    for incident in incidents:
        findings.append(f"Matching incident {incident['incident_id']}: {incident['description']}")
        evidence.append({"source": "Network incident", "detail": incident})
    if not incidents:
        findings.append("No matching active or monitoring incident was found.")

    previous = get_previous_complaints(customer_id, service["service_id"])
    if previous:
        findings.append(f"{len(previous)} complaint record(s) found for this service.")
        evidence.extend({"source": "Complaint history", "detail": item} for item in previous)
    open_complaint = next((x for x in previous if x["status"] == "open"), None)
    sla = check_sla(open_complaint["complaint_id"]) if open_complaint else None
    if sla:
        findings.append(f"Open complaint priority: {sla['priority']}; configured resolution target: {sla['target_resolution_hours']} hours.")
        evidence.append({"source": "SLA configuration", "detail": sla})
    for item in retrieve_knowledge(state["message"]):
        evidence.append({"source": item["source"], "detail": item["content"][:700]})

    escalation_required = len(previous) >= 2 or bool(open_complaint and open_complaint["priority"] == "high")
    action = ("Escalate to network operations and reference the matching incident."
              if incidents else "Guide through approved troubleshooting; escalate if the issue persists.")
    trace.append("Customer, service, incident, complaint, SLA, and knowledge checks completed.")
    return {"customer_id": customer_id, "findings": findings, "evidence": evidence,
            "recommended_action": action, "escalation_required": escalation_required,
            "workflow_trace": trace}


def decision_node(state: ComplaintState) -> dict:
    """Create an escalation record when required by the demo rules."""
    trace = list(state.get("workflow_trace", []))
    if not state.get("escalation_required"):
        return {"workflow_trace": trace + ["No escalation flagged by current rules."]}
    ticket = create_escalation_ticket(
        f"Telecom complaint - {state.get('category', 'unknown')}",
        f"Request: {state.get('request_id')}\nCustomer: {state.get('customer_id')}\n"
        f"Complaint: {state.get('message')}\nFindings: {'; '.join(state.get('findings', []))}"
    )
    return {"escalation": ticket,
            "workflow_trace": trace + [f"Escalation adapter called ({ticket.get('mode')})."]}


def respond_node(state: ComplaintState) -> dict:
    """Create a short summary based on investigation output."""
    question = state.get("clarification_question")
    summary = question or (" ".join(state.get("findings", [])[:3]) or "More information is needed.")
    return {"summary": summary, "workflow_trace": list(state.get("workflow_trace", [])) + ["Response prepared."]}


def build_graph():
    """Connect graph nodes into a fixed investigation path."""
    graph = StateGraph(ComplaintState)
    graph.add_node("classify", classify_node)
    graph.add_node("investigate", investigate_node)
    graph.add_node("decide", decision_node)
    graph.add_node("respond", respond_node)
    graph.add_edge(START, "classify")
    graph.add_edge("classify", "investigate")
    graph.add_edge("investigate", "decide")
    graph.add_edge("decide", "respond")
    graph.add_edge("respond", END)
    return graph.compile()


complaint_graph = build_graph()


def run_complaint_workflow(message: str, customer_id: str | None = None) -> dict:
    """Invoke the compiled workflow with an initial state."""
    return complaint_graph.invoke({"message": message, "customer_id": customer_id,
                                   "workflow_trace": [], "findings": [], "evidence": [],
                                   "escalation_required": False})
