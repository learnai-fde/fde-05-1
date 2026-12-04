# Northwind Freight — Exception Triage Pilot Discovery Brief

## Executive summary
Pilot a human-reviewed copilot for customs-hold and carrier-note synthesis. The copilot produces a grounded triage draft with source citations; dispatchers retain decision authority.

## Observed workflow
- Primary workflow: `dispatch-exception-management`
- Daily exception volume: 450 across the overall workflow; this is not a per-step volume.
- In-scope step: `step-triage` — customs hold and carrier note synthesis
- Measurement note: test-fixture `daily_volume` values are illustrative only. Replace them with independently measured step-level counts before a real pilot; 450 daily exceptions is the overall workflow volume, not a per-step measurement.
- Observed baseline: 14.0 minutes per case for the single selected triage step; 12% error rate (`0.12` in Python)
- Target: 5.0 weighted step minutes per case; 4% error rate (`0.04` in Python)
- Rate convention: `error_rate`, `baseline_error_rate`, and `target_error_rate` use decimal fractions from `0.0` to `1.0`, not whole-number percentages.
- Metric definition: for multi-step scopes, minutes are the daily-volume-weighted average of selected step medians, not a pooled case-level median. The single-step Northwind baseline is the observed triage-step value.

## Findings and decisions
| Step | Observation | Root cause | Decision |
|---|---|---|---|
| `step-intake` | 18% missing container IDs | Upstream data defect | Fix booking UI validation; not an AI pilot target |
| `step-triage` | 14 minutes of manual PDF/email synthesis | Unstructured synthesis | In scope for grounded draft and citations |
| `step-payout` | Customer credit memo issuance | External financial write | Out of scope for autonomous execution; human approval remains mandatory |

## Scope and non-goals
**In scope:** retrieve relevant carrier/customs evidence and draft a triage summary with citations for dispatcher review.

**Out of scope:** automated customer credit payouts; changing booking intake schemas; autonomous external ledger or ERP writes.

## Safety and operating constraints
- A dispatcher reviews and approves any consequential action.
- The copilot must cite the source material supporting each material claim.
- Missing or conflicting source data is surfaced for human resolution; the model must not invent container identifiers or policy facts.

## Pilot duration and success measures
- Initial duration: 4 weeks.
- Compare the selected step's measured median handling time and error rate against the observed baseline.
- Track citation correctness, dispatcher acceptance, escalation/rework, and safety incidents during the pilot.
- Expand only after stakeholder review of results and risks.

## Open questions before kickoff
- Confirm baseline sample size and measurement window with dispatch operations.
- Confirm source-system access, document retention, and data classification.
- Agree on error taxonomy and who signs off on the final pilot scorecard.
