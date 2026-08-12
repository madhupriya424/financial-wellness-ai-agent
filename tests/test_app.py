"""
Basic test cases / documented edge cases.

Run with: pytest tests/
"""
import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest
from services import auth_service, payroll_service, tax_service
from services.auth_service import AuthError
from services.payroll_service import NotFoundError

KNOWN_IDS = ["EMP001", "EMP002"]


# ---------------------------------------------------------------------------
# Auth / access control edge cases
# ---------------------------------------------------------------------------
def test_login_unknown_employee_rejected():
    with pytest.raises(AuthError):
        auth_service.login("GHOST999", KNOWN_IDS)


def test_valid_login_and_token_resolves_correct_employee():
    token = auth_service.login("EMP001", KNOWN_IDS)
    resolved = auth_service.resolve_employee_id(f"Bearer {token}")
    assert resolved == "EMP001"


def test_missing_auth_header_rejected():
    with pytest.raises(AuthError):
        auth_service.resolve_employee_id("")


def test_malformed_auth_header_rejected():
    with pytest.raises(AuthError):
        auth_service.resolve_employee_id("Token abc123")  # wrong scheme


def test_invalid_token_rejected():
    with pytest.raises(AuthError):
        auth_service.resolve_employee_id("Bearer not-a-real-token")


def test_cross_user_access_denied():
    with pytest.raises(AuthError):
        auth_service.assert_owns(resource_employee_id="EMP002", requesting_employee_id="EMP001")


def test_same_user_access_allowed():
    # Should not raise
    auth_service.assert_owns(resource_employee_id="EMP001", requesting_employee_id="EMP001")


# ---------------------------------------------------------------------------
# Payroll query edge cases
# ---------------------------------------------------------------------------
def test_get_payroll_for_missing_month_raises():
    with pytest.raises(NotFoundError):
        payroll_service.get_payroll_for_month("EMP001", "1999-01")


def test_get_payroll_for_unknown_employee_raises():
    with pytest.raises(NotFoundError):
        payroll_service.get_payroll_for_month("GHOST999", "2026-07")


def test_get_latest_payroll_returns_most_recent_month():
    month, data = payroll_service.get_latest_payroll("EMP001")
    assert month == "2026-07"
    assert data["net_pay"] == 81800


def test_compare_months_computes_net_pay_delta():
    result = payroll_service.compare_months("EMP001", "2026-06", "2026-07")
    assert result["diff"]["net_pay"]["from"] == 83100
    assert result["diff"]["net_pay"]["to"] == 81800
    assert result["diff"]["net_pay"]["change"] == -1300


def test_checklist_flags_missing_80c_proof():
    checklist = payroll_service.get_missing_proofs_checklist("EMP001")
    items = [c["item"] for c in checklist]
    assert "Section 80C investment proof" in items


def test_checklist_no_missing_items_when_proof_submitted():
    checklist = payroll_service.get_missing_proofs_checklist("EMP002")
    statuses = [c["status"] for c in checklist]
    assert "missing" not in statuses


# ---------------------------------------------------------------------------
# Tax simulation edge cases
# ---------------------------------------------------------------------------
def test_tax_simulation_respects_80c_cap():
    result = tax_service.simulate_additional_80c(
        annual_gross=1200000, current_80c_declared=140000, additional_investment=50000
    )
    # Only 10,000 more is usable before hitting the 150,000 cap
    assert result["additional_investment_usable"] == 10000


def test_tax_simulation_zero_investment_gives_zero_saving():
    result = tax_service.simulate_additional_80c(
        annual_gross=1200000, current_80c_declared=150000, additional_investment=50000
    )
    assert result["additional_investment_usable"] == 0
    assert result["estimated_annual_tax_saving"] == 0


def test_tax_simulation_below_rebate_threshold_has_zero_tax():
    result = tax_service.simulate_additional_80c(
        annual_gross=480000, current_80c_declared=0, additional_investment=0
    )
    assert result["estimated_tax_before"] == 0
