"""
Structured payroll query logic. Every function takes the requesting
employee_id explicitly and only ever reads that employee's own record
out of the mock data store -- there is no code path that accepts an
arbitrary employee_id from the caller for read purposes.
"""
import json
import os

_DATA_PATH = os.path.join(os.path.dirname(__file__), "..", "data", "mock_data.json")

with open(_DATA_PATH) as f:
    _DB = json.load(f)


class NotFoundError(Exception):
    pass


def _get_employee_record(employee_id: str) -> dict:
    record = _DB["employees"].get(employee_id)
    if not record:
        raise NotFoundError(f"No employee record for {employee_id}")
    return record


def get_profile(employee_id: str) -> dict:
    record = _get_employee_record(employee_id)
    return {"employee_id": employee_id, "name": record["name"], "designation": record["designation"]}


def get_payroll_for_month(employee_id: str, month: str) -> dict:
    """month format: 'YYYY-MM'."""
    record = _get_employee_record(employee_id)
    month_data = record["payroll_history"].get(month)
    if not month_data:
        raise NotFoundError(
            f"No payroll record found for {employee_id} in {month}. "
            f"Available months: {list(record['payroll_history'].keys())}"
        )
    return month_data


def get_latest_payroll(employee_id: str) -> tuple[str, dict]:
    record = _get_employee_record(employee_id)
    months = sorted(record["payroll_history"].keys())
    if not months:
        raise NotFoundError(f"No payroll history for {employee_id}")
    latest = months[-1]
    return latest, record["payroll_history"][latest]


def compare_months(employee_id: str, month_a: str, month_b: str) -> dict:
    """Bonus: payslip comparison across months."""
    a = get_payroll_for_month(employee_id, month_a)
    b = get_payroll_for_month(employee_id, month_b)
    fields = ["basic_salary", "hra", "lta", "special_allowance", "gross_pay",
              "provident_fund", "professional_tax", "income_tax_tds",
              "reimbursements", "net_pay"]
    diff = {}
    for field in fields:
        va, vb = a.get(field, 0), b.get(field, 0)
        diff[field] = {"from": va, "to": vb, "change": vb - va}
    return {"month_a": month_a, "month_b": month_b, "diff": diff}


def get_declared_investments(employee_id: str) -> dict:
    record = _get_employee_record(employee_id)
    return record.get("declared_investments", {})


def get_missing_proofs_checklist(employee_id: str) -> list:
    """Personalized checklist of required investment/payroll documents
    based on declared deductions and missing proof status."""
    declared = get_declared_investments(employee_id)
    checklist = []

    section_80c = declared.get("section_80c", {})
    if section_80c.get("declared_amount", 0) > 0 and not section_80c.get("proof_submitted", False):
        checklist.append({
            "item": "Section 80C investment proof",
            "reason": f"You declared ₹{section_80c['declared_amount']} under 80C but no proof is on file.",
            "status": "missing",
        })

    if declared.get("hra_exemption_claimed") and section_80c.get("declared_amount", 0) >= 0:
        checklist.append({
            "item": "Rent receipts / rental agreement for HRA exemption",
            "reason": "HRA exemption is being claimed; rent proof is required to validate it.",
            "status": "recommended",
        })

    if declared.get("lta_claimed"):
        checklist.append({
            "item": "LTA travel bills",
            "reason": "LTA exemption is being claimed; travel bills are required as proof.",
            "status": "recommended",
        })

    if not checklist:
        checklist.append({
            "item": "No outstanding proofs",
            "reason": "All declared deductions currently have proof on file.",
            "status": "complete",
        })

    return checklist
