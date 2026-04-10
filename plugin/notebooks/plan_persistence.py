"""Persistence helpers for CRISPI plan notebooks.

Thin, stateless wrappers over PlanbookStore. They exist so existing notebook
cells can keep importing module-level functions without knowing about the
store object. Every call re-discovers the store — cheap, and the store is
the single source of truth for the current .planbook/ location.

Handles plan feedback storage, amendment tracking, and plan finalization
(including the marimo HTML export of the archived plan).
"""

from __future__ import annotations

import os
import subprocess
from pathlib import Path
from typing import Any

from planbook_store import PlanbookStore


def _store() -> PlanbookStore:
    """Discover (or bootstrap) the PlanbookStore for the current CWD."""
    return PlanbookStore.discover()


def persist_feedback(
    plan_id: str,
    section: str,
    action: str,
    value: Any,
    question_id: str = "",
) -> None:
    """Write a single feedback entry to plan_feedback table."""
    _store().persist_feedback(plan_id, section, action, value, question_id)


def persist_amendment(plan_id: str, amendment: dict, amendment_id: str) -> None:
    """Store a proposed amendment from chat."""
    _store().persist_amendment(plan_id, amendment, amendment_id)


def get_amendments(plan_id: str) -> list[dict]:
    """Retrieve all amendments for a plan with their current status."""
    return _store().get_amendments(plan_id)


def update_amendment_status(plan_id: str, amendment_id: str, new_action: str) -> None:
    """Change an amendment's status (proposed -> accepted/rejected)."""
    _store().update_amendment_status(plan_id, amendment_id, new_action)


def finalize_plan(
    plan: dict,
    plan_path: Path,
    slice_approvals: dict[str, bool],
    question_answers: dict[str, Any],
    yaml_module: Any,
) -> str:
    """Finalize a plan: update YAML status, export HTML, return summary markdown."""
    updated = dict(plan)
    updated["meta"]["status"] = "finalized"
    updated["design"]["approved"] = True
    for s in updated.get("slices", []):
        s["approved"] = slice_approvals.get(s["id"], False)
    for q in updated.get("questions", []):
        q["answer"] = question_answers.get(q["id"])

    # Apply accepted amendments to slices.
    plan_id = updated["meta"]["id"]
    amendments = get_amendments(plan_id)
    applied_count = 0
    for amendment in amendments:
        if amendment["action"] != "accepted":
            continue
        amendment_id = amendment["id"]
        val = amendment["value"]
        slice_num = val.get("slice_num")
        operation = val.get("operation")
        field = val.get("field")
        content = val.get("content")
        if slice_num is None or operation is None or field is None:
            continue

        # Find the matching slice.
        slice_obj = None
        for s in updated.get("slices", []):
            if s.get("id") == slice_num or (
                isinstance(slice_num, int)
                and updated["slices"].index(s) == slice_num
            ):
                slice_obj = s
                break
        if slice_obj is None:
            continue

        # Apply the amendment based on operation type.
        if operation == "add":
            if field not in slice_obj:
                slice_obj[field] = []
            if isinstance(slice_obj[field], list):
                if isinstance(content, list):
                    slice_obj[field].extend(content)
                else:
                    slice_obj[field].append(content)
        elif operation == "set":
            slice_obj[field] = content
        elif operation == "remove":
            if (
                field in slice_obj
                and isinstance(slice_obj[field], list)
                and isinstance(content, list)
            ):
                slice_obj[field] = [x for x in slice_obj[field] if x not in content]

        update_amendment_status(plan_id, amendment_id, "applied")
        applied_count += 1

    plan_path.write_text(
        yaml_module.dump(
            updated, sort_keys=False, allow_unicode=True, default_flow_style=False
        )
    )

    approved = [s for s in updated["slices"] if s["approved"]]
    feature_lines = "\n".join(f"  - `{s['id']}` {s['title']}" for s in approved)
    decision_lines = "\n".join(
        f"- {q['text']}: **{q.get('answer', 'pending')}**"
        for q in updated.get("questions", [])
    )
    amendments_note = (
        f"\n- {applied_count} amendments applied" if applied_count > 0 else ""
    )

    # Export static HTML archive.
    export_path = plan_path.parent / f"{plan_id}.html"
    notebook_dir = Path.cwd()
    notebook_file = notebook_dir / "plan_notebook.py"
    if not notebook_file.exists():
        notebook_file = plan_path.parent.parent / "prototypes" / "plan_notebook.py"
    export_result = ""
    try:
        export_env = {**os.environ, "PLAN_EXPORT_MODE": "1"}
        subprocess.run(
            [
                "marimo", "export", "html", str(notebook_file),
                "-o", str(export_path), "--no-include-code",
                "--", "--plan", str(plan_path),
            ],
            capture_output=True, text=True, timeout=120,
            cwd=str(notebook_file.parent),
            env=export_env,
        )
        if export_path.exists() and export_path.stat().st_size > 1000:
            export_result = (
                f"\n\n**Exported:** `{export_path}` "
                f"({export_path.stat().st_size // 1024}KB)"
            )
        else:
            export_result = "\n\n**Export warning:** file created but may be incomplete"
    except Exception as e:
        export_result = f"\n\n**Export skipped:** {e}"

    return (
        f"## Plan Finalized\n\n"
        f"**{updated['meta']['title']}** — {len(approved)} slices approved.\n\n"
        f"**Features:**\n{feature_lines}\n\n"
        f"**Decisions:**\n{decision_lines}{amendments_note}\n\n"
        f"Saved to `{plan_path}` with status: **finalized**"
        f"{export_result}\n\n"
        f"> **Next steps:** the plan YAML is the deliverable — hand it off to\n"
        f"> your implementation workflow, or re-open this notebook later with\n"
        f"> `/plan {plan_id}` to review the archived state."
    )
