# /// script
# requires-python = ">=3.9"
# dependencies = [
#     "marimo>=0.22.4",
#     "pyyaml>=6.0",
#     "anywidget>=0.9",
#     "traitlets>=5.0",
# ]
# ///

import marimo

__generated_with = "0.22.4"
app = marimo.App(width="medium", app_title="CRISPI Plan Archive")


@app.cell
def _():
    import marimo as mo
    from pathlib import Path
    import yaml
    from plan_ui import (
        stat_card, effort_badge, risk_badge,
        render_plan_header, render_slice_cards,
        render_questions, render_chat_history_bubbles,
    )
    from planbook_store import PlanbookStore
    from critique_renderer import render_critique
    from dagre_widget import DependencyGraphWidget
    return (
        DependencyGraphWidget, Path, PlanbookStore, effort_badge,
        mo, render_critique, render_plan_header, render_questions,
        render_slice_cards, render_chat_history_bubbles,
        risk_badge, stat_card, yaml,
    )


@app.cell
def _(Path, PlanbookStore, mo, yaml):
    # Discover the planbook store for feedback lookups.
    store = PlanbookStore.discover()

    # Plan path: CLI arg (--plan) takes a full path or a bare plan-id.
    _cli_plan = mo.cli_args().get("plan") or ""
    _selected = ""
    if _cli_plan:
        _as_path = Path(_cli_plan)
        _selected = str(_as_path) if _as_path.exists() else str(store.plan_path(_cli_plan))
    mo.stop(not _selected, mo.md("**No plan specified.** Pass `--plan <id-or-path>`."))
    plan_path = Path(_selected)
    mo.stop(not plan_path.exists(), mo.md(f"File not found: `{plan_path}`"))
    plan = yaml.safe_load(plan_path.read_text())
    plan_id = plan["meta"]["id"]
    return plan, plan_id, plan_path, store


@app.cell
def _(plan_id, store):
    # Load feedback (approvals, question answers, amendments) from the store.
    saved_feedback = store.load_feedback(plan_id)
    return (saved_feedback,)


@app.cell
def _(DependencyGraphWidget, mo, plan, plan_id, plan_path, render_plan_header, stat_card):
    # --- Plan header + dependency graph (always visible, outside accordion) ---
    _meta = {**plan["meta"], "_slices_count": len(plan.get("slices", []))}
    _header = render_plan_header(_meta, mo, stat_card)

    _slices = plan.get("slices", [])
    _nodes = [
        {"id": s["id"], "num": s["num"], "name": s["title"],
         "status": "approved" if s.get("approved") else "todo",
         "deps": ",".join(str(d) for d in s.get("deps", []))}
        for s in _slices
    ]
    _graph = mo.ui.anywidget(DependencyGraphWidget(nodes=_nodes, approved_ids=[
        s["id"] for s in _slices if s.get("approved")
    ]))

    header_output = mo.vstack([
        _header,
        mo.md("### Dependency Graph"),
        _graph,
        mo.accordion({f"**ID:** `{plan_id}` | **SOURCE:** `{plan_path}`": mo.md(f"`{plan_path}`")}),
    ])
    return header_output,


@app.cell
def _(mo, plan, saved_feedback):
    # --- Section A — Design Discussion (static) ---
    _design = plan.get("design", {})
    _design_ok = saved_feedback.get("design:approve", "false").lower() == "true"
    _comment = saved_feedback.get("design:comment", _design.get("comment", ""))

    _sections = []
    if _design.get("problem"):
        _sections.append(mo.md(f"### Problem\n\n{_design['problem']}"))
    if _design.get("goals"):
        _goals = "\n".join(f"- {g}" for g in _design["goals"])
        _sections.append(mo.md(f"### Goals\n\n{_goals}"))
    if _design.get("constraints"):
        _constraints = "\n".join(f"- {c}" for c in _design["constraints"])
        _sections.append(mo.md(f"### Constraints\n\n{_constraints}"))
    if _design.get("content"):
        _sections.append(mo.md(_design["content"]))
    if not _sections:
        _sections.append(mo.md("_No design content._"))

    _approval_kind = "success" if _design_ok else "warn"
    _approval_text = "Design: Approved" if _design_ok else "Design: Pending"
    _approval_badge = mo.callout(mo.md(f"**{_approval_text}**"), kind=_approval_kind)

    _comment_section = []
    if _comment:
        _comment_section = [mo.callout(mo.md(f"**Reviewer comment:** {_comment}"), kind="info")]

    design_output = mo.vstack(
        _sections
        + [_approval_badge]
        + _comment_section
    )
    return design_output,


