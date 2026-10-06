"""Single-model LiteLLM Router, called through a LangChain prompt pipeline."""
import json, os
from dotenv import load_dotenv
from litellm import Router
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.runnables import RunnableLambda

load_dotenv()
_router = None

def get_router():
    global _router
    if _router is None:
        _router = Router(model_list=[{
            "model_name": os.getenv("LLM_MODEL_NAME", "complaint-gpt"),
            "litellm_params": {
                "model": os.getenv("LLM_PROVIDER_MODEL", "openai/gpt-4o-mini"),
                "api_key": os.getenv("OPENAI_API_KEY", ""),
                "temperature": float(os.getenv("LLM_TEMPERATURE", "0")),
            }
        }])
    return _router

CLASSIFICATION_PROMPT = ChatPromptTemplate.from_messages([
    ("system", """You are a telecom customer-care complaint classifier and investigator.
Understand the intent even with typos, grammar errors, abbreviations, or informal phrasing.
Classify into exactly one category: billing, account, network_connectivity, service_activation, roaming, previous_complaint, other.
Return only valid JSON with keys category, issue_type, likely_cause, investigation_focus, sample_customer_response.
Do not invent account facts, outages, prior complaints, or root causes. Use unknown/needs verification when evidence is unavailable.
The sample response must be empathetic and must not promise an unverified resolution."""),
    ("human", "Customer ID: {customer_id}\nPriority: {priority}\nComplaint: {message}\nReturn JSON only.")
])

def _invoke_router(prompt_value):
    messages = [{"role": m.type if m.type in ("system", "user", "assistant") else "user", "content": m.content}
                for m in prompt_value.to_messages()]
    response = get_router().completion(model=os.getenv("LLM_MODEL_NAME", "complaint-gpt"), messages=messages,
                                       response_format={"type":"json_object"})
    content = response.choices[0].message.content
    return json.loads(content)

classification_chain = CLASSIFICATION_PROMPT | RunnableLambda(_invoke_router)

def classify_with_llm(message: str, customer_id: str, priority: str) -> dict:
    return classification_chain.invoke({"message": message, "customer_id": customer_id, "priority": priority})
