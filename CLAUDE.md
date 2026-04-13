# moplan — Claude Code project context

> Previously known as planbook. Renamed to moplan in feat-5b425b35 (2026-04-13) as part of the v0.3 release. Code rename complete in this commit; GitHub repo rename and on-disk directory rename (`cd .. && mv planbook moplan && cd moplan`) are user-driven follow-ups that break the current Claude Code session.

## What this project is

Standalone Claude Code plugin for **CRISPI** (Critique, Refine, Specify, Prioritize, Implement) structured planning. A `/plan` slash command opens an interactive marimo notebook where Claude-powered agents help draft, critique, and finalize a project plan YAML. The plan is the deliverable; users integrate finalized plans with their own task trackers.

**Status:** v0.2.0 packaging complete, merged to master. v0.3.0 in progress.

**Rename completed:** planbook → moplan landed in feat-5b425b35 on 2026-04-13. Code, docs, storage paths, class names (`MoplanStore`), module (`moplan_store.py`), skill name (`moplan:plan`), plugin manifest, and smoke test are all updated and verified (zero `planbook` references remain in tracked code). The GitHub repo rename (`shakestzd/planbook` → `shakestzd/moplan`) and the on-disk directory rename (`cd .. && mv planbook moplan && cd moplan`) are user-driven follow-ups. The directory rename will break the current Claude Code session — a fresh session in the renamed directory picks up state from this file plus `htmlgraph status`.

---

## Current state (as of 2026-04-13)

### Verified via functional test

- Standalone plugin installable via `.claude-plugin/marketplace.json` at repo root
- `/plan [plan-id]` launches marimo notebook via bash injection + `uv run --script` with PEP 723 isolation (plugin/commands/plan.md)
- `MoplanStore` (plugin/notebooks/moplan_store.py, 408 lines) handles hybrid YAML+SQLite storage: plans as YAML at `.moplan/plans/plan-<id>.yaml`, approvals/answers/sessions/amendments in a single SQLite table `plan_feedback` at `.moplan/moplan.db`
- `plan_notebook.py` (458 lines) renders review UI with accordion sections A-G, Claude chat in `mo.sidebar`, `mo.ui.anywidget` dagre dependency graph, `mo.ui.checkbox`/`radio`/`dropdown`/`text_area` for approvals
- **Approval persistence IS already wired** via `plan_persistence.py` module-level functions (`persist_feedback`, `finalize_plan`, `persist_amendment`, `get_amendments`, `update_amendment_status`) called at plan_notebook.py lines 190-275
- Custom CRISPI planning agents exist at `plugin/agents/`: plan-researcher.md (31 lines), plan-enricher.md (48 lines), plan-critic.md, feasibility-reviewer.md
- Smoke test (scripts/install-smoke-test.sh) passes 4 automated subtests in ~7 seconds

### Known gaps (what the remaining features close)

- **6 MoplanStore methods missing**: `create_plan`, `validate_plan`, `finalize_plan`, `set_plan_status`, `get_approvals`, `get_answers`. All return `hasattr=False`. Any SKILL.md caller of these today hits `AttributeError`. Closed by **Feature A**.
- **6 htmlgraph refs in SKILL.md**: lines 47, 316, 351, 373, 374, 376 — all optional-integration framing. User wants zero. Closed by **Feature C** (feat-4e13274f).
- **No task board view**: zero `mo.query_params`, `mo.routes`, or task-status hints in plan_notebook.py. Closed by **Feature D+E**.
- **`MoplanStore.discover()` edge case**: non-git dirs bootstrap at CWD instead of walking up or erroring clearly. Included in Feature A's done_when.
- **Approval persistence uses legacy `plan_persistence` module, not `MoplanStore`.** The notebook imports from `plan_persistence` at line 39. Migration to `MoplanStore.persist_feedback` is optional scope for Feature A — the current wiring works, just doesn't use the newer store interface.

---

## Locked design decisions — do not re-litigate

### From plan-9ae3f59b (finalized 2026-04-10)

- **q-storage-format = C (hybrid)**: plan YAML at `.moplan/plans/plan-<id>.yaml`, ephemeral state in single SQLite table `plan_feedback` at `.moplan/moplan.db`
- **q-deps-install = A**: `uv run --script` + PEP 723 inline metadata in plan_notebook.py. No SessionStart hook, no manual pip install.
- **q-skill-name = A**: Skill frontmatter `name: moplan:plan` (renamed from `planbook:plan` in feat-5b425b35)
- **q-dispatch-scope = A**: Finalized plan YAML is the deliverable. No work-tracker CLI invoked from the skill.
- **q-plan-discovery = A**: `/plan [plan-id]` — optional arg. Bare `/plan` opens picker-and-create UI.

