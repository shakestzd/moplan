"""PlanbookStore — hybrid storage for the planbook plugin.

**Interface contract (HARD GATE — document before any caller refactors)**

PlanbookStore is the single abstraction for planbook project-local state. All
notebooks, persistence helpers, and chat backends go through this class.

Layout inside `.planbook/`:

    .planbook/
      plans/                  # human-readable, mergeable plan artifacts
        plan-<id>.yaml        # one file per plan (YAML is the source of truth
                              #   for plan structure — slices, questions, critique)
      planbook.db             # SQLite for state that needs atomic writes
                              # (approvals, question answers, amendments,
                              #  chat sessions, chat message history)

Design decisions embedded in this contract (from plan-9ae3f59b questions):

  q-storage-format = C (hybrid)
    Plan content is human-facing YAML so plans can be hand-edited, reviewed
    in PRs, and merged by humans. Approval/chat state is row-level SQLite so
    concurrent writes from the marimo UI don't corrupt each other.

  q-plan-discovery = A
    `.planbook/` is discovered by walking up from CWD until either:
      1. `.planbook/` is found at some ancestor, OR
      2. a git repo root is reached (marker: `.git` exists there), OR
      3. the filesystem root is reached.
    If none found: the store bootstraps `.planbook/` at the git root (or CWD
    if not in a git repo) and LOGS the action clearly. Never silently no-ops
    (per feasibility risk R1).

Discovery contract:

    store = PlanbookStore.discover()          # walks up from Path.cwd()
    store = PlanbookStore.discover(start=p)   # walks up from `p`
    store = PlanbookStore(root=Path('/x/.planbook'))   # explicit root

    store.root         # Path to the .planbook/ directory
    store.db_path      # Path to .planbook/planbook.db
    store.plans_dir    # Path to .planbook/plans/
    store.project_dir  # parent of .planbook/ — the project root
                       # (used as cwd for the claude subprocess so sessions
                       #  bind to the real project, not the notebook dir)

Plans (YAML, file-per-plan):

    store.list_plans()                 # -> {label: absolute_path_str}
    store.plan_path(plan_id)           # -> Path to plan-<id>.yaml
    store.read_plan(plan_id)           # -> dict (raises FileNotFoundError)
    store.write_plan(plan_id, data)    # atomic write (.tmp then rename)

Feedback / approvals / amendments (SQLite rows):

    store.persist_feedback(plan_id, section, action, value, question_id='')
    store.load_feedback(plan_id)       # -> {'section:action[:qid]': value}
    store.persist_amendment(plan_id, amendment_dict, amendment_id)
    store.get_amendments(plan_id)      # -> list[{id, action, value}]
    store.update_amendment_status(plan_id, amendment_id, new_action)

Chat sessions and message history (SQLite rows):

    store.load_chat_session_id(plan_id)       # -> str | None
    store.save_chat_session_id(plan_id, sid)
    store.load_chat_messages(plan_id)         # -> list[{role, content}]
    store.save_chat_messages(plan_id, msgs)   # append-only merge

The SQLite schema is owned and managed by this module. `_ensure_schema` is
idempotent — safe to call on every construction.

Prior art this replaces:
  - plan_persistence.py:53 `_get_db()` — the single existing abstraction point
  - ad-hoc walk-up probes duplicated in plan_notebook.py, plan_export.py, and
    plan_persistence.py (three copies of the same candidate-list logic)
  - all references to `HTMLGRAPH_DIR` env var and `htmlgraph.db` filename
"""

from __future__ import annotations

import json
import os
import sqlite3
import sys
from pathlib import Path
from typing import Any, Optional

__all__ = ["PlanbookStore"]

PLANBOOK_DIRNAME = ".planbook"
PLANBOOK_DB_NAME = "planbook.db"
PLANS_SUBDIR = "plans"


def _log(msg: str) -> None:
    """Write a single line of diagnostic output to stderr.

    Used for bootstrap events and discovery decisions — never silent no-ops.
    stderr so it does not pollute marimo's stdout / HTML export.
    """
    try:
        sys.stderr.write(f"[planbook] {msg}\n")
        sys.stderr.flush()
    except Exception:
        pass


