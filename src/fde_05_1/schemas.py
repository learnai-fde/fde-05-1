"""Strict Pydantic v2 schemas for workflow shadowing and pilot scoping."""

from __future__ import annotations

import math
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, field_validator

RootCauseCategory = Literal[
    "unstructured_synthesis",
    "upstream_data_defect",
    "deterministic_rule_gap",
]


def _require_non_blank(value: str, field_name: str) -> str:
    cleaned = value.strip()
    if not cleaned:
        raise ValueError(f"{field_name} must not be blank")
    return cleaned


def _require_finite_non_negative(value: float, field_name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{field_name} must be a finite number, not bool")
    numeric = float(value)
    if not math.isfinite(numeric) or numeric < 0.0:
        raise ValueError(f"{field_name} must be a non-negative finite number")
    return numeric


def _require_positive_int(value: int, field_name: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise ValueError(f"{field_name} must be a positive integer")
    return value


class WorkflowStepObservation(BaseModel):
    """Measured step from shadowing customer operations."""

    model_config = ConfigDict(extra="forbid", strict=True)

    step_id: str = Field(min_length=1)
    step_name: str = Field(min_length=1)
    daily_volume: int
    median_minutes_per_case: float
    error_rate: float
    root_cause: RootCauseCategory
    involves_external_write: bool = False

    @field_validator("step_id", "step_name")
    @classmethod
    def _validate_strings(cls, value: str, info) -> str:
        return _require_non_blank(value, info.field_name)

    @field_validator("daily_volume")
    @classmethod
    def _validate_volume(cls, value: int) -> int:
        return _require_positive_int(value, "daily_volume")

    @field_validator("median_minutes_per_case", "error_rate")
    @classmethod
    def _validate_metrics(cls, value: float, info) -> float:
        numeric = _require_finite_non_negative(value, info.field_name)
        if info.field_name == "error_rate" and numeric > 1.0:
            raise ValueError("error_rate must be between 0.0 and 1.0")
        return numeric


class BottleneckFinding(BaseModel):
    """Classification of whether a shadowed step belongs in AI pilot scope."""

    model_config = ConfigDict(extra="forbid", strict=True)

    step_id: str = Field(min_length=1)
    step_name: str = Field(min_length=1)
    ai_pilot_candidate: bool
    recommended_action: str = Field(min_length=1)


class PilotScopeSpec(BaseModel):
    """Scoped phase-one pilot charter with baselines, targets, and non-goals."""

    model_config = ConfigDict(extra="forbid", strict=True)

    pilot_name: str = Field(min_length=1)
    target_step_ids: list[str] = Field(min_length=1)
    out_of_scope_items: list[str] = Field(min_length=1)
    baseline_median_minutes: float
    target_median_minutes: float
    baseline_error_rate: float
    target_error_rate: float
    human_approval_required_for_writes: bool = True
    pilot_duration_weeks: int = Field(default=4)

    @field_validator("pilot_name")
    @classmethod
    def _validate_pilot_name(cls, value: str) -> str:
        return _require_non_blank(value, "pilot_name")

    @field_validator("target_step_ids", "out_of_scope_items")
    @classmethod
    def _validate_lists(cls, values: list[str], info) -> list[str]:
        cleaned = [_require_non_blank(item, info.field_name) for item in values]
        if len(cleaned) != len(set(cleaned)):
            raise ValueError(f"{info.field_name} must not contain duplicates")
        return cleaned

    @field_validator(
        "baseline_median_minutes",
        "target_median_minutes",
        "baseline_error_rate",
        "target_error_rate",
    )
    @classmethod
    def _validate_scope_metrics(cls, value: float, info) -> float:
        numeric = _require_finite_non_negative(value, info.field_name)
        if info.field_name in {"baseline_error_rate", "target_error_rate"} and numeric > 1.0:
            raise ValueError(f"{info.field_name} must be between 0.0 and 1.0")
        return numeric

    @field_validator("pilot_duration_weeks")
    @classmethod
    def _validate_duration(cls, value: int) -> int:
        weeks = _require_positive_int(value, "pilot_duration_weeks")
        if weeks > 12:
            raise ValueError("pilot_duration_weeks must not exceed 12 for phase one")
        return weeks


class DiscoveryReadinessReport(BaseModel):
    """Validation outcome for a proposed Northwind pilot charter."""

    model_config = ConfigDict(extra="forbid", strict=True)

    approved: bool
    findings: list[BottleneckFinding] = Field(min_length=1)
    blocking_reasons: list[str] = Field(default_factory=list)
