"""Property-based tests for WH-347 ratios, prevailing floors, and receipts."""

from __future__ import annotations

import random
from datetime import date
from decimal import Decimal

from wh347_davis_bacon_guard.engine import (
    check_apprentice_ratio,
    validate_ein,
    validate_payroll,
)
from wh347_davis_bacon_guard.models import (
    CertifiedPayrollSubmission,
    WageClassification,
    WorkerPayrollRow,
)


def test_property_apprentice_ratio_monotonic() -> None:
    for jw in range(1, 15):
        max_app = jw // 3
        for app in range(0, max_app + 3):
            ok, _ = check_apprentice_ratio(app, jw, (1, 3))
            assert ok is (app <= max_app)


def test_property_identical_ein_digits_always_rejected() -> None:
    for d in "0123456789":
        assert validate_ein(d * 9)[0] is False


def test_property_receipt_deterministic_across_runs() -> None:
    rng = random.Random(101)
    cls_spec = WageClassification("Laborer", Decimal("30.00"), Decimal("10.00"))
    for idx in range(20):
        hours = Decimal(rng.randint(10, 40))
        gross = (hours * Decimal("30.00")).quantize(Decimal("0.01"))
        worker = WorkerPayrollRow(
            worker_id=f"P-{idx}",
            worker_name="Worker",
            classification="Laborer",
            role="JOURNEYWORKER",
            regular_hours=hours,
            overtime_hours=Decimal("0"),
            actual_base_rate=Decimal("30.00"),
            actual_overtime_rate=Decimal("45.00"),
            bona_fide_fringe_hourly=Decimal("10.00"),
            cash_in_lieu_fringe_hourly=Decimal("0.00"),
            reported_gross_pay=gross,
            reported_net_pay=gross,
        )
        sub = CertifiedPayrollSubmission(
            payroll_number=idx + 1,
            week_ending=date(2026, 7, 4),
            project_name="Bridge",
            contract_number="C-1",
            wage_determination_id="TX20260005",
            contractor_name="Builder Inc",
            contractor_ein="12-3456789",
            classifications=(cls_spec,),
            workers=(worker,),
            statement_of_compliance_signed=True,
            signatory_name="Signatory",
        )
        r1 = validate_payroll(sub)
        r2 = validate_payroll(sub)
        assert r1.receipt_sha256 == r2.receipt_sha256
        assert len(r1.receipt_sha256) == 64