@app.cell
def _(effort_badge, mo, plan, render_slice_cards, risk_badge, saved_feedback):
    # --- Section B — Vertical Slices (static, no checkboxes) ---
    _slices = plan.get("slices", [])
    _cards = render_slice_cards(
        _slices, saved_feedback,
        effort_badge_fn=effort_badge,
        risk_badge_fn=risk_badge,
        mo=mo,
        slice_approvals=None,  # None = static mode: reads from saved_feedback
    )
    slices_output = mo.vstack([
        mo.md("Slice approvals (archived)"),
        mo.accordion(_cards, multiple=True),
    ])
    return slices_output,


@app.cell
def _(mo, plan, render_questions, saved_feedback):
    # --- Section C — Open Questions (static, no radio buttons) ---
    _questions = plan.get("questions", [])
    if _questions:
        questions_output = render_questions(
            _questions, saved_feedback, mo,
            question_inputs=None,  # None = static mode: reads from saved_feedback
        )
    else:
        questions_output = mo.md("_No questions defined._")
    return questions_output,


@app.cell
def _(plan, render_critique):
    # --- Section D — AI Critique (already handles None gracefully) ---
    critique_output = render_critique(plan.get("critique"))
    return critique_output,


@app.cell
def _(mo, plan, saved_feedback):
    # --- Amendments (static, no dropdowns) ---
    import json as _json

    # Load amendments from saved_feedback directly (section='amendment').
    _raw = {k: v for k, v in saved_feedback.items() if k.startswith("amendment:")}
    # Rebuild amendment list from plan_feedback keys: "amendment:<action>:<id>"
    _amendments = []
    for _key, _val in _raw.items():
        _parts = _key.split(":", 2)
        if len(_parts) == 3:
            _, _action, _aid = _parts
            try:
                _aval = _json.loads(_val)
            except (_json.JSONDecodeError, TypeError):
                _aval = {}
            _amendments.append({"id": _aid, "action": _action, "value": _aval})

    if not _amendments:
        amendments_output = mo.md("_No amendments recorded._")
    else:
        _pending = sum(1 for a in _amendments if a["action"] == "proposed")
        _accepted = sum(1 for a in _amendments if a["action"] == "accepted")
        _rejected = sum(1 for a in _amendments if a["action"] == "rejected")
        _status = (
            f"**{_pending}** pending | "
            f"**{_accepted}** accepted | "
            f"**{_rejected}** rejected"
        )
        _action_to_kind = {"accepted": "success", "rejected": "danger", "proposed": "neutral", "applied": "success"}
        _action_to_display = {"proposed": "Pending", "accepted": "Accepted", "rejected": "Rejected", "applied": "Applied"}
        _rows = []
        for _a in _amendments:
            _kind = _action_to_kind.get(_a["action"], "neutral")
            _display = _action_to_display.get(_a["action"], "Pending")
            _label = (
                f"Slice {_a['value'].get('slice_num', '?')}: "
                f"{_a['value'].get('operation', '?')} {_a['value'].get('field', '?')} "
                f"— {_a['value'].get('content', '')[:60]}"
            )
            _rows.append(mo.callout(mo.md(f"**{_display}** — {_label}"), kind=_kind))
        amendments_output = mo.vstack([
            mo.md(_status),
            *_rows,
        ])
    return amendments_output,


