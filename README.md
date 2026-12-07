# wh347-davis-bacon-guard

Zero-dependency US **DOL Form WH-347 Certified Payroll**, **Davis-Bacon Prevailing Wage**, **Fringe Benefit Credit**, and **Apprentice-to-Journeyworker Ratio** Guard.

## Features

- **Zero Runtime Dependencies**: Pure Python `>=3.11` standard library (`decimal`, `hashlib`, `json`, `hmac`, `re`).
- **7 Deterministic Compliance Rules**:
  1. `RULE-01-WAGE-DETERMINATION`: SAM.gov / DOL Wage Determination ID (`SSYYYYNNNN`), contractor EIN, and payroll week-ending validation.
  2. `RULE-02-PREVAILING-WAGE-FLOOR`: 29 CFR § 5.5 total compensation (`base + creditable_fringe >= prevailing_base + prevailing_fringe`) per classification.
  3. `RULE-03-OVERTIME-CWHSSA`: CWHSSA 40-hour threshold, `>= 1.5x` prevailing base overtime rate, and daily-to-weekly hour reconciliation.
  4. `RULE-04-FRINGE-BENEFIT-CREDIT`: 29 CFR § 5.20–5.32 bona fide fringe + cash-in-lieu credit reconciliation and non-negative deduction checks.
  5. `RULE-05-APPRENTICE-RATIO`: 29 CFR § 5.5(a)(4) DOL/SAA registration, percentage floor, and apprentice-to-journeyworker ratio enforcement per classification.
  6. `RULE-06-GROSS-NET-RECONCILIATION`: Worker gross pay (`±$0.02`) and net pay (`gross - deductions`, `±$0.02`) arithmetic reconciliation.
  7. `RULE-07-CANONICAL-RECEIPT`: WH-347 Statement of Compliance attestation check and deterministic canonical SHA-256 audit receipt.
- **MCP 2026-07-28 Stdio Server**: JSON-RPC 2.0 server (`wh347-davis-bacon-guard-mcp`) with 4 MiB payload guard and 5 domain tools.

## CLI Usage

```bash
# Validate a WH-347 certified payroll JSON file
wh347-davis-bacon-guard validate path/to/payroll.json

# Validate a Wage Determination ID
wh347-davis-bacon-guard check-wd CA20260001

# Check apprentice-to-journeyworker ratio
wh347-davis-bacon-guard check-ratio --apprentices 2 --journeyworkers 6 --max-ratio 1:3

# Start MCP stdio server
wh347-davis-bacon-guard-mcp
```

## Verification

```bash
PYTHONPATH=src pytest -W error
ruff check .
mypy --strict src
```
