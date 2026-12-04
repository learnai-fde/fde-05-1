"""Discovery bottleneck classification and pilot scoping gate logic."""

from __future__ import annotations

import math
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
    step_ids = [obs.step_id for obs in observations]
    if len(step_ids) != len(set(step_ids)):
        raise ValueError("observation step_id values must be unique")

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
    """Validate one bounded workflow and weighted step metrics.

    For multiple steps, minutes are a daily-volume-weighted average of step medians,
    not a pooled median across individual cases.
    """
    findings = classify_bottlenecks(observations)
    obs_by_id = {obs.step_id: obs for obs in observations}
    findings_by_id = {item.step_id: item for item in findings}
    blocking_reasons: list[str] = []

    selected = []
    for step_id in scope.target_step_ids:
        obs = obs_by_id.get(step_id)
        if obs is None:
            blocking_reasons.append(f"Target step '{step_id}' was not observed during discovery")
            continue
        selected.append(obs)
        if obs.workflow_id != scope.primary_workflow_id:
            blocking_reasons.append(
                f"Target step '{step_id}' does not belong to primary workflow '{scope.primary_workflow_id}'"
            )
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

    if len(scope.target_step_ids) > 2:
        blocking_reasons.append(
            "Phase-one pilot may target no more than two steps in one primary workflow"
        )

    overlap = set(scope.target_step_ids) & set(scope.out_of_scope_step_ids)
    if overlap:
        blocking_reasons.append(
            f"Target steps cannot also be out of scope: {', '.join(sorted(overlap))}"
        )

    unknown_out_of_scope = set(scope.out_of_scope_step_ids) - set(obs_by_id)
    if unknown_out_of_scope:
        blocking_reasons.append(
            f"Out-of-scope step IDs were not observed: {', '.join(sorted(unknown_out_of_scope))}"
        )

    # Every observed step must be explicitly classified as either a pilot target
    # or an out-of-scope step; otherwise the pilot boundary is incomplete.
    unclassified_observed_steps = (
        set(obs_by_id) - set(scope.target_step_ids) - set(scope.out_of_scope_step_ids)
    )
    if unclassified_observed_steps:
        blocking_reasons.append(
            "Observed steps must be explicitly classified as target or out of scope: "
            f"{', '.join(sorted(unclassified_observed_steps))}"
        )

    if (
        len(selected) == len(scope.target_step_ids)
        and all(obs.workflow_id == scope.primary_workflow_id for obs in selected)
        and all(findings_by_id[obs.step_id].ai_pilot_candidate for obs in selected)
    ):
        total_volume = sum(obs.daily_volume for obs in selected)
        observed_weighted_step_minutes = (
            sum(obs.median_minutes_per_case * obs.daily_volume for obs in selected)
            / total_volume
        )
        observed_error = (
            sum(obs.error_rate * obs.daily_volume for obs in selected) / total_volume
        )
        if not math.isclose(
            scope.baseline_weighted_step_minutes,
            observed_weighted_step_minutes,
            rel_tol=1e-9,
            abs_tol=1e-9,
        ):
            blocking_reasons.append(
                f"Baseline weighted step minutes ({scope.baseline_weighted_step_minutes}) must match the observed baseline: "
                f"the daily-volume-weighted average of observed step medians ({observed_weighted_step_minutes:.6g})"
            )
        if not math.isclose(
            scope.baseline_error_rate,
            observed_error,
            rel_tol=1e-9,
            abs_tol=1e-9,
        ):
            blocking_reasons.append(
                f"Baseline error rate ({scope.baseline_error_rate}) must match "
                f"the daily-volume-weighted average of observed step error rates ({observed_error:.6g})"
            )

    if scope.target_weighted_step_minutes >= scope.baseline_weighted_step_minutes:
        blocking_reasons.append(
            f"Target weighted step minutes ({scope.target_weighted_step_minutes}) must improve upon "
            f"baseline ({scope.baseline_weighted_step_minutes})"
        )
    if scope.target_error_rate >= scope.baseline_error_rate:
        blocking_reasons.append(
            f"Target error rate ({scope.target_error_rate}) must improve upon "
            f"baseline ({scope.baseline_error_rate})"
        )

    return DiscoveryReadinessReport(
        approved=not blocking_reasons,
        findings=findings,
        blocking_reasons=blocking_reasons,
    )
