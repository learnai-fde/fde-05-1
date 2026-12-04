# Northwind Freight & Logistics: Discovery Brief & Phase-1 Pilot Scope

## 1. Current-State Workflow & Shadowing Findings

Northwind dispatchers process ~450 daily shipment exceptions across carrier EDI feeds, scanned customs notices, and warehouse emails:

1. **Booking Intake Container ID Entry (`step-intake`):** 18% of incoming records arrive with blank container IDs because the booking UI does not require the field. **Decision:** Fix upstream booking UI validation (non-AI).
2. **Customs Hold & Carrier Note Triage (`step-triage`):** Dispatchers spend a median of 14 minutes per case reading carrier PDFs, hold codes, and email threads to draft an action summary (12% triage classification error rate). **Decision:** Primary Phase-1 AI copilot target with grounded citations.
3. **Customer Credit Memo Issuance (`step-payout`):** Issuing credits mutates ERP billing records and carries direct financial risk. **Decision:** Out of scope for autonomous execution; requires explicit human approval.

## 2. Phase-1 Pilot Scope & Success Criteria

- **Target Workflow:** Customs hold and carrier note triage (`step-triage`) for Northwind dispatchers.
- **Duration:** 4 weeks.
- **Baselines & Targets:**
  - Median handling time: `14.0 min` baseline -> `<= 5.0 min` target.
  - Triage error rate: `12%` baseline -> `<= 4%` target.
- **Explicit Non-Goals:**
  - No autonomous customer credit payouts or ERP ledger writes.
  - No LLM inference used to guess missing intake container IDs.
