"""Typed domain models for US DOL Form WH-347 / Davis-Bacon Certified Payroll."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Any, Literal

Severity = Literal["ERROR", "WARNING", "INFO"]
WorkerRole = Literal["JOURNEYWORKER", "APPRENTICE"]


@dataclass(frozen=True, slots=True)
class ValidationFinding:
    """Single deterministic compliance finding for a WH-347 payroll or worker row."""

    rule_id: str
    severity: Severity
    field: str
    message: str
    worker_index: int | None = None

    def to_dict(self) -> dict[str, Any]:
        """Serialize finding to a JSON-compatible dictionary."""
        return {
            "rule_id": self.rule_id,
            "severity": self.severity,
            "field": self.field,
            "message": self.message,
            "worker_index": self.worker_index,
        }


@dataclass(frozen=True, slots=True)
class WageClassification:
    """Prevailing wage rate and apprentice ratio specification for a labor classification."""

    classification: str
    prevailing_base_rate: Decimal
    prevailing_fringe_rate: Decimal
    max_apprentice_per_journeyworker: tuple[int, int] = (1, 3)


@dataclass(frozen=True, slots=True)
class WorkerPayrollRow:
    """Single worker line item on DOL Form WH-347."""

    worker_id: str
    worker_name: str
    classification: str
    role: WorkerRole
    regular_hours: Decimal
    overtime_hours: Decimal
    actual_base_rate: Decimal
    actual_overtime_rate: Decimal
    bona_fide_fringe_hourly: Decimal
    cash_in_lieu_fringe_hourly: Decimal
    reported_gross_pay: Decimal
    fica_tax: Decimal = Decimal("0")
    federal_withholding: Decimal = Decimal("0")
    state_withholding: Decimal = Decimal("0")
    authorized_other_deductions: Decimal = Decimal("0")
    reported_net_pay: Decimal = Decimal("0")
    daily_hours: tuple[Decimal, ...] | None = None
    apprentice_program_id: str | None = None
    apprentice_step_pct: Decimal | None = None


@dataclass(frozen=True, slots=True)
class CertifiedPayrollSubmission:
    """Complete DOL Form WH-347 weekly certified payroll submission."""

    payroll_number: int
    week_ending: date
    project_name: str
    contract_number: str
    wage_determination_id: str
    contractor_name: str
    contractor_ein: str
    classifications: tuple[WageClassification, ...]
    workers: tuple[WorkerPayrollRow, ...]
    statement_of_compliance_signed: bool = True
    signatory_name: str = ""
    signatory_title: str = ""


@dataclass(frozen=True, slots=True)
class GuardReport:
    """Complete WH-347 compliance report with canonical SHA-256 receipt."""

    valid: bool
    payroll_number: int
    week_ending: str
    wage_determination_id: str
    worker_count: int
    error_count: int
    warning_count: int
    total_gross_pay: str
    total_net_pay: str
    findings: tuple[ValidationFinding, ...]
    receipt_sha256: str
    engine_version: str

    def to_dict(self) -> dict[str, Any]:
        """Serialize report to a JSON-compatible dictionary."""
        return {
            "valid": self.valid,
            "payroll_number": self.payroll_number,
            "week_ending": self.week_ending,
            "wage_determination_id": self.wage_determination_id,
            "worker_count": self.worker_count,
            "error_count": self.error_count,
            "warning_count": self.warning_count,
            "total_gross_pay": self.total_gross_pay,
            "total_net_pay": self.total_net_pay,
            "findings": [f.to_dict() for f in self.findings],
            "receipt_sha256": self.receipt_sha256,
            "engine_version": self.engine_version,
        }
