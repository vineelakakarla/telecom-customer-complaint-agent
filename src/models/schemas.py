from typing import Any
from pydantic import BaseModel, Field

class ComplaintCreate(BaseModel):
    customer_id: str = Field(min_length=3, max_length=40)
    customer_name: str = Field(min_length=2, max_length=120)
    contact_number: str = Field(min_length=5, max_length=40)
    priority: str = "LOW"
    complaint: str = Field(min_length=3, max_length=3000)
    assigned_csr: str | None = None

class JiraConfirmation(BaseModel):
    confirmed: bool

class CSRActions(BaseModel):
    decision: str = Field(pattern="^(resolve|in_progress|escalate)$")
    comment: str = Field(default="", max_length=3000)
    customer_response: str = Field(default="", max_length=3000)

class ChatRequest(BaseModel):
    message: str = Field(min_length=3, max_length=3000)
    customer_id: str | None = None

class ChatResponse(BaseModel):
    request_id: str
    category: str
    customer_id: str | None = None
    summary: str
    findings: list[str] = Field(default_factory=list)
    evidence: list[dict[str, Any]] = Field(default_factory=list)
    recommended_action: str = ""
    escalation_required: bool = False
    clarification_question: str | None = None
    workflow_trace: list[str] = Field(default_factory=list)
