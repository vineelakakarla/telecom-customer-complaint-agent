# Configuration checklist

| Item | File / variable | Update when | Current default |
|---|---|---|---|
| OpenAI key | `.env` → `OPENAI_API_KEY` | Before LLM classification | Blank |
| GPT model | `.env` → `LLM_PROVIDER_MODEL` | If changing model | `openai/gpt-4o-mini` |
| Router model group | `.env` → `LLM_MODEL_NAME` | If changing group name | `complaint-gpt` |
| Project 1 endpoint | `.env` → `PROJECT1_BILLING_API_URL` | When billing agent backend URL is known | Blank (demo response) |
| Project 1 route/contract | `.env` path and `src/integrations/billing_client.py` | If API route/body/response differs | `/billing/investigate`, JSON request `customer_id`, `complaint` |
| Jira connection | `.env` Jira variables | When Jira project credentials are available | Dry-run enabled; real Jira creation occurs only after CSR submits Escalate |
| CSR identity | `.env` → `DEFAULT_CSR_ID` | For a different default queue owner | `CSR-001` |
| API URL | `.env` → `COMPLAINT_API_URL` | If frontend/backend hostnames differ | `http://localhost:8000` |
| Local database | `.env` → `DATABASE_PATH` | If moving SQLite file | `data/complaints.db` |

Never commit `.env` or share API tokens. Configure production authentication and authorization before using real customer data.
