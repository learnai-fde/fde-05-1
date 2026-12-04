# fde-05-1: Customer Discovery & Pilot Scoping (Northwind)

Reference implementation for **FDE Module 05.1 (Customer Discovery & Pilot Scoping (Northwind))**.

## What This Covers

- **Northwind discovery brief (`docs/northwind_discovery_brief.md`):** Documents shadowed workflow steps, baseline metrics, target thresholds, and explicit non-goals.
- **Bottleneck classification (`classify_bottlenecks`):** Separates AI-addressable unstructured synthesis steps from upstream intake defects and deterministic rule gaps.
- **Pilot scope gate (`evaluate_pilot_scope`):** Enforces narrow phase-one scope, measurable target improvements over baselines, and human sign-off on external writes.

## Setup & Running Tests

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
cp .env.example .env
python -m pytest -v
