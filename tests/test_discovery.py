"""Tests for Northwind workflow shadowing and pilot scoping gates."""

from __future__ import annotations

import pytest
from pydantic import ValidationError
from fde_05_1.discovery import classify_bottlenecks, evaluate_pilot_scope
from fde_05_1.schemas import (
    DiscoveryReadinessReport,
    PilotScopeSpec,
    WorkflowStepObservation,
)


def _northwind_observations() -> list[WorkflowStepObservation]:
    """Illustrative fixtures; replace daily_volume with measured step-level counts.

    The scenario's 450 exceptions/day is an overall workflow figure, not a
    claim that every individual step processes 450 cases per day.
    """
    workflow = "dispatch-exception-management"
    return [
        WorkflowStepObservation(
            workflow_id=workflow,
            step_id="step-intake",
            step_name="Container ID intake validation",
            daily_volume=450,
            median_minutes_per_case=3.0,
            error_rate=0.18,
            root_cause="upstream_data_defect",
        ),
        WorkflowStepObservation(
            workflow_id=workflow,
            step_id="step-triage",
            step_name="Customs hold and carrier note synthesis",
            daily_volume=450,
            median_minutes_per_case=14.0,
            error_rate=0.12,
            root_cause="unstructured_synthesis",
        ),
        WorkflowStepObservation(
            workflow_id=workflow,
            step_id="step-payout",
            step_name="Customer credit memo issuance",
            daily_volume=90,
            median_minutes_per_case=8.0,
            error_rate=0.05,
            root_cause="unstructured_synthesis",
            involves_external_write=True,
        ),
    ]


def _scope(**overrides) -> PilotScopeSpec:
    data = dict(
        pilot_name="Northwind Exception Triage Copilot (Phase 1)",
        primary_workflow_id="dispatch-exception-management",
        target_step_ids=["step-triage"],
        out_of_scope_step_ids=["step-intake", "step-payout"],
        out_of_scope_items=[
            "Automated credit memo payouts",
            "Booking intake form schema enforcement",
        ],
        baseline_weighted_step_minutes=14.0,
        target_weighted_step_minutes=5.0,
        baseline_error_rate=0.12,
        target_error_rate=0.04,
        human_approval_required_for_writes=True,
        pilot_duration_weeks=4,
    )
    data.update(overrides)
    return PilotScopeSpec(**data)


def test_approves_bounded_northwind_triage_pilot():
    report = evaluate_pilot_scope(_northwind_observations(), _scope())
    assert report.approved is True
    assert report.blocking_reasons == []


def test_blocks_pilot_trying_to_mask_upstream_data_defect():
    report = evaluate_pilot_scope(
        _northwind_observations(),
        _scope(
            target_step_ids=["step-intake"],
            out_of_scope_step_ids=["step-payout"],
            baseline_weighted_step_minutes=3.0,
            target_weighted_step_minutes=1.0,
            baseline_error_rate=0.18,
            target_error_rate=0.05,
        ),
    )
    assert not report.approved
    assert any("upstream_data_defect" in reason for reason in report.blocking_reasons)


def test_blocks_unapproved_external_write_automation():
    report = evaluate_pilot_scope(
        _northwind_observations(),
        _scope(
            target_step_ids=["step-payout"],
            out_of_scope_step_ids=["step-intake"],
            baseline_weighted_step_minutes=8.0,
            target_weighted_step_minutes=2.0,
            baseline_error_rate=0.05,
            target_error_rate=0.01,
            human_approval_required_for_writes=False,
        ),
    )
    assert not report.approved
    assert any(
        "external writes without human approval" in reason
        for reason in report.blocking_reasons
    )


def test_classify_bottlenecks_separates_ai_and_non_ai_steps():
    findings = classify_bottlenecks(_northwind_observations())
    by_id = {item.step_id: item for item in findings}
    assert not by_id["step-intake"].ai_pilot_candidate
    assert by_id["step-triage"].ai_pilot_candidate


def test_rejects_boolean_daily_volume():
    with pytest.raises(ValidationError):
        WorkflowStepObservation(
            workflow_id="wf",
            step_id="bad",
            step_name="Bad step",
            daily_volume=True,
            median_minutes_per_case=1.0,
            error_rate=0.01,
            root_cause="unstructured_synthesis",
        )


def test_rejects_duplicate_observation_ids():
    observations = _northwind_observations()
    with pytest.raises(ValueError, match="unique"):
        classify_bottlenecks([observations[0], observations[0]])


