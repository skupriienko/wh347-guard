"""Mutation tests verifying single-field perturbations alter reports and receipts."""

from __future__ import annotations

from dataclasses import replace
from datetime import date
from decimal import Decimal

from wh347_davis_bacon_guard.engine import validate_payroll
from wh347_davis_bacon_guard.models import (
    CertifiedPayrollSubmission,
    WageClassification,
    WorkerPayrollRow,
)


def _base_sub() -> CertifiedPayrollSubmission:
    worker = WorkerPayrollRow(
        worker_id="M-1",
        worker_name="Jane",
        classification="Carpenter",
        role="JOURNEYWORKER",
        regular_hours=Decimal("40.0"),
        overtime_hours=Decimal("0.0"),
        actual_base_rate=Decimal("40.00"),
        actual_overtime_rate=Decimal("60.00"),
        bona_fide_fringe_hourly=Decimal("10.00"),
        cash_in_lieu_fringe_hourly=Decimal("0.00"),
        reported_gross_pay=Decimal("1600.00"),
        reported_net_pay=Decimal("1600.00"),
    )
    return CertifiedPayrollSubmission(
        payroll_number=1,
        week_ending=date(2026, 8, 1),
        project_name="School",
        contract_number="CON-1",
        wage_determination_id="NY20260002",
        contractor_name="BuildCo",
        contractor_ein="12-3456789",
        classifications=(WageClassification("Carpenter", Decimal("40.00"), Decimal("10.00")),),
        workers=(worker,),
        statement_of_compliance_signed=True,
        signatory_name="Boss",
    )


def test_mutation_one_cent_gross_delta_changes_receipt() -> None:
    sub1 = _base_sub()
    w2 = replace(sub1.workers[0], reported_gross_pay=Decimal("1600.01"))
    sub2 = replace(sub1, workers=(w2,))
    assert validate_payroll(sub1).receipt_sha256 != validate_payroll(sub2).receipt_sha256


def test_mutation_unsigned_statement_of_compliance_fails() -> None:
    sub = replace(_base_sub(), statement_of_compliance_signed=False)
    rep = validate_payroll(sub)
    assert rep.valid is False
    assert any(f.rule_id == "RULE-07-CANONICAL-RECEIPT" for f in rep.findings)


def test_mutation_regular_hours_41_triggers_cwhssa_error() -> None:
    sub = _base_sub()
    w_bad = replace(sub.workers[0], regular_hours=Decimal("41.0"))
    rep = validate_payroll(replace(sub, workers=(w_bad,)))
    assert rep.valid is False
    assert any(f.rule_id == "RULE-03-OVERTIME-CWHSSA" for f in rep.findings)
