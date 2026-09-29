"""Validated HTTP input/output contracts."""
from typing import Any
from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    """Request sent by the Streamlit UI."""
    message: str = Field(min_length=3, max_length=3000)
    customer_id: str | None = None


class ChatResponse(BaseModel):
    """Structured investigation response."""
    request_id: str
    category: str
    customer_id: str | None = None
    summary: str
    findings: list[str] = Field(default_factory=list)
    evidence: list[dict[str, Any]] = Field(default_factory=list)
    recommended_action: str
    escalation_required: bool = False
    escalation: dict[str, Any] | None = None
    clarification_question: str | None = None
    workflow_trace: list[str] = Field(default_factory=list)
