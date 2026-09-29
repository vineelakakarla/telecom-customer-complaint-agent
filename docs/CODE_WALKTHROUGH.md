# Code Walkthrough

## Runtime path
1. `frontend/app.py` collects complaint text and optional customer ID.
2. Streamlit sends HTTP POST `/chat` to FastAPI; it does not import the agent directly.
3. `backend/main.py` validates the request and invokes `run_complaint_workflow`.
4. `src/workflows/complaint_graph.py` runs LangGraph nodes in order: classify → investigate → decide → respond.
5. Tool functions read synthetic JSON through `src/tools/data_access.py`.
6. Billing complaints call `src/integrations/billing_client.py`; no URL means an explicit mock result.
7. Escalations call `src/integrations/jira_client.py`; dry-run defaults to true.
8. FastAPI returns the structured response and Streamlit renders findings/evidence/trace.

## File-by-file explanation

### `src/tools/data_access.py`
- `json`: parses JSON files into Python values.
- `Path`: constructs OS-independent filesystem paths.
- `DATA_DIR`: resolves this file's location and walks up to repository root, then enters `data`.
- `load_data`: accepts a filename, opens it with UTF-8, and returns parsed JSON. `with` ensures file closure.

### `customer_tools.py`
- Imports the shared loader.
- `get_customer_details`: scans customer records and returns a matching record or `None`.
- `get_account_details`: same lookup against accounts.
- `get_customer_services`: finds the customer first, returns empty list if absent, then filters services by account ID.

### `service_tools.py`
- `get_service_status`: returns a service record by ID.
- `check_network_incidents`: requires a known service, then filters incidents by both service type and region and only accepts active/monitoring status. This avoids matching an incident from a different region.

### `complaint_tools.py`
- `get_previous_complaints`: filters complaint records by customer and optional service.
- `check_sla`: finds the complaint, reads its priority, and returns configured targets. It intentionally does not calculate SLA breach because complete timestamps/calendar rules are not modeled.

### `knowledge_tools.py`
- Finds local Markdown knowledge.
- Splits complaint text into query terms.
- Scores documents by simple word overlap and returns the highest matches. This is keyword retrieval, not embedding-based vector RAG.

### `billing_client.py`
- Reads Project 1 endpoint settings from environment variables.
- Without a base URL, returns an explicitly labeled demo response.
- With a URL, sends POST JSON, checks HTTP status, parses response JSON, and labels the result.
- Confirm Project 1's real API contract before configuring the URL.

### `jira_client.py`
- Reads Jira URL, email, API token, project key, and dry-run flag.
- Defaults to demo mode, so no external ticket is created accidentally.
- When configured and dry-run is false, sends Jira Cloud REST API issue-create request and returns the ticket key.
- This adapter uses REST, not MCP. It can be replaced with an MCP-backed implementation later.

### `schemas.py`
- `ChatRequest` validates input length and optional customer ID.
- `ChatResponse` defines the API's response structure.
- `Field(default_factory=list)` gives each response its own list value.

### `complaint_graph.py`
- `ComplaintState` describes the information passed between graph nodes.
- `classify_complaint` uses ordered keyword rules as a transparent baseline, not an LLM.
- `identify_customer` uses supplied ID or finds a CUST### token; it does not guess from a name.
- `classify_node` sets category and request ID.
- `investigate_node` calls category-specific tools, gathers findings/evidence, and asks clarification if identity/category is missing.
- `decision_node` calls the Jira adapter only when escalation rules flag the case.
- `respond_node` builds a short summary from findings.
- `build_graph` registers nodes and edges. `START` and `END` are LangGraph control markers.
- `run_complaint_workflow` invokes the compiled graph with initial state.

### `backend/main.py`
- Creates FastAPI app and CORS middleware for local separate frontend/backend development.
- `/health` checks liveness.
- `/chat` accepts a validated request, runs graph, maps fields into the response schema, and returns HTTP 500 on workflow exceptions. Restrict CORS and sanitize/log errors before production.

### `frontend/app.py`
- Loads `.env`, sets backend URL, and configures Streamlit page.
- CSS styles the page, sidebar, hero, and cards.
- Sidebar sample buttons populate example complaint text.
- `requests.post` calls FastAPI over HTTP.
- Session state preserves the latest response across Streamlit reruns.
- Result section displays category, customer, escalation, summary, findings, action, evidence, and workflow trace.

## Deliberate current limits
No live LLM call yet; `langchain-openai` is included for the next enhancement. No vector embeddings; local keyword retrieval is used. Jira is REST, not MCP. Project 1 integration is configurable but its contract is not assumed. No real customer data or account/service-changing actions.
