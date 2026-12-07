---
name: wh347-davis-bacon-guard
description: Validate US DOL Form WH-347 certified payrolls, Davis-Bacon prevailing wage floors, CWHSSA overtime, fringe credits, and apprentice ratios.
---

# wh347-davis-bacon-guard Skill

Zero-dependency pre-flight compliance guard for US **DOL Form WH-347 Certified Payroll** and **Davis-Bacon / CWHSSA** wage determinations.

## Commands

- `wh347-davis-bacon-guard validate <file>` — Validate WH-347 JSON payroll and emit report with canonical SHA-256 receipt.
- `wh347-davis-bacon-guard check-wd <wd_id>` — Validate DOL Wage Determination ID (`SSYYYYNNNN`).
- `wh347-davis-bacon-guard check-ratio --apprentices N --journeyworkers M --max-ratio A:J` — Check 29 CFR 5.5(a)(4) apprentice ratio.
- `wh347-davis-bacon-guard verify-receipt <file> <sha256>` — Verify canonical SHA-256 audit receipt.
- `wh347-davis-bacon-guard-mcp` — Run MCP 2026-07-28 stdio JSON-RPC 2.0 server (4 MiB frame guard).

## Deterministic Rules

1. `RULE-01-WAGE-DETERMINATION`: Wage Determination ID, contractor EIN, and payroll week-ending checks.
2. `RULE-02-PREVAILING-WAGE-FLOOR`: Total hourly compensation >= prevailing base + fringe per classification.
3. `RULE-03-OVERTIME-CWHSSA`: Regular <= 40h, daily sum match, OT rate >= 1.5x prevailing base.
4. `RULE-04-FRINGE-BENEFIT-CREDIT`: Bona fide fringe + cash-in-lieu credit and deduction integrity.
5. `RULE-05-APPRENTICE-RATIO`: DOL/SAA program ID, apprentice % floor, and classification ratio cap.
6. `RULE-06-GROSS-NET-RECONCILIATION`: Gross and net pay arithmetic reconciliation (`+/-$0.02`).
7. `RULE-07-CANONICAL-RECEIPT`: Statement of Compliance attestation + canonical SHA-256 receipt.

## MCP Tools

- `validate_wh347_payroll`
- `validate_wage_determination`
- `check_apprentice_ratio`
- `reconcile_worker_pay`
- `verify_audit_receipt`
