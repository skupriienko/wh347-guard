"""Quickstart example for wh347-guard: DOL Form WH-347 & Davis-Bacon compliance check."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from wh347_guard import (
    CertifiedPayrollSubmission,
    WageClassification,
    WorkerPayrollRow,
    validate_payroll,
)


def main() -> None:
    cls = WageClassification(
        classification="Electrician",
        prevailing_base_rate=Decimal("50.00"),
        prevailing_fringe_rate=Decimal("15.00"),
        max_apprentice_per_journeyworker=(1, 3),
    )
    worker = WorkerPayrollRow(
        worker_id="W-001",
        worker_name="John Builder",
        classification="Electrician",
        role="JOURNEYWORKER",
        regular_hours=Decimal("40.0"),
        overtime_hours=Decimal("5.0"),
        actual_base_rate=Decimal("50.00"),
        actual_overtime_rate=Decimal("75.00"),
        bona_fide_fringe_hourly=Decimal("15.00"),
        cash_in_lieu_fringe_hourly=Decimal("0.00"),
        reported_gross_pay=Decimal("2375.00"),
        fica_tax=Decimal("181.69"),
        federal_withholding=Decimal("250.00"),
        state_withholding=Decimal("100.00"),
        reported_net_pay=Decimal("1843.31"),
    )
    submission = CertifiedPayrollSubmission(
        payroll_number=1,
        week_ending=date(2026, 6, 13),
        project_name="Federal Courthouse Annex",
        contract_number="GS-09P-26-001",
        wage_determination_id="CA20260001",
        contractor_name="Apex Electrical LLC",
        contractor_ein="12-3456789",
        classifications=(cls,),
        workers=(worker,),
        statement_of_compliance_signed=True,
        signatory_name="Jane Officer",
        signatory_title="Payroll Manager",
    )
    report = validate_payroll(submission)
    print("Valid:", report.valid)
    print("Receipt SHA-256:", report.receipt_sha256)
    print("Findings:", len(report.findings))


if __name__ == "__main__":
    main()