@app.cell
def _(mo, plan, saved_feedback, stat_card):
    # --- Section E — Feedback Summary (static, no finalize button) ---
    _slices = plan.get("slices", [])
    _questions = plan.get("questions", [])

    _design_ok = saved_feedback.get("design:approve", "false").lower() == "true"
    _approved_slices = sum(
        1 for s in _slices
        if saved_feedback.get(f"slice-{s['num']}:approve", "false").lower() == "true"
    )
    _answered_qs = sum(
        1 for q in _questions
        if saved_feedback.get(f"questions:answer:{q['id']}") or q.get("answer")
    )

    _total = 1 + len(_slices) + len(_questions)
    _approved = (1 if _design_ok else 0) + _approved_slices + _answered_qs
    _pct = round(_approved / _total * 100) if _total > 0 else 0
    _all_ok = _approved == _total and _total > 0
    _bar_color = "#16a34a" if _all_ok else "#3b82f6"

    _d_bg, _d_fg, _d_bd = (
        ("#dcfce7", "#166534", "#86efac") if _design_ok
        else ("#fef3c7", "#92400e", "#f59e0b")
    )
    _q_bg, _q_fg, _q_bd = (
        ("#dcfce7", "#166534", "#86efac") if _answered_qs == len(_questions)
        else ("#fef3c7", "#92400e", "#f59e0b")
    )

    _progress_bar = mo.Html(
        f'<div style="display:flex;justify-content:space-between;font-size:0.8rem;'
        f'margin-bottom:4px"><span><strong>Review Progress</strong></span>'
        f'<span>{_approved} of {_total} completed &middot; {_total - _approved} remaining'
        f'</span></div>'
        f'<div style="background:var(--marimo-monochrome-100,#e0e0e0);'
        f'border-radius:6px;height:14px;overflow:hidden">'
        f'<div style="background:{_bar_color};height:100%;width:{_pct}%;'
        f'border-radius:6px"></div></div>'
    )

    _status_callout = (
        mo.callout(mo.md("**Plan finalized**"), kind="success")
        if plan.get("meta", {}).get("status") == "finalized"
        else (
            mo.callout(mo.md("**Review complete** — all sections approved"), kind="success")
            if _all_ok
            else mo.callout(mo.md("Review in progress — not all sections approved"), kind="warn")
        )
    )

    # Static decisions table via HTML (not mo.md markdown — marimo renders markdown tables as dataframe UI).
    _decision_rows_html = "".join(
        f"<tr><td style='padding:8px 12px;border-bottom:1px solid #e5e7eb'>{q['text']}</td>"
        f"<td style='padding:8px 12px;border-bottom:1px solid #e5e7eb;font-weight:600'>"
        f"{saved_feedback.get('questions:answer:' + q['id']) or q.get('answer') or '<em>pending</em>'}</td></tr>"
        for q in _questions
    )
    _decisions_table = mo.Html(
        f"<div style='margin:8px 0'><strong>Decisions Made</strong>"
        f"<table style='width:100%;border-collapse:collapse;margin-top:8px'>"
        f"<thead><tr style='border-bottom:2px solid #d1d5db'>"
        f"<th style='text-align:left;padding:8px 12px'>Question</th>"
        f"<th style='text-align:left;padding:8px 12px'>Decision</th></tr></thead>"
        f"<tbody>{_decision_rows_html}</tbody></table></div>"
    ) if _questions else mo.md("_No questions._")

    feedback_output = mo.vstack([
        mo.hstack([
            stat_card("Slices", f"{_approved_slices}/{len(_slices)}", "#f0f4ff", "#1e3a5f", "#93c5fd"),
            stat_card("Design", "Approved" if _design_ok else "Pending", _d_bg, _d_fg, _d_bd),
            stat_card("Questions", f"{_answered_qs}/{len(_questions)}", _q_bg, _q_fg, _q_bd),
            stat_card(
                "Progress", f"{_pct}%",
                "#dcfce7" if _all_ok else "#f0f4ff",
                "#166534" if _all_ok else "#1e3a5f",
                "#86efac" if _all_ok else "#93c5fd",
            ),
        ], justify="space-between", gap=0.75),
        _progress_bar,
        _decisions_table,
        _status_callout,
    ])
    return feedback_output,


@app.cell
def _(mo, plan_id, render_chat_history_bubbles, store):
    # --- Section F — Plan Discussion (static bubbles) ---
    _history = store.load_chat_messages(plan_id)

    if _history:
        _bubbles = render_chat_history_bubbles(_history, mo)
        chat_output = mo.vstack([
            mo.md(f"*{len(_history)} messages*"),
            *_bubbles,
        ])
    else:
        chat_output = mo.md("_No chat history recorded._")
    return chat_output,


@app.cell
def _(
    amendments_output,
    chat_output,
    critique_output,
    design_output,
    feedback_output,
    header_output,
    mo,
    questions_output,
    slices_output,
):
    # --- Final assembly: header always visible, sections in accordion ---
    mo.vstack([
        header_output,
        mo.accordion(
            {
                "## A. Design Discussion": design_output,
                "## B. Vertical Slices": slices_output,
                "## C. Open Questions": questions_output,
                "## D. AI Critique Results": critique_output,
                "## E. Amendments": amendments_output,
                "## F. Feedback Summary": feedback_output,
                "## G. Plan Discussion": chat_output,
            },
            multiple=True,
            lazy=True,
        ),
    ])
    return


if __name__ == "__main__":
    app.run()
