"""
Personalized Financial Wellness & Tax AI Agent -- API layer.

Run with:
    export LLM_WRAPPER_TOKEN=LLM_WRAPPER_TOKEN
    python app.py

See README.md for full usage, curl examples, and design notes.
"""
from flask import Flask, request, jsonify

from services import auth_service, payroll_service, ocr_service, tax_service, ai_service
from services.auth_service import AuthError
from services.payroll_service import NotFoundError

app = Flask(__name__)

# Mock "known users" list -- in production this comes from the HR/identity system.
_KNOWN_EMPLOYEE_IDS = list(payroll_service._DB["employees"].keys())


def _authenticated_employee_id():
    """Every protected route calls this first. Raises AuthError on failure."""
    return auth_service.resolve_employee_id(request.headers.get("Authorization", ""))


@app.errorhandler(AuthError)
def handle_auth_error(e):
    return jsonify({"error": str(e)}), 401


@app.errorhandler(NotFoundError)
def handle_not_found(e):
    return jsonify({"error": str(e)}), 404


# ---------------------------------------------------------------------------
# Auth (mocked)
# ---------------------------------------------------------------------------
@app.post("/auth/login")
def login():
    """Mock login. Body: {"employee_id": "EMP001"}.
    Real system: verify credentials/SSO assertion, issue a signed JWT."""
    employee_id = (request.json or {}).get("employee_id")
    token = auth_service.login(employee_id, _KNOWN_EMPLOYEE_IDS)
    return jsonify({"access_token": token, "employee_id": employee_id})


# ---------------------------------------------------------------------------
# Payslip upload / mock OCR
# ---------------------------------------------------------------------------
@app.post("/payslip/upload")
def upload_payslip():
    employee_id = _authenticated_employee_id()
    file_bytes = request.data if request.data else None
    filename = request.headers.get("X-Filename")

    extracted = ocr_service.mock_ocr_extract(file_bytes, filename)
    doc = ocr_service.store_document(employee_id, extracted)
    return jsonify({"message": "Payslip processed", "document": doc})


# ---------------------------------------------------------------------------
# Structured payroll queries
# ---------------------------------------------------------------------------
@app.get("/payroll/profile")
def profile():
    employee_id = _authenticated_employee_id()
    return jsonify(payroll_service.get_profile(employee_id))


@app.get("/payroll/month/<month>")
def payroll_month(month):
    employee_id = _authenticated_employee_id()
    return jsonify(payroll_service.get_payroll_for_month(employee_id, month))


@app.get("/payroll/latest")
def payroll_latest():
    employee_id = _authenticated_employee_id()
    month, data = payroll_service.get_latest_payroll(employee_id)
    return jsonify({"month": month, **data})


@app.get("/payroll/compare")
def payroll_compare():
    """?month_a=2026-06&month_b=2026-07"""
    employee_id = _authenticated_employee_id()
    month_a = request.args.get("month_a")
    month_b = request.args.get("month_b")
    return jsonify(payroll_service.compare_months(employee_id, month_a, month_b))


@app.get("/payroll/checklist")
def checklist():
    employee_id = _authenticated_employee_id()
    return jsonify(payroll_service.get_missing_proofs_checklist(employee_id))


# ---------------------------------------------------------------------------
# AI: document/data-grounded Q&A
# ---------------------------------------------------------------------------
@app.post("/ai/ask")
def ai_ask():
    employee_id = _authenticated_employee_id()
    question = (request.json or {}).get("question", "").strip()
    if not question:
        return jsonify({"error": "question is required"}), 400

    try:
        _, latest_payroll = payroll_service.get_latest_payroll(employee_id)
    except NotFoundError:
        latest_payroll = {}

    declared = payroll_service.get_declared_investments(employee_id)
    docs = [d["fields"] for d in ocr_service.get_documents(employee_id)]

    answer = ai_service.answer_question(
        employee_id=employee_id,
        question=question,
        payroll_context=latest_payroll,
        declared_investments=declared,
        uploaded_doc_fields=docs,
    )
    return jsonify({"question": question, "answer": answer})


# ---------------------------------------------------------------------------
# Tax-saving simulation
# ---------------------------------------------------------------------------
@app.post("/tax/simulate")
def tax_simulate():
    """Body: {"additional_80c_investment": 30000}"""
    employee_id = _authenticated_employee_id()
    body = request.json or {}
    additional = float(body.get("additional_80c_investment", 0))

    _, latest_payroll = payroll_service.get_latest_payroll(employee_id)
    declared = payroll_service.get_declared_investments(employee_id)
    current_80c = declared.get("section_80c", {}).get("declared_amount", 0)

    annual_gross = latest_payroll.get("gross_pay", 0) * 12

    result = tax_service.simulate_additional_80c(
        annual_gross=annual_gross,
        current_80c_declared=current_80c,
        additional_investment=additional,
    )

    explanation = None
    try:
        explanation = ai_service.simulate_tax_explanation(employee_id, result)
    except ai_service.AIServiceError as e:
        explanation = f"(AI explanation unavailable: {e})"

    return jsonify({"simulation": result, "explanation": explanation})


if __name__ == "__main__":
    app.run(debug=True, port=5000)