def test_rejects_baseline_that_does_not_match_observations():
    report = evaluate_pilot_scope(
        _northwind_observations(),
        _scope(baseline_weighted_step_minutes=999.0, baseline_error_rate=0.90),
    )
    assert not report.approved
    assert any("observed baseline" in reason for reason in report.blocking_reasons)


def test_rejects_target_step_also_marked_out_of_scope():
    report = evaluate_pilot_scope(
        _northwind_observations(),
        _scope(out_of_scope_step_ids=["step-triage"]),
    )
    assert not report.approved
    assert any("also be out of scope" in reason for reason in report.blocking_reasons)


def test_rejects_observed_step_missing_from_target_and_non_goals():
    report = evaluate_pilot_scope(
        _northwind_observations(),
        _scope(out_of_scope_step_ids=["step-intake"]),
    )
    assert not report.approved
    assert any(
        "must be explicitly classified as target or out of scope" in reason
        and "step-payout" in reason
        for reason in report.blocking_reasons
    )


def test_rejects_unknown_target_step():
    report = evaluate_pilot_scope(
        _northwind_observations(),
        _scope(target_step_ids=["missing-step"]),
    )
    assert not report.approved
    assert any("was not observed" in reason for reason in report.blocking_reasons)


def test_missing_target_does_not_calculate_baseline_from_partial_selection():
    report = evaluate_pilot_scope(
        _northwind_observations(),
        _scope(
            target_step_ids=["step-triage", "missing-step"],
            baseline_weighted_step_minutes=14.0,
            baseline_error_rate=0.12,
        ),
    )
    assert not report.approved
    assert any("was not observed" in reason for reason in report.blocking_reasons)
    assert not any(
        "must match the observed baseline" in reason for reason in report.blocking_reasons
    )


def test_non_ai_target_does_not_trigger_baseline_comparison():
    report = evaluate_pilot_scope(
        _northwind_observations(),
        _scope(
            target_step_ids=["step-intake"],
            out_of_scope_step_ids=["step-payout"],
            baseline_weighted_step_minutes=999.0,
            target_weighted_step_minutes=1.0,
            baseline_error_rate=0.90,
            target_error_rate=0.05,
        ),
    )
    assert not report.approved
    assert any("not an AI pilot candidate" in reason for reason in report.blocking_reasons)
    assert not any(
        "must match the observed baseline" in reason for reason in report.blocking_reasons
    )


def test_rejects_target_from_different_workflow():
    observations = _northwind_observations()
    other = observations[1].model_copy(update={"workflow_id": "another-workflow"})
    observations[1] = other
    report = evaluate_pilot_scope(observations, _scope())
    assert not report.approved
    assert any(
        "does not belong to primary workflow" in reason
        for reason in report.blocking_reasons
    )


def test_report_rejects_approval_with_blocking_reasons():
    finding = classify_bottlenecks(_northwind_observations())[0]
    with pytest.raises(ValidationError):
        DiscoveryReadinessReport(
            approved=True,
            findings=[finding],
            blocking_reasons=["A blocker exists"],
        )


def test_report_rejects_unapproved_without_blocking_reasons():
    finding = classify_bottlenecks(_northwind_observations())[0]
    with pytest.raises(ValidationError):
        DiscoveryReadinessReport(approved=False, findings=[finding], blocking_reasons=[])


def test_two_step_baseline_uses_daily_volume_weighted_metrics():
    observations = _northwind_observations()
    second_step = observations[1].model_copy(
        update={
            "step_id": "step-secondary-triage",
            "step_name": "Secondary carrier note synthesis",
            "daily_volume": 150,
            "median_minutes_per_case": 6.0,
            "error_rate": 0.06,
        }
    )
    observations.append(second_step)
    report = evaluate_pilot_scope(
        observations,
        _scope(
            target_step_ids=["step-triage", "step-secondary-triage"],
            baseline_weighted_step_minutes=12.0,
            target_weighted_step_minutes=4.0,
            baseline_error_rate=0.105,
            target_error_rate=0.03,
        ),
    )
    assert report.approved is True
    assert report.blocking_reasons == []


