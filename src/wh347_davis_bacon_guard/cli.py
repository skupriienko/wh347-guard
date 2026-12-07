"""Command-line interface for wh347-davis-bacon-guard."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from wh347_davis_bacon_guard.engine import (
    ENGINE_VERSION,
    check_apprentice_ratio,
    parse_payroll_json,
    validate_payroll,
    validate_wage_determination_id,
    verify_receipt,
)
from wh347_davis_bacon_guard.license_guard import LicenseError, require_license
from wh347_davis_bacon_guard.models import CertifiedPayrollSubmission


def _load_payroll(path: Path) -> CertifiedPayrollSubmission:
    raw = path.read_text(encoding="utf-8")
    data = json.loads(raw)
    if not isinstance(data, dict):
        raise ValueError("Payroll JSON root must be an object.")
    return parse_payroll_json(data)


def _parse_ratio(raw: str) -> tuple[int, int]:
    parts = raw.strip().split(":")
    if len(parts) != 2 or not parts[0].isdigit() or not parts[1].isdigit():
        raise ValueError("Ratio must be formatted as A:J (e.g. 1:3).")
    return (int(parts[0]), int(parts[1]))


def build_parser() -> argparse.ArgumentParser:
    """Build the CLI argument parser."""
    parser = argparse.ArgumentParser(
        prog="wh347-davis-bacon-guard",
        description="US DOL Form WH-347 Certified Payroll & Davis-Bacon Guard",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {ENGINE_VERSION}")

    sub = parser.add_subparsers(dest="command", required=True)

    p_val = sub.add_parser("validate", help="Validate a WH-347 certified payroll JSON file.")
    p_val.add_argument("file", type=Path, help="Path to payroll JSON file.")

    p_wd = sub.add_parser("check-wd", help="Validate a DOL Wage Determination ID.")
    p_wd.add_argument("wd_id", help="Wage Determination ID (e.g. CA20260001).")

    p_ratio = sub.add_parser("check-ratio", help="Check apprentice-to-journeyworker ratio.")
    p_ratio.add_argument("--apprentices", type=int, required=True)
    p_ratio.add_argument("--journeyworkers", type=int, required=True)
    p_ratio.add_argument("--max-ratio", default="1:3", help="Max ratio A:J (default: 1:3).")

    p_rcpt = sub.add_parser("verify-receipt", help="Verify canonical SHA-256 receipt.")
    p_rcpt.add_argument("file", type=Path, help="Path to payroll JSON file.")
    p_rcpt.add_argument("sha256", help="Expected 64-char hex SHA-256 receipt.")

    return parser


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint."""
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        require_license()
    except LicenseError as exc:
        print(json.dumps({"error": str(exc)}), file=sys.stderr)
        return 2

    if args.command == "validate":
        try:
            sub = _load_payroll(args.file)
            report = validate_payroll(sub)
        except (OSError, ValueError, KeyError, json.JSONDecodeError) as exc:
            print(json.dumps({"valid": False, "error": str(exc)}))
            return 1
        print(json.dumps(report.to_dict(), indent=2))
        return 0 if report.valid else 1

    if args.command == "check-wd":
        ok, reason = validate_wage_determination_id(args.wd_id)
        print(json.dumps({"valid": ok, "reason": reason}))
        return 0 if ok else 1

    if args.command == "check-ratio":
        try:
            ratio = _parse_ratio(args.max_ratio)
        except ValueError as exc:
            print(json.dumps({"valid": False, "error": str(exc)}))
            return 1
        ok, reason = check_apprentice_ratio(args.apprentices, args.journeyworkers, ratio)
        print(json.dumps({"valid": ok, "reason": reason}))
        return 0 if ok else 1

    if args.command == "verify-receipt":
        try:
            sub = _load_payroll(args.file)
            verified = verify_receipt(sub, args.sha256)
        except (OSError, ValueError, KeyError, json.JSONDecodeError) as exc:
            print(json.dumps({"verified": False, "error": str(exc)}))
            return 1
        print(json.dumps({"verified": verified}))
        return 0 if verified else 1

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
