# Project code map

## Request path
1. `frontend/app.py` renders the CSR dashboard, new complaint form, filtered queue, investigation observations, linked complaint references and Jira confirmation.
2. `backend/main.py` provides dashboard/list/create/detail/status/Jira endpoints. The create endpoint persists the complaint and immediately invokes the graph.
3. `src/tools/complaint_repository.py` persists complaint records in SQLite and computes dashboard totals.
4. `src/workflows/complaint_graph.py` is the LangGraph workflow. It classifies, investigates and prepares findings.
5. `src/integrations/llm_router.py` builds a LangChain prompt pipeline and sends the model call through a LiteLLM Router configured with one GPT model group.
6. `src/integrations/mcp_client.py` calls MCP tools over stdio. `mcp_server.py` exposes customer profile, customer services, incidents, prior complaints and guarded Jira tools.
7. Local JSON files under `data/` provide synthetic customer/service/outage history. `src/integrations/billing_client.py` calls Project 1 when its URL is configured.
8. `src/integrations/jira_client.py` remains dry-run unless configured. The UI requires explicit CSR confirmation before calling the Jira endpoint.

## Investigation path
- LLM category and text fields are primary; if the model call fails, the graph records a fallback trace and applies a small degraded heuristic.
- Billing issues call Project 1's configured HTTP API.
- Other issue types check customer/service details, matching incident records, same-customer same-category complaint history, and knowledge documents.
- Findings are returned to the CSR. The workflow does not automatically create a Jira ticket.
