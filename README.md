# fde-05-1: Customer Discovery & Pilot Scoping (Northwind)

Reference implementation for **FDE Module 05.1 (Customer Discovery & Pilot Scoping (Northwind))**.

## What This Covers

- **Northwind discovery brief (`docs/northwind_discovery_brief.md`):** Documents workflow shadowing findings, baseline and target metrics, explicit non-goals, and human-in-the-loop constraints.
- **Bottleneck classification (`classify_bottlenecks`):** Separates AI-addressable unstructured synthesis steps from upstream data defects and deterministic rule gaps.
- **Pilot scope gate (`evaluate_pilot_scope`):** Enforces a single primary workflow, bounded target and out-of-scope step classifications, daily-volume-weighted baseline checks, target improvements, and human approval on external writes.

## Setup & Running Tests

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
cp .env.example .env
python -m pytest -v
