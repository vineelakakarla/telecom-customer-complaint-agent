# Telecom Customer Complaint Resolution Agent

FastAPI backend + LangGraph workflow + Streamlit CSR console. Uses synthetic data and runs in demo mode without API credentials.

## Run in Codespaces
```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
uvicorn backend.main:app --reload --host 0.0.0.0 --port 8000
```
In a second terminal:
```bash
streamlit run frontend/app.py --server.address 0.0.0.0 --server.port 8501
```
Open forwarded port 8501. API docs: `/docs`; health: `/health`.

## Features
- Complaint classification and LangGraph workflow
- Customer/account/service/incident/history/SLA lookups
- Keyword-based local knowledge retrieval
- Project 1 billing API adapter with explicit demo fallback
- Jira REST adapter with dry-run enabled by default
- Streamlit dashboard UI with evidence and workflow trace

## Configuration
Copy `.env.example` to `.env`. Set `OPENAI_API_KEY` only if you later enable LLM calls. Set Project 1 URL only after confirming its actual API contract. Jira calls remain disabled unless configured and `JIRA_DRY_RUN=false`.

## Limitations
Synthetic data only. Current classification is deterministic keyword logic, not LLM-based. Knowledge retrieval is keyword matching, not vector RAG. Jira integration is REST, not MCP yet. No real refunds/account/service changes are performed.
