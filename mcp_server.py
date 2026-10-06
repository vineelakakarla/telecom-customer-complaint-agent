"""MCP stdio server exposing telecom read tools and guarded Jira escalation."""
import json
from dotenv import load_dotenv
load_dotenv()
from mcp.server.fastmcp import FastMCP
from src.tools.customer_tools import get_customer_details, get_customer_services
from src.tools.service_tools import check_network_incidents
from src.tools.complaint_repository import list_complaints, init_db
from src.integrations.jira_client import create_escalation_ticket

mcp=FastMCP('telecom-csr-tools')
@mcp.tool()
def customer_profile(customer_id:str)->str:
    """Look up a customer profile by customer ID."""
    return json.dumps(get_customer_details(customer_id.upper()),ensure_ascii=False)
@mcp.tool()
def customer_services(customer_id:str)->str:
    """List services linked to a customer."""
    return json.dumps(get_customer_services(customer_id.upper()),ensure_ascii=False)
@mcp.tool()
def network_incidents(service_id:str)->str:
    """Find active or monitoring network incidents matching a service."""
    return json.dumps(check_network_incidents(service_id),ensure_ascii=False)
@mcp.tool()
def previous_complaints(customer_id:str,category:str='') -> str:
    """Find prior CSR complaints for a customer, optionally by category."""
    rows=[r for r in list_complaints() if r['customer_id']==customer_id.upper() and (not category or r['category']==category)]
    return json.dumps(rows,ensure_ascii=False)
@mcp.tool()
def create_jira_after_csr_confirmation(confirmed:bool,summary:str,description:str)->str:
    """Create Jira only after the CSR explicitly confirms; false returns no ticket."""
    if not confirmed:return json.dumps({'created':False,'reason':'CSR did not confirm'})
    return json.dumps(create_escalation_ticket(summary,description),ensure_ascii=False)
if __name__=='__main__':
    init_db()
    mcp.run(transport='stdio')
