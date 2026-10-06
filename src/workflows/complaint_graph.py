"""LangGraph complaint workflow; LLM classification is performed through LangChain + LiteLLM Router."""
import re, uuid
from typing import Any, TypedDict
from langgraph.graph import StateGraph, START, END
from src.integrations.llm_router import classify_with_llm
from src.integrations.billing_client import investigate_billing
from src.integrations.mcp_client import call_mcp_tool
from src.tools.customer_tools import get_customer_details, get_customer_services
from src.tools.service_tools import get_service_status, check_network_incidents
from src.tools.complaint_tools import get_previous_complaints, check_sla
from src.tools.knowledge_tools import retrieve_knowledge

class ComplaintState(TypedDict, total=False):
    message:str; customer_id:str; priority:str; category:str; request_id:str
    findings:list[str]; evidence:list[dict[str,Any]]; linked_complaints:list[str]
    likely_cause:str; issue_type:str; sample_customer_response:str; recommended_action:str
    escalation_required:bool; clarification_question:str|None; workflow_trace:list[str]; summary:str

def classify_node(state:ComplaintState)->dict:
    trace=list(state.get('workflow_trace',[]))
    try:
        data=classify_with_llm(state['message'],state.get('customer_id',''),state.get('priority','LOW'))
        allowed={'billing','account','network_connectivity','service_activation','roaming','previous_complaint','other'}
        category=data.get('category','other')
        if category not in allowed: category='other'
        trace.append(f"LLM classified complaint as {category} using LiteLLM Router.")
        return {**data,'category':category,'request_id':state.get('request_id') or str(uuid.uuid4()),'workflow_trace':trace,
          'findings':list(state.get('findings',[])),'evidence':list(state.get('evidence',[]))}
    except Exception as exc:
        # Do not silently pretend an LLM classification succeeded.
        trace.append(f"LLM classification unavailable ({type(exc).__name__}); safe fallback used.")
        text=state['message'].lower()
        # Lightweight degraded mode only; normal classification uses the LLM.
        category='billing' if any(x in text for x in ('bill','invoice','charged','payment')) else 'account' if any(x in text for x in ('account','profile','email address','contact number','login','blocked')) else 'network_connectivity' if any(x in text for x in ('internet','network','signal','wifi','connectivity','netwrok')) else 'service_activation' if any(x in text for x in ('activate','activation','not active')) else 'roaming' if 'roaming' in text else 'other'
        return {'category':category,'issue_type':category.replace('_',' ').title(),'likely_cause':'Not verified; LLM classification unavailable.',
          'investigation_focus':'CSR review required.','sample_customer_response':'We have registered your concern and are checking the details.',
          'request_id':state.get('request_id') or str(uuid.uuid4()),'workflow_trace':trace,
          'findings':list(state.get('findings',[])),'evidence':list(state.get('evidence',[]))}

