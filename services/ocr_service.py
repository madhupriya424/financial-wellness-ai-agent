"""
Mock OCR service.

Real implementation would send the uploaded PDF/image to an OCR
provider (e.g. Textract, Google Document AI) or to the llm-wrapper's
pdfBase64/imageBase64 input, then parse the response into structured
fields. Here we simulate that pipeline with a deterministic mock so
the rest of the system (grounding, access control, AI explanation)
can be demonstrated without a real OCR dependency.

In-memory store: employee_id -> list of parsed payslip documents.
"""

import uuid
from datetime import datetime
from typing import Optional


_UPLOADED_DOCS = {}  # employee_id -> [ {doc_id, uploaded_at, fields, raw_confidence} ]

# A canned OCR output to simulate reading a payslip.
_MOCK_OCR_RESULTS = [
    {
        "basic_salary": 60000,
        "hra": 24000,
        "lta": 0,
        "special_allowance": 15000,
        "gross_pay": 99000,
        "provident_fund": 7200,
        "professional_tax": 200,
        "income_tax_tds": 9800,
        "reimbursements": 0,
        "net_pay": 81800,
        "pay_period": "2026-07",
        "ocr_confidence": 0.94,
    }
]


def mock_ocr_extract(
    file_bytes: Optional[bytes],
    filename: Optional[str]
) -> dict:
    """
    Pretend to run OCR on the uploaded file and return structured
    fields. `file_bytes` is accepted for interface realism but unused
    by the mock -- swap this function body for a real OCR/LLM call.

    Real version:
        base64_payload = base64.b64encode(file_bytes).decode()
        call llm-wrapper /llm/query with:
        {
            "prompt": "Extract these payslip fields as JSON: ...",
            "pdfBase64": base64_payload
        }
        then json.loads the model's response (with validation/retry).
    """
    return dict(_MOCK_OCR_RESULTS[0])


def store_document(employee_id: str, extracted_fields: dict) -> dict:
    doc = {
        "doc_id": str(uuid.uuid4()),
        "employee_id": employee_id,
        "uploaded_at": datetime.utcnow().isoformat(),
        "fields": extracted_fields,
    }

    _UPLOADED_DOCS.setdefault(employee_id, []).append(doc)
    return doc


def get_documents(employee_id: str) -> list:
    return _UPLOADED_DOCS.get(employee_id, [])