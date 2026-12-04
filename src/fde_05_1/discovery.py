"""Discovery bottleneck classification and pilot scoping gate logic."""

from __future__ import annotations

from fde_05_1.schemas import (
    BottleneckFinding,
    DiscoveryReadinessReport,
    PilotScopeSpec,
    WorkflowStepObservation,
)


def classify_bottlenecks(
    observations: list[WorkflowStepObservation],
) -> list[BottleneckFinding]:
    """Classify shadowed steps into AI pilot candidates vs. upstream/rule fixes."""
    if not observations:
        raise ValueError("At least one WorkflowStepObservation is required")

    findings: list[BottleneckFinding] = []
    for obs in observations:
        if obs.root_cause == "unstructured_synthesis":
            findings.append(
                BottleneckFinding(
                    step_id=obs.step_id,
                    step_name=obs.step_name,
                    ai_pilot_candidate=True,
                    recommended_action="Include in AI pilot with grounded citations and human review",
                )
            )
        elif obs.root_cause == "upstream_data_defect":
            findings.append(
                BottleneckFinding(
                    step_id=obs.step_id,
                    step_name=obs.step_name,
                    ai_pilot_candidate=False,
                    recommended_action="Fix upstream intake validation or source sync before AI automation",
                )
            )
        else:
            findings.append(
                BottleneckFinding(
                    step_id=obs.step_id,
                    step_name=obs.step_name,
                    ai_pilot_candidate=False,
                    recommended_action="Implement deterministic rule or lookup table instead of an LLM",
                )
            )
    return findings


def evaluate_pilot_scope(
    observations: list[WorkflowStepObservation],
    scope: PilotScopeSpec,
) -> DiscoveryReadinessReport:
    """Validate that pilot scope is bounded, measurable, and targets true AI bottlenecks."""
    findings = classify_bottlenecks(observations)
    obs_by_id = {obs.step_id: obs for obs in observations}
    findings_by_id = {item.step_id: item for item in findings}

    blocking_reasons: list[str] = []

    if len(scope.target_step_ids) > 2:
        blocking_reasons.append(
            f"Phase-one pilot targets too many steps ({len(scope.target_step_ids)} > 2); narrow scope"
        )

    for step_id in scope.target_step_ids:
        if step_id not in obs_by_id:
            blocking_reasons.append(f"Target step '{step_id}' was not observed during discovery")
            continue
        obs = obs_by_id[step_id]
        finding = findings_by_id[step_id]
        if not finding.ai_pilot_candidate:
            blocking_reasons.append(
                f"Target step '{step_id}' ({obs.root_cause}) is not an AI pilot candidate: "
                f"{finding.recommended_action}"
            )
        if obs.involves_external_write and not scope.human_approval_required_for_writes:
            blocking_reasons.append(
                f"Target step '{step_id}' performs external writes without human approval"
            )

    if scope.target_median_minutes >= scope.baseline_median_minutes:
        blocking_reasons.append(
            f"Target median minutes ({scope.target_median_minutes}) must improve upon "
            f"baseline ({scope.baseline_median_minutes})"
        )

    if scope.target_error_rate >= scope.baseline_error_rate:
        blocking_reasons.append(
            f"Target error rate ({scope.target_error_rate}) must improve upon "
            f"baseline ({scope.baseline_error_rate})"
        )

    return DiscoveryReadinessReport(
        approved=len(blocking_reasons) == 0,
        findings=findings,
        blocking_reasons=blocking_reasons,
    )
