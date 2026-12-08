# `wh347-guard` Technical Specification

## 1. Purpose
`wh347-guard` performs deterministic pre-flight compliance checks on US Department of Labor (DOL) Form WH-347 certified payroll submissions under the Davis-Bacon and Related Acts (DBRA) and Contract Work Hours and Safety Standards Act (CWHSSA).

## 2. Core Components
- **Payroll Engine (`src/wh347_guard/engine.py`)**:
  - Validates DOL SAM.gov Wage Determination IDs (`SSYYYYNNNN`) and IRS EIN format.
  - Enforces prevailing base + fringe benefit credit (bona fide vs. cash-in-lieu) and `1.5x` CWHSSA overtime over 40 hours/week.
  - Checks apprentice-to-journeyworker ratios per classification (`max_apprentice_per_journeyworker`).
  - Verifies gross-to-net arithmetic (`PAY_TOLERANCE = $0.02`) and Statement of Compliance signatory fields.
  - Computes canonical SHA-256 receipts (`compute_canonical_receipt`, `verify_receipt`).
- **Models (`src/wh347_guard/models.py`)**: `CertifiedPayrollSubmission`, `WageClassification`, `WorkerPayrollRow`, `ValidationFinding`, `GuardReport`.
- **CLI & MCP (`src/wh347_guard/cli.py`, `src/wh347_guard/mcp_server.py`)**: `wh347-guard` CLI (`validate`, `check-wd`, `check-ratio`, `verify-receipt`) and `wh347-guard-mcp`.

## 3. Verification Invariants
1. All monetary calculations use `decimal.Decimal` (never binary floats) with a `$0.02` rounding tolerance.
2. Zero external network calls; operates offline on structured payroll JSON.
