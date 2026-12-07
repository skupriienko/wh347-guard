"""Unit tests for DOL Form WH-347 / Davis-Bacon compliance rules."""

from __future__ import annotations

from dataclasses import replace
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from wh347_davis_bacon_guard.engine import (
    check_apprentice_ratio,
    validate_ein,
    validate_payroll,
    validate_wage_determination_id,
    verify_receipt,
)
from wh347_davis_bacon_guard.license_guard import LicenseError, check_license, require_license
from wh347_davis_bacon_guard.models import (
    CertifiedPayrollSubmission,
    WageClassification,
    WorkerPayrollRow,
)


def _cls() -> WageClassification:
    return WageClassification(
        classification="Electrician",
        prevailing_base_rate=Decimal("50.00"),
        prevailing_fringe_rate=Decimal("15.00"),
        max_apprentice_per_journeyworker=(1, 3),
    )


def _jw(**overrides: object) -> WorkerPayrollRow:
    base = WorkerPayrollRow(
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
    if not overrides:
        return base
    return replace(base, **overrides)  # type: ignore[arg-type]


def _submission(workers: tuple[WorkerPayrollRow, ...]) -> CertifiedPayrollSubmission:
    return CertifiedPayrollSubmission(
        payroll_number=1,
        week_ending=date(2026, 6, 13),
        project_name="Federal Courthouse Annex",
        contract_number="GS-09P-26-001",
        wage_determination_id="CA20260001",
        contractor_name="Apex Electrical LLC",
        contractor_ein="12-3456789",
        classifications=(_cls(),),
        workers=workers,
        statement_of_compliance_signed=True,
        signatory_name="Jane Officer",
        signatory_title="Payroll Manager",
    )


def test_wd_id_and_ein_validation() -> None:
    assert validate_wage_determination_id("CA20260001")[0] is True
    assert validate_wage_determination_id("ZZ20260001")[0] is False
    assert validate_wage_determination_id("BAD")[0] is False
    assert validate_ein("12-3456789")[0] is True
    assert validate_ein("00-1234567")[0] is False


def test_valid_payroll_and_canonical_receipt() -> None:
    sub = _submission((_jw(),))
    report = validate_payroll(sub)
    assert report.valid is True
    assert report.error_count == 0
    assert verify_receipt(sub, report.receipt_sha256) is True


def test_prevailing_wage_floor_and_overtime_violation() -> None:
    underpaid = _jw(
        actual_base_rate=Decimal("40.00"),
        actual_overtime_rate=Decimal("60.00"),
        reported_gross_pay=Decimal("1900.00"),
        reported_net_pay=Decimal("1368.31"),
    )
    report = validate_payroll(_submission((underpaid,)))
    assert report.valid is False
    rules = {f.rule_id for f in report.findings}
    assert "RULE-02-PREVAILING-WAGE-FLOOR" in rules
    assert "RULE-03-OVERTIME-CWHSSA" in rules


def test_apprentice_ratio_and_registration_enforcement() -> None:
    assert check_apprentice_ratio(1, 3, (1, 3))[0] is True
    assert check_apprentice_ratio(2, 3, (1, 3))[0] is False
    assert check_apprentice_ratio(1, 0, (1, 3))[0] is False

    app = WorkerPayrollRow(
        worker_id="A-1",
        worker_name="Apprentice One",
        classification="Electrician",
        role="APPRENTICE",
        regular_hours=Decimal("40.0"),
        overtime_hours=Decimal("0.0"),
        actual_base_rate=Decimal("30.00"),
        actual_overtime_rate=Decimal("45.00"),
        bona_fide_fringe_hourly=Decimal("10.00"),
        cash_in_lieu_fringe_hourly=Decimal("0.00"),
        reported_gross_pay=Decimal("1200.00"),
        reported_net_pay=Decimal("1200.00"),
        apprentice_program_id="DOL-CA-1001",
        apprentice_step_pct=Decimal("0.60"),
    )
    # 1 apprentice with 0 journeyworkers -> ratio violation
    report = validate_payroll(_submission((app,)))
    assert report.valid is False
    assert any(f.rule_id == "RULE-05-APPRENTICE-RATIO" for f in report.findings)


def test_license_guard_community_and_enforced(tmp_path: Path) -> None:
    assert check_license(enforce=False).authorized is True
    missing = tmp_path / "missing"
    assert check_license(enforce=True, license_key="bad", key_path=missing).authorized is False
    with pytest.raises(LicenseError):
        require_license(enforce=True, license_key="bad", key_path=missing)

    key_file = tmp_path / "license.key"
    key_file.write_text("wh347_live_test_token_123456", encoding="utf-8")
    status = require_license(enforce=True, key_path=key_file)
    assert status.authorized is True
    assert status.tier == "enterprise"
