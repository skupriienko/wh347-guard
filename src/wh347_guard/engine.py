"""Deterministic US DOL Form WH-347 / Davis-Bacon & CWHSSA compliance engine."""

from __future__ import annotations

import hashlib
import hmac
import json
import re
from datetime import date
from decimal import Decimal, InvalidOperation
from typing import Any

from wh347_guard.models import (
    CertifiedPayrollSubmission,
    GuardReport,
    ValidationFinding,
    WageClassification,
    WorkerPayrollRow,
    WorkerRole,
)

ENGINE_VERSION = "0.1.2"
REGULAR_HOURS_CAP = Decimal("40.0")
OVERTIME_MULTIPLIER = Decimal("1.5")
PAY_TOLERANCE = Decimal("0.02")

_WD_PATTERN = re.compile(r"^([A-Z]{2})(20\d{2})(\d{4})$")
_US_JURISDICTIONS = frozenset(
    {
        "AL",
        "AK",
        "AZ",
        "AR",
        "CA",
        "CO",
        "CT",
        "DE",
        "FL",
        "GA",
        "HI",
        "ID",
        "IL",
        "IN",
        "IA",
        "KS",
        "KY",
        "LA",
        "ME",
        "MD",
        "MA",
        "MI",
        "MN",
        "MS",
        "MO",
        "MT",
        "NE",
        "NV",
        "NH",
        "NJ",
        "NM",
        "NY",
        "NC",
        "ND",
        "OH",
        "OK",
        "OR",
        "PA",
        "RI",
        "SC",
        "SD",
        "TN",
        "TX",
        "UT",
        "VT",
        "VA",
        "WA",
        "WV",
        "WI",
        "WY",
        "DC",
        "PR",
        "VI",
        "GU",
        "AS",
        "MP",
    }
)
_INVALID_EIN_PREFIXES = frozenset(
    {
        "00",
        "07",
        "08",
        "09",
        "17",
        "18",
        "19",
        "28",
        "29",
        "49",
        "69",
        "70",
        "78",
        "79",
        "89",
        "96",
        "97",
    }
)


def validate_wage_determination_id(wd_id: str) -> tuple[bool, str]:
    """Validate DOL SAM.gov Wage Determination ID (e.g. CA20260001)."""
    cleaned = wd_id.strip().upper()
    m = _WD_PATTERN.match(cleaned)
    if not m:
        return (False, "Wage Determination ID must match SSYYYYNNNN (e.g. CA20260001).")
    state, year_str, _seq = m.groups()
    if state not in _US_JURISDICTIONS:
        return (False, f"Invalid US state/territory code in Wage Determination ID: {state}.")
    year = int(year_str)
    if year < 2000 or year > 2099:
        return (False, f"Out-of-range year in Wage Determination ID: {year}.")
    return (True, f"Valid Wage Determination ID ({cleaned}).")


def validate_ein(ein: str) -> tuple[bool, str]:
    """Validate contractor 9-digit IRS EIN."""
    digits = re.sub(r"[\s-]", "", ein.strip())
    if len(digits) != 9 or not digits.isdigit():
        return (False, "Contractor EIN must contain 9 digits.")
    if len(set(digits)) == 1:
        return (False, "Contractor EIN cannot consist of 9 identical digits.")
    if digits[:2] in _INVALID_EIN_PREFIXES:
        return (False, f"Invalid IRS EIN prefix: {digits[:2]}.")
    return (True, f"{digits[:2]}-{digits[2:]}")


def check_apprentice_ratio(
    apprentices: int,
    journeyworkers: int,
    max_ratio: tuple[int, int] = (1, 3),
) -> tuple[bool, str]:
    """Enforce 29 CFR 5.5(a)(4) apprentice-to-journeyworker ratio."""
    max_app, per_jw = max_ratio
    if apprentices < 0 or journeyworkers < 0:
        return (False, "Worker counts cannot be negative.")
    if max_app <= 0 or per_jw <= 0:
        return (False, "Ratio bounds must be positive integers.")
    if apprentices == 0:
        return (True, "No apprentices present; ratio satisfied.")
    if journeyworkers == 0:
        return (
            False,
            f"Apprentice ratio violated: {apprentices} apprentice(s) with 0 journeyworkers.",
        )
    # Cross-multiply to avoid floating-point division
    if apprentices * per_jw > max_app * journeyworkers:
        return (
            False,
            f"Apprentice ratio {apprentices}:{journeyworkers} exceeds allowed {max_app}:{per_jw}.",
        )
    return (True, f"Apprentice ratio {apprentices}:{journeyworkers} within {max_app}:{per_jw}.")


