"""
Simplified tax-saving simulation.

ASSUMPTIONS (documented, not production tax advice):
- Uses simplified Indian old-regime slab rates for illustration only.
- Ignores cess, surcharge, standard deduction nuances, and rebate
  edge cases beyond a basic 87A approximation.
- Section 80C is capped at INR 150,000 total.
- All amounts are annualized from the latest available monthly payroll
  data (monthly gross x 12) unless YTD figures are supplied.
"""

_SLABS = [
    (250000, 0.0),
    (500000, 0.05),
    (1000000, 0.20),
    (float("inf"), 0.30),
]

SECTION_80C_LIMIT = 150000


def _estimate_tax(taxable_income: float) -> float:
    """Very simplified old-regime slab calculation for illustration."""
    tax = 0.0
    lower = 0
    for upper, rate in _SLABS:
        if taxable_income > lower:
            taxed_amount = min(taxable_income, upper) - lower
            tax += taxed_amount * rate
        lower = upper
        if taxable_income <= upper:
            break

    # Simplified Section 87A-style rebate approximation
    if taxable_income <= 500000:
        tax = 0.0

    return round(tax, 2)


def simulate_additional_80c(annual_gross: float, current_80c_declared: float,
                             additional_investment: float) -> dict:
    current_80c_declared = min(current_80c_declared, SECTION_80C_LIMIT)
    new_80c_total = min(current_80c_declared + additional_investment, SECTION_80C_LIMIT)
    actually_usable = new_80c_total - current_80c_declared

    taxable_before = max(annual_gross - current_80c_declared, 0)
    taxable_after = max(annual_gross - new_80c_total, 0)

    tax_before = _estimate_tax(taxable_before)
    tax_after = _estimate_tax(taxable_after)

    return {
        "annual_gross_assumed": annual_gross,
        "current_80c_declared": current_80c_declared,
        "additional_investment_requested": additional_investment,
        "additional_investment_usable": round(actually_usable, 2),
        "section_80c_limit": SECTION_80C_LIMIT,
        "estimated_taxable_income_before": taxable_before,
        "estimated_taxable_income_after": taxable_after,
        "estimated_tax_before": tax_before,
        "estimated_tax_after": tax_after,
        "estimated_annual_tax_saving": round(tax_before - tax_after, 2),
        "assumptions": (
            "Simplified old-regime slabs, no cess/surcharge, "
            "approximate Section 87A rebate below ₹5L taxable income, "
            "Section 80C capped at ₹150,000 total. Not tax advice."
        ),
    }