class PlanbookStore:
    """Planbook-native project storage. See module docstring for the contract."""

    def __init__(self, root: Path) -> None:
        """Bind to an existing or to-be-created `.planbook/` directory.

        Callers that want discovery semantics should use `discover()` instead
        of constructing directly.
        """
        self.root = Path(root)
        self.db_path = self.root / PLANBOOK_DB_NAME
        self.plans_dir = self.root / PLANS_SUBDIR
        self._ensure_layout()
        self._ensure_schema()

    # ------------------------------------------------------------------
    # Discovery + bootstrap
    # ------------------------------------------------------------------

    @classmethod
    def discover(cls, start: Optional[Path] = None) -> "PlanbookStore":
        """Walk up from `start` (or CWD) looking for `.planbook/`.

        Stops at either (a) the first ancestor that contains `.planbook/`,
        (b) a git repo root (ancestor containing `.git`), or (c) filesystem
        root. If `.planbook/` was not found, it is bootstrapped at the git
        root (or `start` if no git repo) and the action is logged. Never
        silent no-op (per R1).
        """
        start = Path(start or Path.cwd()).resolve()
        git_root: Optional[Path] = None
        current = start
        while True:
            candidate = current / PLANBOOK_DIRNAME
            if candidate.is_dir():
                return cls(candidate)
            if git_root is None and (current / ".git").exists():
                git_root = current
                # Don't break — allow walking above the git root only if
                # the user really wants a monorepo-wide store. But per
                # q-plan-discovery=A we stop HERE to bootstrap if nothing
                # was found at or below the git root.
                break
            if current.parent == current:
                break
            current = current.parent

        bootstrap_at = git_root or start
        planbook_root = bootstrap_at / PLANBOOK_DIRNAME
        _log(
            f"bootstrapping new store at {planbook_root} "
            f"(searched from {start}, git_root={git_root})"
        )
        return cls(planbook_root)

    # ------------------------------------------------------------------
    # Layout + schema
    # ------------------------------------------------------------------

    def _ensure_layout(self) -> None:
        self.root.mkdir(parents=True, exist_ok=True)
        self.plans_dir.mkdir(parents=True, exist_ok=True)

    def _ensure_schema(self) -> None:
        conn = sqlite3.connect(str(self.db_path))
        try:
            conn.execute(
                """CREATE TABLE IF NOT EXISTS plan_feedback (
                    plan_id     TEXT NOT NULL,
                    section     TEXT NOT NULL,
                    action      TEXT NOT NULL,
                    value       TEXT,
                    question_id TEXT NOT NULL DEFAULT '',
                    created_at  TEXT NOT NULL DEFAULT (datetime('now')),
                    updated_at  TEXT NOT NULL DEFAULT (datetime('now')),
                    PRIMARY KEY (plan_id, section, action, question_id)
                )"""
            )
            conn.commit()
        finally:
            conn.close()

    # ------------------------------------------------------------------
    # Properties
    # ------------------------------------------------------------------

    @property
    def project_dir(self) -> Path:
        """Parent directory of `.planbook/` — the project root.

        Used as the cwd for the claude subprocess so sessions bind to the
        real project, not the notebook directory.
        """
        return self.root.parent

    # ------------------------------------------------------------------
    # Plan YAML files
    # ------------------------------------------------------------------

    def plan_path(self, plan_id: str) -> Path:
        """Canonical YAML path for a plan id."""
        return self.plans_dir / f"plan-{plan_id}.yaml" if not plan_id.startswith("plan-") else self.plans_dir / f"{plan_id}.yaml"

    def list_plans(self) -> dict[str, str]:
        """Return {label: absolute_path_str} for every plan-*.yaml found.

        Label format: `"<plan_id> — <title>"`. Unreadable files are skipped.
        """
        import yaml  # local import so `import planbook_store` has no heavy deps

        result: dict[str, str] = {}
        for f in sorted(self.plans_dir.glob("plan-*.yaml")):
            try:
                data = yaml.safe_load(f.read_text())
                label = f"{data['meta']['id']} — {data['meta']['title']}"
                result[label] = str(f)
            except Exception:
                continue
        return result

    def read_plan(self, plan_id: str) -> dict:
        import yaml

        path = self.plan_path(plan_id)
        if not path.exists():
            raise FileNotFoundError(f"plan not found: {path}")
        return yaml.safe_load(path.read_text())

    def write_plan(self, plan_id: str, data: dict) -> None:
        """Atomic write of plan YAML — write-temp-then-rename."""
        import yaml

        path = self.plan_path(plan_id)
        tmp = path.with_suffix(path.suffix + ".tmp")
        tmp.write_text(
            yaml.dump(data, sort_keys=False, allow_unicode=True, default_flow_style=False)
        )
        os.replace(tmp, path)

    # ------------------------------------------------------------------
    # SQLite feedback / approvals
    # ------------------------------------------------------------------

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(str(self.db_path))

    def persist_feedback(
        self,
        plan_id: str,
        section: str,
        action: str,
        value: Any,
        question_id: str = "",
    ) -> None:
        conn = self._connect()
        try:
            conn.execute(
                """INSERT OR REPLACE INTO plan_feedback
                       (plan_id, section, action, value, question_id, updated_at)
                   VALUES (?, ?, ?, ?, ?, datetime('now'))""",
                (plan_id, section, action, str(value), question_id),
            )
            conn.commit()
        finally:
            conn.close()

    def load_feedback(self, plan_id: str) -> dict[str, str]:
        """Return all feedback rows as `{section:action[:qid]: value}`."""
        conn = self._connect()
        conn.row_factory = sqlite3.Row
        try:
            rows = conn.execute(
                "SELECT section, action, value, question_id "
                "FROM plan_feedback WHERE plan_id = ?",
                (plan_id,),
            ).fetchall()
        finally:
            conn.close()
        out: dict[str, str] = {}
        for r in rows:
            key = f"{r['section']}:{r['action']}"
            if r["question_id"]:
                key += f":{r['question_id']}"
            out[key] = r["value"] or ""
        return out

    # ------------------------------------------------------------------
    # Amendments
    # ------------------------------------------------------------------

    def persist_amendment(
        self, plan_id: str, amendment: dict, amendment_id: str
    ) -> None:
        self.persist_feedback(
            plan_id,
            "amendment",
            "proposed",
            json.dumps(amendment),
            question_id=amendment_id,
        )

    def get_amendments(self, plan_id: str) -> list[dict]:
        conn = self._connect()
        conn.row_factory = sqlite3.Row
        try:
            rows = conn.execute(
                "SELECT action, value, question_id FROM plan_feedback "
                "WHERE plan_id = ? AND section = 'amendment' "
                "ORDER BY created_at ASC",
                (plan_id,),
            ).fetchall()
        finally:
            conn.close()
        results: list[dict] = []
        for r in rows:
            try:
                val = json.loads(r["value"] or "{}")
            except (json.JSONDecodeError, TypeError):
                val = {}
            results.append(
                {"id": r["question_id"], "action": r["action"], "value": val}
            )
        return results

    def update_amendment_status(
        self, plan_id: str, amendment_id: str, new_action: str
    ) -> None:
        conn = self._connect()
        try:
            conn.execute(
                "UPDATE plan_feedback SET action = ?, updated_at = datetime('now') "
                "WHERE plan_id = ? AND section = 'amendment' AND question_id = ?",
                (new_action, plan_id, amendment_id),
            )
            conn.commit()
        finally:
            conn.close()

    # ------------------------------------------------------------------
    # Chat session + message history
    # ------------------------------------------------------------------

    def load_chat_session_id(self, plan_id: str) -> Optional[str]:
        conn = self._connect()
        try:
            row = conn.execute(
                "SELECT value FROM plan_feedback "
                "WHERE plan_id = ? AND section = 'chat' AND action = 'session_id'",
                (plan_id,),
            ).fetchone()
        finally:
            conn.close()
        return row[0] if row and row[0] else None

    def save_chat_session_id(self, plan_id: str, session_id: Optional[str]) -> None:
        self.persist_feedback(plan_id, "chat", "session_id", session_id or "")

    def load_chat_messages(self, plan_id: str) -> list[dict]:
        conn = self._connect()
        try:
            row = conn.execute(
                "SELECT value FROM plan_feedback "
                "WHERE plan_id = ? AND section = 'chat' AND action = 'messages'",
                (plan_id,),
            ).fetchone()
        finally:
            conn.close()
        if not row or not row[0]:
            return []
        try:
            return json.loads(row[0])
        except (json.JSONDecodeError, TypeError):
            return []

    def save_chat_messages(self, plan_id: str, messages: list) -> None:
        """Append-only merge of incoming messages into existing history.

        mo.ui.chat hands us the current turn's messages each call, so we
        de-dupe by (role, content) against stored history before writing.
        """
        existing = self.load_chat_messages(plan_id)
        incoming = [
            {
                "role": getattr(m, "role", None)
                or (m.get("role", "user") if isinstance(m, dict) else "user"),
                "content": str(
                    getattr(m, "content", None)
                    if hasattr(m, "content")
                    else (m.get("content", "") if isinstance(m, dict) else m)
                ),
            }
            for m in messages
        ]
        seen = {(m["role"], m["content"]) for m in existing}
        for m in incoming:
            key = (m["role"], m["content"])
            if key not in seen:
                existing.append(m)
                seen.add(key)
        self.persist_feedback(plan_id, "chat", "messages", json.dumps(existing))