def _check_worker_row(
    worker: WorkerPayrollRow,
    idx: int,
    cls_spec: WageClassification | None,
) -> list[ValidationFinding]:
    findings: list[ValidationFinding] = []

    if worker.regular_hours < Decimal("0") or worker.overtime_hours < Decimal("0"):
        findings.append(
            ValidationFinding(
                rule_id="RULE-03-OVERTIME-CWHSSA",
                severity="ERROR",
                field="regular_hours",
                message="Regular and overtime hours cannot be negative.",
                worker_index=idx,
            )
        )
    if worker.regular_hours > REGULAR_HOURS_CAP:
        findings.append(
            ValidationFinding(
                rule_id="RULE-03-OVERTIME-CWHSSA",
                severity="ERROR",
                field="regular_hours",
                message=(
                    f"Regular hours ({worker.regular_hours}) exceed 40.0h CWHSSA threshold; "
                    "excess must be recorded as overtime_hours."
                ),
                worker_index=idx,
            )
        )
    if worker.daily_hours is not None:
        if len(worker.daily_hours) != 7:
            findings.append(
                ValidationFinding(
                    rule_id="RULE-03-OVERTIME-CWHSSA",
                    severity="ERROR",
                    field="daily_hours",
                    message="daily_hours must contain exactly 7 daily entries.",
                    worker_index=idx,
                )
            )
        elif sum(worker.daily_hours, Decimal("0")) != (
            worker.regular_hours + worker.overtime_hours
        ):
            findings.append(
                ValidationFinding(
                    rule_id="RULE-03-OVERTIME-CWHSSA",
                    severity="ERROR",
                    field="daily_hours",
                    message="Sum of daily_hours does not match regular_hours + overtime_hours.",
                    worker_index=idx,
                )
            )

    if worker.bona_fide_fringe_hourly < Decimal("0") or worker.cash_in_lieu_fringe_hourly < Decimal(
        "0"
    ):
        findings.append(
            ValidationFinding(
                rule_id="RULE-04-FRINGE-BENEFIT-CREDIT",
                severity="ERROR",
                field="bona_fide_fringe_hourly",
                message="Fringe benefit hourly amounts cannot be negative.",
                worker_index=idx,
            )
        )

    if cls_spec is None:
        findings.append(
            ValidationFinding(
                rule_id="RULE-02-PREVAILING-WAGE-FLOOR",
                severity="ERROR",
                field="classification",
                message=f"Unknown labor classification: {worker.classification!r}.",
                worker_index=idx,
            )
        )
    else:
        total_fringe_hourly = worker.bona_fide_fringe_hourly + worker.cash_in_lieu_fringe_hourly
        total_hourly_comp = worker.actual_base_rate + total_fringe_hourly

        if worker.role == "JOURNEYWORKER":
            required_total = cls_spec.prevailing_base_rate + cls_spec.prevailing_fringe_rate
            if total_hourly_comp < required_total:
                findings.append(
                    ValidationFinding(
                        rule_id="RULE-02-PREVAILING-WAGE-FLOOR",
                        severity="ERROR",
                        field="actual_base_rate",
                        message=(
                            f"Journeyworker hourly compensation ({total_hourly_comp:.2f}) is below "
                            f"prevailing total ({required_total:.2f})."
                        ),
                        worker_index=idx,
                    )
                )
            min_ot_rate = (cls_spec.prevailing_base_rate * OVERTIME_MULTIPLIER).quantize(
                Decimal("0.01")
            )
        else:
            # APPRENTICE checks (RULE-05-APPRENTICE-RATIO)
            if not worker.apprentice_program_id or not worker.apprentice_program_id.strip():
                findings.append(
                    ValidationFinding(
                        rule_id="RULE-05-APPRENTICE-RATIO",
                        severity="ERROR",
                        field="apprentice_program_id",
                        message="Apprentice requires a registered DOL/SAA apprentice_program_id.",
                        worker_index=idx,
                    )
                )
            pct = worker.apprentice_step_pct
            if pct is None or pct <= Decimal("0") or pct > Decimal("1"):
                findings.append(
                    ValidationFinding(
                        rule_id="RULE-05-APPRENTICE-RATIO",
                        severity="ERROR",
                        field="apprentice_step_pct",
                        message="Apprentice requires apprentice_step_pct in (0, 1.0].",
                        worker_index=idx,
                    )
                )
                min_ot_rate = (cls_spec.prevailing_base_rate * OVERTIME_MULTIPLIER).quantize(
                    Decimal("0.01")
                )
            else:
                req_app_base = (cls_spec.prevailing_base_rate * pct).quantize(Decimal("0.01"))
                if worker.actual_base_rate + total_fringe_hourly < req_app_base:
                    findings.append(
                        ValidationFinding(
                            rule_id="RULE-05-APPRENTICE-RATIO",
                            severity="ERROR",
                            field="actual_base_rate",
                            message=(
                                f"Apprentice rate "
                                f"({worker.actual_base_rate + total_fringe_hourly:.2f}) "
                                f"is below step floor ({req_app_base:.2f})."
                            ),
                            worker_index=idx,
                        )
                    )
                min_ot_rate = (req_app_base * OVERTIME_MULTIPLIER).quantize(Decimal("0.01"))

        if worker.overtime_hours > Decimal("0") and worker.actual_overtime_rate < min_ot_rate:
            findings.append(
                ValidationFinding(
                    rule_id="RULE-03-OVERTIME-CWHSSA",
                    severity="ERROR",
                    field="actual_overtime_rate",
                    message=(
                        f"CWHSSA overtime rate ({worker.actual_overtime_rate:.2f}) is below "
                        f"1.5x required base ({min_ot_rate:.2f})."
                    ),
                    worker_index=idx,
                )
            )

    # RULE-06-GROSS-NET-RECONCILIATION
    total_hours = worker.regular_hours + worker.overtime_hours
    expected_gross = (
        worker.regular_hours * worker.actual_base_rate
        + worker.overtime_hours * worker.actual_overtime_rate
        + total_hours * worker.cash_in_lieu_fringe_hourly
    ).quantize(Decimal("0.01"))
    if abs(worker.reported_gross_pay - expected_gross) > PAY_TOLERANCE:
        findings.append(
            ValidationFinding(
                rule_id="RULE-06-GROSS-NET-RECONCILIATION",
                severity="ERROR",
                field="reported_gross_pay",
                message=(
                    f"Gross pay mismatch: expected {expected_gross:.2f}, "
                    f"reported {worker.reported_gross_pay:.2f}."
                ),
                worker_index=idx,
            )
        )

    deductions = (
        worker.fica_tax
        + worker.federal_withholding
        + worker.state_withholding
        + worker.authorized_other_deductions
    )
    if (
        worker.fica_tax < Decimal("0")
        or worker.federal_withholding < Decimal("0")
        or worker.state_withholding < Decimal("0")
        or worker.authorized_other_deductions < Decimal("0")
    ):
        findings.append(
            ValidationFinding(
                rule_id="RULE-04-FRINGE-BENEFIT-CREDIT",
                severity="ERROR",
                field="authorized_other_deductions",
                message="Payroll tax and deduction fields cannot be negative.",
                worker_index=idx,
            )
        )

    expected_net = (worker.reported_gross_pay - deductions).quantize(Decimal("0.01"))
    if abs(worker.reported_net_pay - expected_net) > PAY_TOLERANCE:
        findings.append(
            ValidationFinding(
                rule_id="RULE-06-GROSS-NET-RECONCILIATION",
                severity="ERROR",
                field="reported_net_pay",
                message=(
                    f"Net pay mismatch: expected {expected_net:.2f}, "
                    f"reported {worker.reported_net_pay:.2f}."
                ),
                worker_index=idx,
            )
        )
    if worker.reported_net_pay < Decimal("0"):
        findings.append(
            ValidationFinding(
                rule_id="RULE-06-GROSS-NET-RECONCILIATION",
                severity="ERROR",
                field="reported_net_pay",
                message="Net pay cannot be negative.",
                worker_index=idx,
            )
        )

    return findings


