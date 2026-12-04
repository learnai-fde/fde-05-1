"""FDE Module 05.1: Customer Discovery & Pilot Scoping (Northwind)."""

from fde_05_1.discovery import classify_bottlenecks, evaluate_pilot_scope
from fde_05_1.schemas import (
    BottleneckFinding,
    DiscoveryReadinessReport,
    PilotScopeSpec,
    RootCauseCategory,
    WorkflowStepObservation,
)

__all__ = [
    "BottleneckFinding",
    "DiscoveryReadinessReport",
    "PilotScopeSpec",
    "RootCauseCategory",
    "WorkflowStepObservation",
    "classify_bottlenecks",
    "evaluate_pilot_scope",
]
