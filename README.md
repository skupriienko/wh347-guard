# `wh347-guard`

![Version](https://img.shields.io/badge/version-0.1.1-blue)
![License](https://img.shields.io/badge/license-Apache--2.0-green)
![Python](https://img.shields.io/badge/python-3.11%2B-blue)

**Stop US DOL WH-347 certified payroll rejections and Davis-Bacon back-wage penalties before submission.**

A single miscalculated fringe benefit credit, an unapproved apprentice-to-journeyworker ratio, or a CWHSSA `1.5x` overtime shortfall can freeze federal progress payments and trigger Department of Labor back-wage assessments. `wh347-guard` validates Form WH-347 certified payrolls locally using exact `Decimal` arithmetic—checking Wage Determination IDs, prevailing base and fringe rates, overtime, apprentice ratios, gross-to-net math, and Statement of Compliance signatures, with a canonical SHA-256 receipt.

## Verified Quickstart

```bash
pip install -e .
wh347-guard check-wd CA20260001
wh347-guard check-ratio --apprentices 1 --journeyworkers 3 --max-ratio 1:3
python examples/01_quickstart.py
```

```python
from datetime import date
from decimal import Decimal
from wh347_guard import (
    CertifiedPayrollSubmission,
    WageClassification,
    WorkerPayrollRow,
    validate_payroll,
)

# See examples/01_quickstart.py for a complete runnable submission
```

## Technical Architecture & Specialist Reference

- **Decimal Compliance Engine (`src/wh347_guard/engine.py`)**: Exact `decimal.Decimal` arithmetic (`PAY_TOLERANCE = 0.02`), SAM.gov Wage Determination ID and EIN validation, CWHSSA `1.5x` overtime, apprentice ratio enforcement, and SHA-256 canonical receipts.
- **Data Models (`src/wh347_guard/models.py`)**: Typed structures for `CertifiedPayrollSubmission`, `WageClassification`, `WorkerPayrollRow`, `ValidationFinding`, and `GuardReport`.
- **CLI & MCP (`src/wh347_guard/cli.py`, `src/wh347_guard/mcp_server.py`)**: `wh347-guard` CLI (`validate`, `check-wd`, `check-ratio`, `verify-receipt`) and `wh347-guard-mcp`.
- **Specification**: See [docs/spec.md](docs/spec.md).

## When NOT to Use

- Do not use `wh347-guard` to fetch live Wage Determinations from SAM.gov; supply the prevailing base and fringe rates from your contract's applicable Wage Determination.
- Do not use it for non-US prevailing wage regimes or state-specific electronic XML portals (such as California DIR eCPR) without mapping to WH-347 JSON first.

## Maintainer

Serhii Kupriienko (@skupriienko) — https://github.com/skupriienko · https://skupriienko.github.io/