### From 2026-04-13 session

- **Custom agents**: one `plan-researcher.md` (Step 1 research) + one `plan-enricher.md` (Step 2 Path A enrichment, takes section parameter `design|slices|questions`). Both already exist and are done via feat-b4275a90.
- **Task board**: `mo.ui.table` with per-row `mo.ui.dropdown` status (`todo|in_progress|done`). No drag-and-drop. Seeded from approved slices at finalize time. Unapproved slices skipped entirely.
- **Routing**: `mo.query_params` for deep linking (`?plan=X&view=tasks`); `mo.routes` for view switching. No hash dynamic segments — marimo doesn't support them.
- **Reactivity**: `mo.state` setters in same cell as writes. `mo.watch.file()` only if needed for multi-process coordination.
- **marimo-pair**: deferred to v2. v1 builds on `mo.watch.file()` + MoplanStore as the state bus. Revisit marimo-pair once `_code_mode` is out of experimental status and moplan v1 is in real user hands. marimo-pair's poll-only model is a poor fit for moplan's event-driven "wait for human approval" loop.
- **Rename**: planbook → moplan completed via Option 2 (full rename) in feat-5b425b35. Touched plugin name, marketplace manifest, README, skill frontmatter, Python class `PlanbookStore` → `MoplanStore`, storage dir `.planbook/` → `.moplan/`, module `planbook_store.py` → `moplan_store.py`. GitHub repo rename and on-disk directory move are user-driven.

---

## Work tracking — HtmlGraph

All work lives in `.htmlgraph/`. Run `htmlgraph status` and `htmlgraph track show trk-84bcad47` for live state.

### Active v0.3 scope (4 features + the rename)

| ID | Title | Status | Depends on | Effort |
|---|---|---|---|---|
| feat-4272e5cc | **Feature A**: MoplanStore API completion (6 methods + discover fix) | todo | — | M |
| feat-b4275a90 | **Feature B**: Custom CRISPI planning agents | **done ✓** | — | S |
| feat-4e13274f | **Feature C**: SKILL.md identity cleanup (strip 6 htmlgraph refs) | **in progress** | feat-4272e5cc, feat-b4275a90 | S |
| feat-d3ed0492 | **Feature D+E**: Task board view via mo.query_params + mo.ui.table (persistence already wired) | todo | feat-4272e5cc | M |
| feat-5b425b35 | **Feature F**: Rename planbook → moplan | **done ✓** | feat-b4275a90 | S |

### Execution order

- Round 1: **feat-4272e5cc** (Feature A) — unblocked now
- Round 2 (after A): **feat-d3ed0492** (task board) unblocks + **feat-4e13274f** (Feature C) unblocks — run in parallel
- Round 3 (after all code features done): **user** runs `cd .. && mv planbook moplan && cd moplan` to finalize the directory rename. **feat-5b425b35 (Feature F, the code rename) landed 2026-04-13 — complete.** Only the on-disk directory move remains.

### Cleanup history for next session

During the 2026-04-13 session, we discovered 4 "phantom features" in HtmlGraph from a prior orphaned yolo run that had been marked done or in-progress but whose code changes either never landed or only partially landed:

- feat-b4275a90 (Custom agents) — **actually done** ✓ — kept
- feat-46acc9c4 (MoplanStore API) — **wrongly marked done**, deleted, replaced by feat-4272e5cc
- feat-0155bc65 (SKILL.md cleanup) — **wrongly marked done**, deleted, replaced by feat-4e13274f
- feat-69a00691 (persistence + task board) — **partially landed** (persistence via plan_persistence done, task board missing), deleted, replaced by feat-d3ed0492 with reshaped scope

---

## MoplanStore API — existing methods only

Located at `plugin/notebooks/moplan_store.py` (408 lines). Do not alter the schema.