def test_rejects_two_step_pilot_spanning_different_workflows():
    observations = _northwind_observations()
    second_step = observations[1].model_copy(
        update={
            "step_id": "step-secondary-triage",
            "step_name": "Secondary carrier note synthesis",
            "daily_volume": 150,
            "median_minutes_per_case": 6.0,
            "error_rate": 0.06,
            "workflow_id": "another-workflow",
        }
    )
    observations.append(second_step)
    report = evaluate_pilot_scope(
        observations,
        _scope(
            target_step_ids=["step-triage", "step-secondary-triage"],
            baseline_weighted_step_minutes=12.0,
            target_weighted_step_minutes=4.0,
            baseline_error_rate=0.105,
            target_error_rate=0.03,
        ),
    )
    assert not report.approved
    assert any(
        "does not belong to primary workflow" in reason
        for reason in report.blocking_reasons
    )
    assert not any(
        "must match the observed baseline" in reason
        for reason in report.blocking_reasons
    )


def test_error_rate_mismatch_message_names_error_rates():
    report = evaluate_pilot_scope(
        _northwind_observations(),
        _scope(baseline_error_rate=0.10),
    )
    message = " ".join(report.blocking_reasons)
    assert "observed step error rates" in message


def test_rejects_empty_observation_list():
    with pytest.raises(ValueError, match="At least one"):
        classify_bottlenecks([])


def test_report_rejects_duplicate_finding_step_ids():
    finding = classify_bottlenecks(_northwind_observations())[1]
    with pytest.raises(ValidationError, match="duplicate step_id"):
        DiscoveryReadinessReport(
            approved=True,
            findings=[finding, finding],
            blocking_reasons=[],
        )


def test_report_rejects_approval_without_ai_candidate():
    finding = classify_bottlenecks(_northwind_observations())[0]
    assert finding.ai_pilot_candidate is False
    with pytest.raises(ValidationError, match="at least one AI pilot candidate"):
        DiscoveryReadinessReport(
            approved=True,
            findings=[finding],
            blocking_reasons=[],
        )


def test_rejects_non_finite_step_metrics():
    with pytest.raises(ValidationError):
        WorkflowStepObservation(
            workflow_id="wf",
            step_id="nan",
            step_name="Bad metric",
            daily_volume=1,
            median_minutes_per_case=float("nan"),
            error_rate=0.01,
            root_cause="unstructured_synthesis",
        )


def test_rejects_error_rate_above_one():
    with pytest.raises(ValidationError, match="between 0.0 and 1.0"):
        WorkflowStepObservation(
            workflow_id="wf",
            step_id="bad-rate",
            step_name="Bad rate",
            daily_volume=1,
            median_minutes_per_case=1.0,
            error_rate=1.01,
            root_cause="unstructured_synthesis",
        )


def test_rejects_blank_step_identifiers():
    with pytest.raises(ValidationError, match="must not be blank"):
        WorkflowStepObservation(
            workflow_id="wf",
            step_id="  ",
            step_name="Bad step",
            daily_volume=1,
            median_minutes_per_case=1.0,
            error_rate=0.01,
            root_cause="unstructured_synthesis",
        )


def test_rejects_duplicate_scope_target_ids():
    with pytest.raises(ValidationError, match="must not contain duplicates"):
        _scope(target_step_ids=["step-triage", "step-triage"])


def test_rejects_phase_one_duration_over_twelve_weeks():
    with pytest.raises(ValidationError, match="must not exceed 12"):
        _scope(pilot_duration_weeks=13)


def test_rejects_unexpected_observation_fields():
    with pytest.raises(ValidationError, match="Extra inputs are not permitted"):
        WorkflowStepObservation(
            workflow_id="wf",
            step_id="extra",
            step_name="Unexpected field",
            daily_volume=1,
            median_minutes_per_case=1.0,
            error_rate=0.01,
            root_cause="unstructured_synthesis",
            unexpected="not allowed",
        )


def test_rejects_infinite_scope_metrics():
    with pytest.raises(ValidationError):
        _scope(baseline_weighted_step_minutes=float("inf"))


def test_rejects_target_error_rate_above_one():
    with pytest.raises(ValidationError, match="between 0.0 and 1.0"):
        _scope(target_error_rate=1.01)


def test_rejects_negative_observed_minutes():
    with pytest.raises(ValidationError, match="non-negative finite number"):
        WorkflowStepObservation(
            workflow_id="wf",
            step_id="negative-minutes",
            step_name="Negative duration",
            daily_volume=1,
            median_minutes_per_case=-0.1,
            error_rate=0.01,
            root_cause="unstructured_synthesis",
        )


def test_rejects_negative_target_error_rate():
    with pytest.raises(ValidationError, match="non-negative finite number"):
        _scope(target_error_rate=-0.01)
