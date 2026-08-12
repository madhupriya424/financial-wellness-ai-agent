# Personalized Financial Wellness & Tax AI Agent

An employee-facing prototype that explains payslips, answers questions about
salary/deductions, and runs simplified tax-saving simulations — grounded in
each employee's own payroll data only.

## 1. Setup

```bash
pip install -r requirements.txt
export LLM_WRAPPER_TOKEN="YOUR_LLM_WRAPPER_TOKEN"
python app.py
```

Server runs at `http://localhost:5000`.

Run tests:
```bash
pytest tests/
```

## 2. Architecture

```
app.py                  Flask API layer — routes only, no business logic
services/
  auth_service.py        Simulated login + bearer-token sessions; single
                          choke point (resolve_employee_id / assert_owns)
                          that every data-access path must go through
  payroll_service.py      Structured payroll queries, always scoped to the
                          requesting employee_id (mock data store)
  ocr_service.py          Mock OCR: turns an uploaded payslip into
                          structured fields; stores per-employee documents
  tax_service.py          Simplified Section 80C / slab-based tax
                          simulation (pure functions, no AI involved)
  ai_service.py            Calls the llm-wrapper API with a grounding
                          prompt; used for free-text Q&A and for
                          explaining tax simulation results in plain
                          language
data/mock_data.json      Mock employees, payroll history, declarations
tests/test_app.py        Unit tests + access-control / edge-case tests
```

Design principle: **the AI layer never decides who can see what.**
Every route resolves `employee_id` from the auth token first, then passes
*only that employee's* data into the AI prompt. The AI is used for
explanation and Q&A, not for authorization or for the actual tax math
(that's done in `tax_service.py` with deterministic code, then handed to
the AI just to phrase the explanation).

## 3. Grounding & hallucination safeguards

Every AI call in `ai_service.py` is wrapped with fixed instructions that:
- restrict answers to the JSON `DATA` block supplied in the prompt
  (that employee's payroll + declarations + uploaded doc fields only),
- require the model to name which field a number came from,
- require an explicit "I don't have that information" when data is
  missing, instead of estimating,
- forbid referencing any other employee's data,
- require a disclaimer that tax simulation output is a simplified
  estimate, not professional advice.

Because the tax numbers themselves are computed in `tax_service.py` (not
by the LLM), the AI is only ever asked to *explain* an already-correct
number — it can't hallucinate the math.

## 4. Mocked pieces (and how they'd become real)

| Mocked here | Real implementation |
|---|---|
| `employee_id` from a plaintext login call | SSO/OIDC login issuing a signed JWT, verified per-request |
| In-memory token → employee_id map | Redis/DB session store or stateless JWT validation |
| `mock_ocr_extract()` returns a canned result | Real OCR (e.g. Textract/Document AI) or send the file's base64 straight to the llm-wrapper's `pdfBase64`/`imageBase64` input and parse structured JSON out of the response |
| `data/mock_data.json` | Payroll system API / HRMS database, queried per-employee with row-level security |
| Flask dev server | WSGI server (gunicorn) behind HTTPS, with rate limiting and audit logging |

## 5. API usage

```bash
# 1. Login (mock) — get a token
curl -s -X POST localhost:5000/auth/login \
  -H "Content-Type: application/json" -d '{"employee_id":"EMP001"}'

TOKEN=<paste access_token>

# 2. Ask a grounded question
curl -s -X POST localhost:5000/ai/ask \
  -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" \
  -d '{"question":"Why is my net salary lower this month?"}'

# 3. Query structured payroll data
curl -s localhost:5000/payroll/latest -H "Authorization: Bearer $TOKEN"
curl -s "localhost:5000/payroll/compare?month_a=2026-06&month_b=2026-07" \
  -H "Authorization: Bearer $TOKEN"

# 4. Personalized proof checklist
curl -s localhost:5000/payroll/checklist -H "Authorization: Bearer $TOKEN"

# 5. Tax-saving simulation
curl -s -X POST localhost:5000/tax/simulate \
  -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" \
  -d '{"additional_80c_investment": 30000}'

# 6. Upload a payslip (mock OCR runs on it)
curl -s -X POST localhost:5000/payslip/upload \
  -H "Authorization: Bearer $TOKEN" --data-binary @payslip.pdf
```

Trying to query another employee's data with your own token is impossible
by construction — every route derives `employee_id` from the token itself,
never from a client-supplied parameter.

## 6. Assumptions & limitations

- Tax simulation uses simplified old-regime slabs, ignores cess/surcharge,
  and approximates the Section 87A rebate. **Not tax advice.**
- OCR is mocked with a canned response; the interface is designed so a
  real OCR/LLM-vision call is a drop-in replacement.
- Sessions are in-memory and reset on server restart — fine for a
  prototype, not for production.
- Only two mock employees are seeded; add more in `data/mock_data.json`.

## 7. Documented edge cases (see `tests/test_app.py`)

- Login with an unknown employee ID → rejected
- Missing / malformed / expired / invalid Authorization header → rejected
- Attempting to read another employee's payroll record → denied
- Querying a payroll month that doesn't exist → clear `NotFoundError`
- Tax simulation requesting more 80C investment than the ₹150,000 cap
  allows → correctly caps the usable amount and resulting saving
- Employee with all proofs already submitted → checklist returns
  "no outstanding proofs" instead of a false positive

## 8. Bonus features implemented

- Payslip comparison across months (`GET /payroll/compare`)
- Personalized checklist of missing investment proofs (`GET /payroll/checklist`)
- Step-by-step AI explanation of tax simulation results, generated from
  the pre-computed (non-hallucinated) numbers