```python
MoplanStore.discover(start=None) -> MoplanStore   # classmethod; walks up; Feature A adds MoplanNotFoundError
store.project_dir                                      # @property, parent of .moplan/
store.plan_path(plan_id) -> Path
store.list_plans() -> dict[label, abspath]
store.read_plan(plan_id) -> dict
store.write_plan(plan_id, data: dict) -> None         # atomic write-temp-then-rename
store.persist_feedback(plan_id, section, action, value, question_id="") -> None
store.load_feedback(plan_id) -> dict[str, str]        # keys like "section:action" or "section:action:qid"
store.persist_amendment(plan_id, amendment: dict, amendment_id: str) -> None
store.get_amendments(plan_id) -> list[dict]
store.update_amendment_status(plan_id, amendment_id, new_action) -> None
store.load_chat_session_id(plan_id) -> Optional[str]
store.save_chat_session_id(plan_id, session_id: Optional[str]) -> None
store.load_chat_messages(plan_id) -> list[dict]
store.save_chat_messages(plan_id, messages: list) -> None
```

### Methods to add in Feature A

```python
store.create_plan(title: str, description: str = "") -> str   # returns plan_id
store.validate_plan(plan_id: str) -> tuple[bool, list[str]]
store.finalize_plan(plan_id: str) -> None                     # raises ValueError if already finalized
store.set_plan_status(plan_id: str, status: str) -> None
store.get_approvals(plan_id: str) -> dict[str, bool]          # filter load_feedback action='approve', parse 'True'/'False'
store.get_answers(plan_id: str) -> dict[str, str]             # filter load_feedback action='answer'
```

Plus fix the `discover()` edge case: raise `MoplanNotFoundError` in non-git dirs when neither `.moplan/` nor git root is found, instead of silently bootstrapping at CWD.

### SQLite schema — single table, do not alter

```sql
CREATE TABLE plan_feedback (
    plan_id TEXT NOT NULL,
    section TEXT NOT NULL,
    action TEXT NOT NULL,
    value TEXT,
    question_id TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now')),
    PRIMARY KEY (plan_id, section, action, question_id)
);
```

### Section/action conventions

| Concept | section | action | value | question_id |
|---|---|---|---|---|
| Design approval | `design` | `approve` | `'True'`/`'False'` | `''` |
| Design comment | `design` | `comment` | text | `''` |
| Slice approval | `slice-<num>` | `approve` | `'True'`/`'False'` | `''` |
| Question answer | `questions` | `answer` | option key | qid |
| Amendment | `amendment` | `proposed`/`accept`/`reject` | JSON | amendment_id |
| Chat session ID | `chat` | `session_id` | session id | `''` |
| Chat messages | `chat` | `messages` | JSON array | `''` |
| **Task status (new, Feature D+E)** | `task` | `status` | `'todo'`/`'in_progress'`/`'done'` | slice_id |

---

## File layout (post-merge, pre-rename)

```
moplan/
├── .claude-plugin/
│   └── marketplace.json                  # plugin discovery manifest
├── .htmlgraph/                           # work tracker state (committed; .db gitignored)
├── .moplan/                            # local user state (gitignored; bootstrapped on test runs)
├── plugin/
│   ├── .claude-plugin/plugin.json        # v0.2.0 metadata
│   ├── commands/plan.md                  # /plan bash-injection launcher
│   ├── skills/plan/SKILL.md              # 390 lines; 6 htmlgraph refs to strip in Feature C
│   ├── agents/
│   │   ├── plan-critic.md                # haiku, Step 4 design critique
│   │   ├── feasibility-reviewer.md       # sonnet, Step 4 feasibility
│   │   ├── plan-researcher.md            # sonnet, Step 1 research (from feat-b4275a90)
│   │   └── plan-enricher.md              # sonnet, Step 2 Path A enrichment (from feat-b4275a90)
│   └── notebooks/
│       ├── plan_notebook.py              # main entry, 458 lines, marimo
│       ├── plan_export.py                # static HTML export
│       ├── moplan_store.py             # 408 lines, hybrid YAML+SQLite
│       ├── plan_persistence.py           # legacy shim — notebook still imports from here
│       ├── claude_chat.py                # Claude chat subprocess backend
│       ├── plan_ui.py                    # UI helpers
│       ├── critique_renderer.py
│       ├── amendment_parser.py
│       └── dagre_widget.py               # anywidget for dependency graph
├── scripts/
│   └── install-smoke-test.sh             # 4 automated subtests, ~7s runtime
├── README.md
├── CLAUDE.md                             # this file
└── .gitignore
```

---

## Marimo features in use (and coming)

### Currently used

- `mo.accordion` — collapsible review sections (A-G)
- `mo.sidebar(width="480px")` — Claude chat sidebar
- `mo.ui.chat` — chat UI with streaming generator
- `mo.ui.checkbox` / `mo.ui.radio` / `mo.ui.dropdown` / `mo.ui.text_area` / `mo.ui.dictionary` — review controls
- `mo.ui.anywidget` + `dagre_widget.DependencyGraphWidget` — dependency graph
- `mo.cli_args().get("plan")` — plan ID CLI arg (lines 70, 101)
- `mo.stop()` — halt cells when no plan selected
- `mo.ui.run_button` — finalize button

