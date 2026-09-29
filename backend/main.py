"""FastAPI entry point for the complaint service."""
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from src.models.schemas import ChatRequest, ChatResponse
from src.workflows.complaint_graph import run_complaint_workflow

app = FastAPI(title="Telecom Complaint Resolution API", version="1.0.0",
              description="Synthetic-data complaint investigation API.")

# Open CORS for local Codespaces development; restrict origins for deployment.
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_credentials=False,
                   allow_methods=["GET", "POST"], allow_headers=["*"])


@app.get("/health")
def health():
    """Return service liveness."""
    return {"status": "ok", "service": "complaint-resolution-api"}


@app.post("/chat", response_model=ChatResponse)
def chat(request: ChatRequest):
    """Validate request, run graph, and return structured output."""
    try:
        result = run_complaint_workflow(request.message, request.customer_id)
        return ChatResponse(
            request_id=result.get("request_id", "not-generated"),
            category=result.get("category", "unknown"),
            customer_id=result.get("customer_id"),
            summary=result.get("summary", ""),
            findings=result.get("findings", []),
            evidence=result.get("evidence", []),
            recommended_action=result.get("recommended_action", "Review manually."),
            escalation_required=result.get("escalation_required", False),
            escalation=result.get("escalation"),
            clarification_question=result.get("clarification_question"),
            workflow_trace=result.get("workflow_trace", []),
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Complaint workflow failed: {exc}") from exc
