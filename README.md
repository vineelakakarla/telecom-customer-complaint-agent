# Telecom Customer Complaint Resolution Agent — CSR Workspace

A local demo CSR application with a two-option Streamlit CSR workspace (Dashboard and List of complaints), FastAPI service, LangGraph investigation workflow, LangChain prompt pipeline, LiteLLM Router (one GPT model group), and an MCP stdio server exposing telecom tools.

## CSR features
- Dashboard totals for Total, Open, Resolved, Escalated and Waiting For Approval, with interactive Plotly status/category charts.
- CSR-assigned complaint queue with category, priority, status and text filters.
- Complaint rows can be selected to open full complaint details; complaint creation is available inside the complaint list so the sidebar remains limited to Dashboard and List of complaints.
- Database initialization ensures at least 80 deterministic synthetic complaints covering billing, account, network, service activation, roaming, repeat complaints and other scenarios. Seed data contains no AI investigation output and no fake Jira tickets; the CSR must create those states by running the workflow.
- New complaint registration captures customer ID, name, contact number, priority and complaint. Priority defaults to LOW.
- Investigation never runs automatically. The CSR clicks **Run Agent** for an individual ticket.
- LLM classifies complaint meaning, including informal language and common typos. A labelled degraded fallback is used only if LLM call fails.
- Billing classification invokes the Project 1 billing API adapter.
- Same-customer, same-category prior complaints are linked and shown.
- Investigation output includes issue type, likely cause, prior complaints, outage evidence, recommended action and sample customer response. Facts not found in demo records are marked for verification.
- The investigation adds an AI comment to the complaint and moves it to **Waiting For Approval**. The CSR then submits one decision: Resolve → Resolved; Move to In Progress → In Progress; Escalate → create Jira → Escalated. Jira stays in dry-run mode by default.
- CSR decisions are submitted explicitly; the selected action is executed only after the CSR clicks **Submit CSR decision**.

## Architecture
Streamlit UI → FastAPI → LangGraph (classify → investigate → respond) → LangChain prompt pipeline → LiteLLM Router → configured GPT model.
Investigation tools read local synthetic records and call Project 1's configured API for billing. `mcp_server.py` exposes customer, service, incident, complaint-history and guarded Jira tools over MCP stdio for MCP-compatible clients.

## Run in Codespaces
From the project root:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Set `OPENAI_API_KEY` in `.env`. Keep it secret and do not commit `.env`.

Terminal 1:
```bash
uvicorn backend.main:app --reload --host 0.0.0.0 --port 8000
```
Terminal 2:
```bash
streamlit run frontend/app.py --server.address 0.0.0.0 --server.port 8501
```
Open forwarded port 8501. API docs are at port 8000 `/docs`.

## MCP server
Run in a separate terminal:
```bash
python mcp_server.py
```
It uses stdio transport. Add the project path and command to your MCP host's server configuration. Tool definitions are in `mcp_server.py`. Jira tool requires `confirmed=true`; actual Jira API creation additionally requires credentials and `JIRA_DRY_RUN=false`.

## Configuration locations to update
- `.env` → `OPENAI_API_KEY`: your OpenAI key.
- `.env` → `LLM_PROVIDER_MODEL`: currently `openai/gpt-4o-mini`; keep default or change model.
- `.env` → `PROJECT1_BILLING_API_URL`: base URL for Project 1 backend. `PROJECT1_BILLING_API_PATH` defaults to `/billing/investigate`.
- `src/integrations/billing_client.py` → adjust request body/response mapping if Project 1 uses a different API contract. Current expected request fields: `customer_id`, `complaint`; it reads `finding`, `evidence`, `recommended_action` from the response.
- `.env` → Jira values: `JIRA_BASE_URL`, `JIRA_EMAIL`, `JIRA_API_TOKEN`, `JIRA_PROJECT_KEY`. Set `JIRA_DRY_RUN=false` only after testing. CSR confirmation is required in the UI before API invocation.
- `.env` → `COMPLAINT_API_URL` if frontend and backend run at different hostnames.
- `data/*.json` → demo customer, service, incident, prior complaint and SLA records. These are synthetic examples.
- `DATABASE_PATH` → SQLite file location; defaults to `data/complaints.db`.

## Notes / boundaries
- SQLite is suitable for this local portfolio demo, not a multi-user production deployment without authentication, concurrency planning, access controls and managed database.
- The initial seeded complaint records are sample history. Newly registered complaints persist in SQLite.
- The classifier uses the LLM as primary classification. If the API key/model is unavailable, the workflow records a fallback trace and uses a small degraded heuristic; inspect the trace rather than treating fallback classification as LLM output.
- Outage and root-cause observations depend on available records. The model is instructed not to invent verified causes or outage facts.
- The MCP server exposes tool interfaces; the current FastAPI graph calls local tool functions directly. To have graph execution itself call a remote MCP server, configure the target MCP transport/server and add a client adapter.

## Manual agent execution and CSR decision flow

The current version intentionally does **not** auto-run the complaint agent. A complaint is created with no AI investigation data. The CSR uses the **Run Agent** button on an individual ticket. The detail view renders long investigation fields full-width so category, cause, findings and responses are not truncated.

After the agent completes its investigation, it adds an AI investigation comment and changes the complaint to `Waiting For Approval`. The CSR then chooses one action and submits it:

- Resolve and answer customer → `Resolved`
- Move to In Progress → `In Progress`
- Escalate to Jira → create Jira request and then `Escalated`

The Jira escalation is part of the same CSR submission; there is no second approval screen. If Jira creation fails, the complaint remains `Waiting For Approval` so the CSR can retry.

See `docs/MANUAL_AGENT_WORKFLOW.md` for the complete flow.
