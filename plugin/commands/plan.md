---
name: plan
description: "Create or review a CRISPI structured plan in an interactive marimo notebook. Use when asked to plan, design, or architect a feature. Accepts an optional plan-id: `/plan plan-9ae3f59b` reopens that plan, bare `/plan` opens the picker."
---

Launch the Planbook marimo notebook for interactive CRISPI plan creation and review.

Run this bash command exactly:

```bash
cd ${CLAUDE_PLUGIN_ROOT}/notebooks && uv run --script plan_notebook.py -- --plan "$ARGUMENTS"
```

Notes for the agent reading this command:

- `$ARGUMENTS` may be empty (bare `/plan`) — the notebook shows a plan picker and lets the user create a new plan from scratch.
- `$ARGUMENTS` may be a plan id like `plan-9ae3f59b` — the notebook resolves it to `.planbook/plans/plan-9ae3f59b.yaml`.
- `$ARGUMENTS` may be an absolute path to a YAML file — the notebook loads it directly.
- `uv run --script` reads the PEP 723 header inside `plan_notebook.py` and installs all dependencies (marimo, pyyaml, anywidget, traitlets, anthropic) into an isolated environment — no manual `pip install` needed.
- The notebook handles the entire review flow (design, slices, questions, critique, chat, amendments, finalize). The full workflow is documented in the plan skill at `plugin/skills/plan/SKILL.md`.
- After the notebook is running, follow the skill to drive critique, review, and finalization.