def compute_canonical_receipt(
    submission: CertifiedPayrollSubmission,
    findings: tuple[ValidationFinding, ...],
    valid: bool,
) -> str:
    """Compute deterministic canonical SHA-256 receipt over WH-347 submission and findings."""
    canonical_obj = {
        "engine_version": ENGINE_VERSION,
        "payroll_number": submission.payroll_number,
        "week_ending": submission.week_ending.isoformat(),
        "contract_number": submission.contract_number.strip(),
        "wage_determination_id": submission.wage_determination_id.strip().upper(),
        "contractor_ein": re.sub(r"[\s-]", "", submission.contractor_ein.strip()),
        "valid": valid,
        "workers": [
            {
                "worker_id": w.worker_id,
                "classification": w.classification,
                "role": w.role,
                "regular_hours": f"{w.regular_hours:.2f}",
                "overtime_hours": f"{w.overtime_hours:.2f}",
                "reported_gross_pay": f"{w.reported_gross_pay:.2f}",
                "reported_net_pay": f"{w.reported_net_pay:.2f}",
            }
            for w in submission.workers
        ],
        "findings": [f.to_dict() for f in findings],
    }
    encoded = json.dumps(canonical_obj, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def verify_receipt(submission: CertifiedPayrollSubmission, expected_sha256: str) -> bool:
    """Re-run deterministic validation and compare canonical SHA-256 receipt."""
    report = validate_payroll(submission)
    return hmac.compare_digest(report.receipt_sha256, expected_sha256.strip().lower())


def validate_payroll(submission: CertifiedPayrollSubmission) -> GuardReport:
    """Execute all 7 deterministic DOL Form WH-347 / Davis-Bacon rules."""
    findings: list[ValidationFinding] = []

    # RULE-01-WAGE-DETERMINATION
    wd_ok, wd_msg = validate_wage_determination_id(submission.wage_determination_id)
    if not wd_ok:
        findings.append(
            ValidationFinding(
                rule_id="RULE-01-WAGE-DETERMINATION",
                severity="ERROR",
                field="wage_determination_id",
                message=wd_msg,
            )
        )

    ein_ok, ein_msg = validate_ein(submission.contractor_ein)
    if not ein_ok:
        findings.append(
            ValidationFinding(
                rule_id="RULE-01-WAGE-DETERMINATION",
                severity="ERROR",
                field="contractor_ein",
                message=ein_msg,
            )
        )

    if not submission.contract_number.strip():
        findings.append(
            ValidationFinding(
                rule_id="RULE-01-WAGE-DETERMINATION",
                severity="ERROR",
                field="contract_number",
                message="contract_number must not be empty.",
            )
        )

    if submission.payroll_number <= 0:
        findings.append(
            ValidationFinding(
                rule_id="RULE-01-WAGE-DETERMINATION",
                severity="ERROR",
                field="payroll_number",
                message="payroll_number must be a positive integer.",
            )
        )

    # RULE-07-CANONICAL-RECEIPT (Statement of Compliance check)
    if not submission.statement_of_compliance_signed or not submission.signatory_name.strip():
        findings.append(
            ValidationFinding(
                rule_id="RULE-07-CANONICAL-RECEIPT",
                severity="ERROR",
                field="statement_of_compliance_signed",
                message="WH-347 Statement of Compliance must be signed with signatory_name.",
            )
        )

    cls_map: dict[str, WageClassification] = {
        c.classification.strip().upper(): c for c in submission.classifications
    }

    role_counts: dict[str, list[int]] = {}
    total_gross = Decimal("0")
    total_net = Decimal("0")

    for idx, worker in enumerate(submission.workers):
        cls_key = worker.classification.strip().upper()
        cls_spec = cls_map.get(cls_key)
        findings.extend(_check_worker_row(worker, idx, cls_spec))

        counts = role_counts.setdefault(cls_key, [0, 0])
        if worker.role == "APPRENTICE":
            counts[0] += 1
        else:
            counts[1] += 1

        total_gross += worker.reported_gross_pay
        total_net += worker.reported_net_pay

    # RULE-05-APPRENTICE-RATIO (classification-level ratio check)
    for cls_key, (app_cnt, jw_cnt) in role_counts.items():
        if app_cnt == 0:
            continue
        spec = cls_map.get(cls_key)
        max_ratio = spec.max_apprentice_per_journeyworker if spec else (1, 3)
        ok, ratio_msg = check_apprentice_ratio(app_cnt, jw_cnt, max_ratio)
        if not ok:
            findings.append(
                ValidationFinding(
                    rule_id="RULE-05-APPRENTICE-RATIO",
                    severity="ERROR",
                    field="workers",
                    message=f"Classification {cls_key}: {ratio_msg}",
                )
            )

    findings_tuple = tuple(findings)
    error_count = sum(1 for f in findings_tuple if f.severity == "ERROR")
    warning_count = sum(1 for f in findings_tuple if f.severity == "WARNING")
    valid = error_count == 0
    receipt = compute_canonical_receipt(submission, findings_tuple, valid)

    return GuardReport(
        valid=valid,
        payroll_number=submission.payroll_number,
        week_ending=submission.week_ending.isoformat(),
        wage_determination_id=submission.wage_determination_id.strip().upper(),
        worker_count=len(submission.workers),
        error_count=error_count,
        warning_count=warning_count,
        total_gross_pay=f"{total_gross:.2f}",
        total_net_pay=f"{total_net:.2f}",
        findings=findings_tuple,
        receipt_sha256=receipt,
        engine_version=ENGINE_VERSION,
    )


def _dec(raw: Any, field: str) -> Decimal:
    try:
        return Decimal(str(raw))
    except (InvalidOperation, ValueError) as exc:
        raise ValueError(f"Invalid decimal for {field}: {raw!r}") from exc


def _role(raw: Any) -> WorkerRole:
    val = str(raw).strip().upper()
    if val == "APPRENTICE":
        return "APPRENTICE"
    return "JOURNEYWORKER"


def parse_payroll_json(data: dict[str, Any]) -> CertifiedPayrollSubmission:
    """Parse a JSON dictionary into a CertifiedPayrollSubmission."""
    classifications: list[WageClassification] = []
    for item in data.get("classifications", []):
        ratio_raw = item.get("max_apprentice_per_journeyworker", [1, 3])
        if not isinstance(ratio_raw, list) or len(ratio_raw) != 2:
            raise ValueError("max_apprentice_per_journeyworker must be a 2-element list.")
        classifications.append(
            WageClassification(
                classification=str(item["classification"]),
                prevailing_base_rate=_dec(item["prevailing_base_rate"], "prevailing_base_rate"),
                prevailing_fringe_rate=_dec(
                    item.get("prevailing_fringe_rate", "0"), "prevailing_fringe_rate"
                ),
                max_apprentice_per_journeyworker=(int(ratio_raw[0]), int(ratio_raw[1])),
            )
        )

    workers: list[WorkerPayrollRow] = []
    for w in data.get("workers", []):
        daily_raw = w.get("daily_hours")
        daily = tuple(_dec(d, "daily_hours") for d in daily_raw) if daily_raw is not None else None
        pct_raw = w.get("apprentice_step_pct")
        workers.append(
            WorkerPayrollRow(
                worker_id=str(w["worker_id"]),
                worker_name=str(w.get("worker_name", "")),
                classification=str(w["classification"]),
                role=_role(w.get("role", "JOURNEYWORKER")),
                regular_hours=_dec(w["regular_hours"], "regular_hours"),
                overtime_hours=_dec(w.get("overtime_hours", "0"), "overtime_hours"),
                actual_base_rate=_dec(w["actual_base_rate"], "actual_base_rate"),
                actual_overtime_rate=_dec(
                    w.get("actual_overtime_rate", "0"), "actual_overtime_rate"
                ),
                bona_fide_fringe_hourly=_dec(
                    w.get("bona_fide_fringe_hourly", "0"), "bona_fide_fringe_hourly"
                ),
                cash_in_lieu_fringe_hourly=_dec(
                    w.get("cash_in_lieu_fringe_hourly", "0"), "cash_in_lieu_fringe_hourly"
                ),
                reported_gross_pay=_dec(w["reported_gross_pay"], "reported_gross_pay"),
                fica_tax=_dec(w.get("fica_tax", "0"), "fica_tax"),
                federal_withholding=_dec(w.get("federal_withholding", "0"), "federal_withholding"),
                state_withholding=_dec(w.get("state_withholding", "0"), "state_withholding"),
                authorized_other_deductions=_dec(
                    w.get("authorized_other_deductions", "0"), "authorized_other_deductions"
                ),
                reported_net_pay=_dec(w["reported_net_pay"], "reported_net_pay"),
                daily_hours=daily,
                apprentice_program_id=w.get("apprentice_program_id"),
                apprentice_step_pct=(
                    _dec(pct_raw, "apprentice_step_pct") if pct_raw is not None else None
                ),
            )
        )

    return CertifiedPayrollSubmission(
        payroll_number=int(data["payroll_number"]),
        week_ending=date.fromisoformat(str(data["week_ending"])),
        project_name=str(data.get("project_name", "")),
        contract_number=str(data.get("contract_number", "")),
        wage_determination_id=str(data["wage_determination_id"]),
        contractor_name=str(data.get("contractor_name", "")),
        contractor_ein=str(data.get("contractor_ein", "")),
        classifications=tuple(classifications),
        workers=tuple(workers),
        statement_of_compliance_signed=bool(data.get("statement_of_compliance_signed", True)),
        signatory_name=str(data.get("signatory_name", "")),
        signatory_title=str(data.get("signatory_title", "")),
    )
