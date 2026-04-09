# Planbook

CRISPI structured planning for AI-assisted development. A Claude Code plugin that brings structured, reviewable plans to any project.

## What It Does

Planbook replaces freeform plan-mode text with structured YAML plans that have:

- **Vertical slices** with acceptance criteria, file lists, effort/risk ratings, and test strategies
- **Design questions** with recommended answers and option descriptions
- **Dual-agent critique** (design review + feasibility check) that challenges assumptions before you commit
- **Interactive review** via Marimo notebooks with persistent approvals
- **Dispatch** that converts approved slices into tracked work items

## The CRISPI Framework

Every plan follows the CRISPI structure:

| Section | Purpose |
|---------|---------|
| **Context** | What exists now, what's wrong, why it matters |
| **Requirements** | Measurable goals and hard constraints |
| **Implementation** | Vertical slices, each a deliverable unit |
| **Scrutiny** | Dual-agent critique challenging the plan |
| **Progress** | Approval state, feedback, finalization |

## Installation

```bash
claude plugin add planbook
```

Or from source:
```bash
claude --plugin-dir /path/to/planbook/plugin
```

## Usage

```
/plan "Add user authentication"
```

This triggers the full workflow:
1. **Research** — parallel agents investigate the codebase
2. **Generate** — structured YAML plan with slices, questions, design section
3. **Critique** — design critic + feasibility reviewer challenge the plan
4. **Review** — interactive Marimo notebook for human approval
5. **Dispatch** — approved slices become work items

## Plan YAML Schema

```yaml
meta:
  id: plan-<hex8>
  title: "Plan title"
  status: draft | review | finalized

design:
  problem: "Evidence-based description of current state"
  goals:
    - "Measurable outcome 1"
  constraints:
    - "Hard constraint — why it exists"

slices:
  - id: feat-<hex8>
    num: 1
    title: "Slice title"
    what: "Specific implementation details"
    why: "Why this slice exists"
    files: [path/to/file.go]
    deps: []
    done_when:
      - "Testable acceptance criterion"
    effort: S | M | L
    risk: Low | Med | High
    tests: "Unit + integration test descriptions"

questions:
  - id: q-<name>
    text: "Design question?"
    recommended: option-a
    options:
      - key: option-a
        label: "Description of option A"

critique:
  assumptions: [...]
  critics: [...]
  risks: [...]
  synthesis: "Key findings summary"
```

## Interactive Review

Plans are reviewed in Marimo notebooks that persist approvals to SQLite:

```bash
# Launch the review notebook
planbook review <plan-id>
```

The notebook shows:
- Design discussion with approve checkbox
- Each slice card with approve checkbox + comment field
- Design questions with dropdown answers
- AI critique with assumption badges
- Feedback summary with progress bar
- Finalize button (requires all sections approved)

## Agents

| Agent | Model | Purpose |
|-------|-------|---------|
| plan-critic | Haiku | Design review — challenges assumptions, identifies gaps |
| feasibility-reviewer | Sonnet | Code verification — checks claims against codebase |

## Project Structure

```
planbook/
  plugin/
    .claude-plugin/plugin.json    # Plugin manifest
    agents/                       # Critic agents
    skills/plan/SKILL.md          # Full planning workflow
    commands/plan.md              # /plan slash command
  notebooks/
    plan_notebook.py              # Main review notebook (Marimo)
    plan_ui.py                    # UI components
    plan_persistence.py           # SQLite persistence layer
    plan_export.py                # HTML/PDF export
    chat_widget.py                # AI chat in review
    claude_chat.py                # Claude CLI integration
    amendment_parser.py           # AMEND directive parser
    critique_renderer.py          # Critique section renderer
    dagre_widget.py               # Dependency graph widget
  docs/                           # Documentation
```

## Origins

Planbook was extracted from [HtmlGraph](https://github.com/shakestzd/htmlgraph), a local-first observability platform for AI-assisted development. The planning system was originally built as an internal tool for coordinating multi-agent development sessions and evolved into a standalone capability.

## License

MIT