### Coming in Feature D+E

- `mo.query_params` — `?plan=X&view=tasks` deep linking
- `mo.routes` — view switching (no dynamic segments)
- `mo.ui.table` — task board with per-row `mo.ui.dropdown`
- `mo.state` — reactive setters for task status changes
- `mo.stat` + `mo.hstack` — count stats for task columns
- `mo.watch.file()` — only if needed for cross-process state sync

**Marimo gotchas to remember:** `mo.ui.table` row selection has bugs with filter/search (marimo issues #2736, #3610, #8023, #8029). Use per-row button widgets via `mo.ui.array`, not row selection. Also: `mo.routes` does not support dynamic segments like `#/plan/:id` — use `mo.query_params` for parameterized state.

---

## Session gotchas — learned the hard way

1. **Pre-toolUse hook resets staged state between Bash calls.** Stage + commit in a single Bash invocation using `&&`. Two separate Bash tool calls will lose the staging.
2. **Large heredoc commit messages hang** when piped to `git commit -F -`. Use a temp file: `git commit -F /tmp/msg.txt`.
3. **Orchestrator never edits directly.** Delegate Read/Grep/Glob to `htmlgraph:researcher`, Edit/Write to `htmlgraph:haiku-coder` (small edits), `sonnet-coder` (default), or `opus-coder` (complex reasoning).
4. **Features must be claimed before code changes.** `htmlgraph feature start <id>` before any delegation. Verify with `htmlgraph find <id>` after agent returns.
5. **Smoke test is the acceptance gate.** Must exit 0 in <15s after every feature. If a feature breaks it, fix the feature — don't lower the bar.
6. **Worktree + master drift risk.** Earlier in the 2026-04-13 session, real slice work lived in `.claude/worktrees/trk-84bcad47/` while the main working tree was on master. That worktree has since been fast-forward merged to master (commit fc59f44). Do not spawn worktrees unnecessarily — they create agent cwd confusion.
7. **WebSearch/WebFetch need to be in `~/.claude/settings.json` `permissions.allow`** or they fail silently for background agents. Already configured as of 2026-04-13.
8. **`mo.cli_args().get("plan")` already exists at plan_notebook.py:70** — reuse; do not invent new env vars for plan ID passing.
9. **Notebook persistence currently imports from `plan_persistence` module**, not `MoplanStore`. Migration is optional scope for Feature A — if it's skipped, the notebook still works via the legacy shim.
10. **HtmlGraph phantom features are possible.** If HtmlGraph status shows features with 9/9 or 6/6 steps "done" but the actual code changes don't exist, you're looking at orphaned records from a yolo run that never committed. Verify by running the functional check (`hasattr`, grep) before trusting "done" status.

---

## Commands reference

### User-facing

- `/plan` — bare: open picker-and-create UI in the notebook
- `/plan plan-<id>` — open a specific plan directly

### Dev

- `scripts/install-smoke-test.sh` — 4 automated tests, ~7s runtime, exit 0 = pass
- `cd plugin/notebooks && uv run --script plan_notebook.py -- --plan <path>` — launch notebook directly
- `htmlgraph status` — current work item counts
- `htmlgraph track show trk-84bcad47` — full track with feature list and dependency edges
- `htmlgraph feature start <id>` — claim a feature before code changes
- `htmlgraph feature complete <id>` — mark done

---

## When you (a fresh Claude Code session) resume work

1. Run `htmlgraph status` to see current active features.
2. Read this file top-to-bottom to refresh context.
3. Pick the next unblocked feature per the **Execution order** section (Feature A is the first unblocked todo).
4. Run `htmlgraph feature start <id>` before any code changes.
5. Delegate code work to `htmlgraph:sonnet-coder` (default) or `haiku-coder` (small edits).
6. Run smoke test after each feature: `scripts/install-smoke-test.sh` must exit 0.
7. Mark feature done with `htmlgraph feature complete <id>`.
8. Commit each feature's work with message format `feat(<area>): <summary> (feat-<id>)`.
9. When all remaining features are done (Features A, C, D+E), the user does the on-disk directory rename: `cd .. && mv planbook moplan && cd moplan`. That breaks the current Claude Code session; start a fresh one in the renamed directory. This file survives the move and is the handoff doc for the fresh session.