def investigate_node(state:ComplaintState)->dict:
    cid=(state.get('customer_id') or '').strip().upper()
    findings=list(state.get('findings',[])); evidence=list(state.get('evidence',[])); trace=list(state.get('workflow_trace',[]))
    linked=[]; result={}
    # Find historical same-category complaints and link them, regardless of service.
    try:
        from src.tools.complaint_repository import list_complaints
        linked=[r['complaint_id'] for r in list_complaints() if r['customer_id']==cid and r['category']==state['category']]
        if linked: findings.append(f"Found {len(linked)} previous complaint(s) in the same category: {', '.join(linked)}.")
        else: findings.append("No previous complaint in the same category was found for this customer.")
        evidence.append({'source':'Complaint history','detail':linked})
    except Exception as exc: trace.append(f"Complaint history lookup unavailable: {type(exc).__name__}")

    if state['category']=='billing':
        if not cid: return {'clarification_question':'Please provide the customer ID to investigate the bill.','findings':findings,'evidence':evidence,'linked_complaints':linked,'workflow_trace':trace}
        bill=investigate_billing(cid,state['message']); findings.append(bill.get('finding','Project 1 returned no finding.'))
        evidence.extend({'source':'Project 1 Billing Agent','detail':x} for x in bill.get('evidence',[]))
        action=bill.get('recommended_action','Review Project 1 billing findings.')
        trace.append(f"Project 1 billing adapter invoked ({bill.get('mode','unknown')} mode).")
        return {'customer_id':cid,'findings':findings,'evidence':evidence,'linked_complaints':linked,'recommended_action':action,'workflow_trace':trace}

    customer=None
    if cid:
        try:
            customer=call_mcp_tool('customer_profile',customer_id=cid)
            trace.append('Customer profile retrieved through MCP tool.')
        except Exception as exc:
            customer=get_customer_details(cid)
            trace.append(f'MCP customer lookup unavailable; local fallback used ({type(exc).__name__}).')
    if not customer:
        return {'customer_id':cid or None,'clarification_question':'Please verify the customer ID so I can investigate the account and services.',
          'findings':findings,'evidence':evidence,'linked_complaints':linked,'recommended_action':'Verify customer identity and retry.','workflow_trace':trace}
    findings.append(f"Customer identified: {customer.get('name')} ({cid}).")
    evidence.append({'source':'Customer record','detail':customer})
    services=get_customer_services(cid)
    service=next((s for s in services if s.get('service_type')=='broadband'),services[0] if services else None)
    incidents=[]
    if service:
        status=get_service_status(service['service_id'])
        findings.append(f"Service {service['service_id']} status: {(status or service).get('status','not available')}.")
        evidence.append({'source':'Service status','detail':status or service})
        try:
            incidents=call_mcp_tool('network_incidents',service_id=service['service_id'])
            trace.append('Network incident lookup completed through MCP tool.')
        except Exception as exc:
            incidents=check_network_incidents(service['service_id'])
            trace.append(f'MCP incident lookup unavailable; local fallback used ({type(exc).__name__}).')
        for inc in incidents: findings.append(f"Outage/incident {inc.get('incident_id')}: {inc.get('description')} (status: {inc.get('status')}).")
        if not incidents: findings.append('No matching active or monitoring outage notification was found in the demo incident data.')
    else: findings.append('No associated service record was found.')
    previous=get_previous_complaints(cid,service['service_id'] if service else None)
    if previous:evidence.extend({'source':'Prior complaint record','detail':p} for p in previous)
    for item in retrieve_knowledge(state['message']): evidence.append({'source':item['source'],'detail':item['content'][:700]})
    # Escalation is only a recommendation. The CSR still has to submit the Escalate
    # decision after reviewing the result. Repeat-complaint cases use the configured
    # complaint history as evidence; network cases can use an active/monitoring outage.
    escalation=bool(incidents or len(linked)>=2 or (state['category']=='previous_complaint' and previous))
    action='Review matching outage and coordinate with network operations.' if incidents else 'Use the investigation findings and approved troubleshooting; escalate if unresolved.'
    if state['category']=='service_activation': action='Check order/service activation status and route any provisioning failure to the owning team.'
    if state['category']=='roaming': action='Verify roaming entitlement, destination coverage, and account restrictions.'
    trace.append('Customer, service, incident, prior complaint, and knowledge checks completed.')
    return {'customer_id':cid,'findings':findings,'evidence':evidence,'linked_complaints':linked,
      'recommended_action':action,'escalation_required':escalation,'workflow_trace':trace}

def respond_node(state:ComplaintState)->dict:
    summary=' '.join(state.get('findings',[])[:4]) or state.get('clarification_question') or 'Investigation needs CSR review.'
    return {'summary':summary,'workflow_trace':list(state.get('workflow_trace',[]))+['Investigation output prepared.']}

graph=StateGraph(ComplaintState)
graph.add_node('classify',classify_node); graph.add_node('investigate',investigate_node); graph.add_node('respond',respond_node)
graph.add_edge(START,'classify'); graph.add_edge('classify','investigate'); graph.add_edge('investigate','respond'); graph.add_edge('respond',END)
complaint_graph=graph.compile()
def run_complaint_workflow(message:str,customer_id:str|None=None,priority:str='LOW')->dict:
    return complaint_graph.invoke({'message':message,'customer_id':customer_id or '', 'priority':priority or 'LOW','workflow_trace':[],'findings':[],'evidence':[]})
