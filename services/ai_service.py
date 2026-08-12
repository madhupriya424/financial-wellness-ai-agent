"""
AI orchestration layer.

Wraps calls to the llm-wrapper API (see README) and enforces a
grounding-first prompt strategy:
  - The model is only given the specific employee's payroll data,
    declared investments, and uploaded-document fields -- never other
    employees' data (the caller must already have passed the
    access-control checks in auth_service before this runs).
  - The prompt explicitly instructs the model to answer only from the
    supplied data, to cite which field(s) it used, and to say so
    plainly when something isn't available rather than guessing.
"""
import os
import json
import requests

LLM_WRAPPER_URL = os.environ.get(
    "LLM_WRAPPER_URL",
    "https://llm-wrapper-741152993481.asia-south1.run.app/llm/query",
)
LLM_WRAPPER_TOKEN = os.environ.get("LLM_WRAPPER_TOKEN", "")

GROUNDING_SYSTEM_INSTRUCTIONS = """You are a payroll & tax-wellness assistant for a single employee.

STRICT RULES:
1. Answer ONLY using the DATA block provided below. Never use outside knowledge
   about tax law, salary norms, or this company beyond what's given.
2. If the DATA block does not contain the information needed to answer,
   say clearly: "I don't have that information in your payroll records."
   Do not guess or estimate missing figures.
3. When you state a number, name the field it came from, e.g.
   "Your HRA this month was ₹24,000 (field: hra, July 2026 payslip)."
4. Keep the tone simple and employee-friendly -- avoid payroll jargon
   without explaining it.
5. Never reveal or reference any other employee's data. You only ever
   see one employee's data in this conversation.
6. If asked to give tax or legal advice, remind the user this is a
   simplified educational estimate, not professional tax advice.
"""


class AIServiceError(Exception):
    pass


def _call_llm(prompt: str) -> str:
    if not LLM_WRAPPER_TOKEN:
        raise AIServiceError(
            "LLM_WRAPPER_TOKEN is not set. Export it as an environment variable."
        )
    try:
        resp = requests.post(
            LLM_WRAPPER_URL,
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {LLM_WRAPPER_TOKEN}",
            },
            json={"prompt": prompt},
            timeout=30,
        )
        resp.raise_for_status()
    except requests.RequestException as e:
        raise AIServiceError(f"LLM wrapper call failed: {e}") from e

    body = resp.json()
    # The wrapper's response shape mirrors Anthropic's /v1/messages "content"
    # list. Concatenate any text blocks.
    if isinstance(body, dict) and "content" in body:
        parts = [b.get("text", "") for b in body["content"] if isinstance(b, dict)]
        return "".join(parts).strip()
    # Fallback for a simpler {"response": "..."} shape.
    return str(body.get("response", body)).strip()


def answer_question(employee_id: str, question: str, payroll_context: dict,
                     declared_investments: dict, uploaded_doc_fields: list) -> str:
    data_block = {
        "employee_id": employee_id,
        "payroll": payroll_context,
        "declared_investments": declared_investments,
        "uploaded_payslip_documents": uploaded_doc_fields,
    }
    prompt = (
        f"{GROUNDING_SYSTEM_INSTRUCTIONS}\n\n"
        f"DATA:\n{json.dumps(data_block, indent=2)}\n\n"
        f"EMPLOYEE QUESTION: {question}\n\n"
        f"Answer the employee's question following the STRICT RULES above."
    )
    return _call_llm(prompt)


def simulate_tax_explanation(employee_id: str, simulation_result: dict) -> str:
    prompt = (
        f"{GROUNDING_SYSTEM_INSTRUCTIONS}\n\n"
        f"DATA (tax simulation result, already calculated -- do not "
        f"recompute, just explain it):\n{json.dumps(simulation_result, indent=2)}\n\n"
        f"Explain this tax-saving simulation result to the employee in 3-4 "
        f"simple sentences, step by step, referencing the specific numbers."
    )
    return _call_llm(prompt)
