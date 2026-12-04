"""Tests for Northwind workflow shadowing and pilot scoping gates."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from fde_05_1.discovery import classify_bottlenecks, evaluate_pilot_scope
from fde_05_1.schemas import PilotScopeSpec, WorkflowStepObservation


def _northwind_observations() -> list[WorkflowStepObservation]:
    return [
        WorkflowStepObservation(
            step_id="step-intake",
            step_name="Container ID intake validation",
            daily_volume=450,
            median_minutes_per_case=3.0,
            error_rate=0.18,
            root_cause="upstream_data_defect",
            involves_external_write=False,
        ),
        WorkflowStepObservation(
            step_id="step-triage",
            step_name="Customs hold and carrier note synthesis",
            daily_volume=450,
            median_minutes_per_case=14.0,
            error_rate=0.12,
            root_cause="unstructured_synthesis",
            involves_external_write=False,
        ),
        WorkflowStepObservation(
            step_id="step-payout",
            step_name="Customer credit memo issuance",
            daily_volume=90,
            median_minutes_per_case=8.0,
            error_rate=0.05,
            root_cause="unstructured_synthesis",
            involves_external_write=True,
        ),
    ]


def test_approves_bounded_northwind_triage_pilot() -> None:
    scope = PilotScopeSpec(
        pilot_name="Northwind Exception Triage Copilot (Phase 1)",
        target_step_ids=["step-triage"],
        out_of_scope_items=[
            "Automated credit memo payouts",
            "Booking intake form schema enforcement",
        ],
        baseline_median_minutes=14.0,
        target_median_minutes=5.0,
        baseline_error_rate=0.12,
        target_error_rate=0.04,
        human_approval_required_for_writes=True,
        pilot_duration_weeks=4,
    )
    report = evaluate_pilot_scope(_northwind_observations(), scope)
    assert report.approved is True
    assert report.blocking_reasons == []


def test_blocks_pilot_trying_to_mask_upstream_data_defect() -> None:
    scope = PilotScopeSpec(
        pilot_name="Bad Intake Guessing Pilot",
        target_step_ids=["step-intake"],
        out_of_scope_items=["Credit payouts"],
        baseline_median_minutes=3.0,
        target_median_minutes=1.0,
        baseline_error_rate=0.18,
        target_error_rate=0.05,
    )
    report = evaluate_pilot_scope(_northwind_observations(), scope)
    assert report.approved is False
    assert any("upstream_data_defect" in reason for reason in report.blocking_reasons)


def test_blocks_unapproved_external_write_automation() -> None:
    scope = PilotScopeSpec(
        pilot_name="Auto Credit Payout Pilot",
        target_step_ids=["step-payout"],
        out_of_scope_items=["Booking UI"],
        baseline_median_minutes=8.0,
        target_median_minutes=2.0,
        baseline_error_rate=0.05,
        target_error_rate=0.01,
        human_approval_required_for_writes=False,
    )
    report = evaluate_pilot_scope(_northwind_observations(), scope)
    assert report.approved is False
    assert any("external writes without human approval" in reason for reason in report.blocking_reasons)


def test_classify_bottlenecks_separates_ai_and_non_ai_steps() -> None:
    findings = classify_bottlenecks(_northwind_observations())
    by_id = {item.step_id: item for item in findings}
    assert by_id["step-intake"].ai_pilot_candidate is False
    assert by_id["step-triage"].ai_pilot_candidate is True


def test_rejects_boolean_daily_volume() -> None:
    with pytest.raises(ValidationError):
        WorkflowStepObservation(
            step_id="bad",
            step_name="Bad step",
            daily_volume=True,  # type: ignore[arg-type]
            median_minutes_per_case=1.0,
            error_rate=0.01,
            root_cause="unstructured_synthesis",
        )
