# Commercial License & Community Grant (`LICENSE-COMMERCIAL.md`)

**Copyright (c) 2026 Serhii Kupriienko (`wh347-davis-bacon-guard`). All rights reserved.**

This repository operates under an **Open-Core Dual-Contour Model** combining an open-source core (**`Apache-2.0`**, [`LICENSE`](LICENSE)) with a commercial **Common Paper Software License Agreement (Version 1.0)** Cover Page and GovCon Additional Conditions (`$189/mo` Enterprise tier).

---

## 1. Permanently Open-Source Core (`Apache-2.0`)

The following core components remain permanently free and open-source under the **Apache License, Version 2.0** ([`LICENSE`](LICENSE)), including for distribution via **PyPI** and open-source CI pipelines:

- Local CLI commands (`wh347-davis-bacon-guard validate`, `check-wd`, `check-ratio`, `verify-receipt`)
- Stateless US DOL Form WH-347 / Davis-Bacon validation engine (`engine.py`)
- Prevailing wage floor, CWHSSA 1.5x overtime, fringe benefit credit, and apprentice ratio validators
- Canonical SHA-256 audit receipt generator and verifier

---

## 2. Common Paper Software License Agreement (v1.0) — Cover Page & Commercial Tiers

### 2.1 Community Seed Grant (`$0/mo`, `< 200` Employees — Free)
Licensor grants a **no-cost Community Seed License** for self-hosted internal use (`WH347_ENFORCE_LICENSE=0`) exclusively to:
1. Individual developers, open-source maintainers, and non-profit academic researchers; OR
2. Commercial organizations that, together with all corporate affiliates, employ **strictly fewer than 200 employees** AND generate **less than $10M USD** in annual gross revenue, for internal compliance/engineering use only.

### 2.2 Commercial Enterprise Subscription (`$189.00/mo` per Workspace / Gateway)
A paid commercial subscription (`wh347_live_...` token supplied via `WH347_LICENSE_KEY` when `WH347_ENFORCE_LICENSE=1`) is **mandatory** where ANY of the following applies:
1. **200+ Employee Threshold:** Customer (including affiliates) has **200 or more employees** or **`>= $10M USD`** annual gross revenue.
2. **Production GovCon Payroll Gate & Paid MCP Governance:** Production use of automated MCP server (`wh347-davis-bacon-guard-mcp`) or CI/CD pre-submission gating for federal/state certified payrolls.
3. **Commercial Multi-Tenant / Managed Hosting:** Offering `wh347-davis-bacon-guard` to third parties as a hosted SaaS or embedded payroll compliance service.

### 2.3 General Cap Amount
Licensor's total cumulative liability shall not exceed 100% of subscription fees paid in the preceding twelve (12) months (or **$100.00 USD** aggregate for `$0` Community Seed use).

---

## 3. Additional Conditions (Labor & Regulatory Non-Reliance, `"AS IS"` Disclaimer)

1. **Technical Pre-Flight Aid Only (No Legal or Labor Compliance Guarantee):** `wh347-davis-bacon-guard` is an automated technical linter and arithmetic reconciliation utility. A passing report does **not** constitute legal advice or guarantee acceptance by the US Department of Labor (DOL) or contracting agency.
2. **Contractor Responsibility:** The prime contractor and subcontractors remain solely responsible for compliance with the Davis-Bacon Act (40 U.S.C. 3141), CWHSSA (40 U.S.C. 3702), and 29 CFR Part 5.
3. **Warranty Disclaimer (`"AS IS"`):** PROVIDED `"AS IS"` WITHOUT WARRANTIES OF ANY KIND, EXPRESS OR IMPLIED.
4. **Exclusion of Penalties & Consequential Damages:** IN NO EVENT SHALL LICENSOR BE LIABLE FOR ANY BACK WAGES, LIQUIDATED DAMAGES, DEBARMENT, CONTRACT WITHHOLDING, OR CONSEQUENTIAL DAMAGES.
