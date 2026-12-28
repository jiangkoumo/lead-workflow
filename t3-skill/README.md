# `t3-skill/lead`: T3 Code Standalone-Thread Coordinator Skill

Connects the generic verification gates (`templates/`, `tools/`) to **T3 Code standalone top-level thread orchestration** (`t3_thread_launch` / `t3_thread_read` / `t3_thread_send` / `t3_thread_wait` / `t3_thread_organize`) instead of opaque subagents, using progressive disclosure to keep coordinator context lean.

## Structure

- `lead/SKILL.md`: Core coordinator runbook (3 workflow tiers, cross-vendor model rules, token-saving rules, S0–S6 closed loop, and 2-round circuit breaker).
- `lead/references/decomposition.md`: High-cohesion, low-coupling task decomposition guide (write-set + hidden-resource orthogonality, wave scheduling, 4-question checklist, and report size limits).
- `lead/references/model-profiles.example.json`: Template for switchable model profiles (`default`, `strict-review`, `budget`). Copy to `model-profiles.json` (gitignored) and populate with models from your T3 Code `orchestrator_capabilities`.
- `lead/references/projects.example.md`: Template for your local/remote T3 `environmentId`, `projectId`, task directories, and build guards. Copy to `projects.md` (gitignored).
- `lead/references/reply-style.md`: 5 compact reply templates (A–E) and T3 `html_preview` / `html_render` inline chart guidelines.
- `lead/references/t3-features.md`: Copy-ready T3 Code MCP patterns (`t3_thread_launch` with `outputSchema` & `reviewPullRequest`, `t3_thread_group`, `t3_environment_read`, `t3_thread_organize`, `t3_pending_request`, 45m low-token `schedule_task`, native Issue linking, attachment uploads, `t3_worktree_handoff`, and PR/CI watching).
- `lead/references/project-bootstrap.md`: 2-minute minimal `project.json` + `checklist.json` setup for hooking any new repository into `gate.py`.
- `lead/templates/ACCEPT-TEST.md`: Independent acceptance-test prompt template (must fail on base, pass on head).

## Setup

1. Copy the example configs and customize them for your environment (both target files are gitignored):

```bash
cd /path/to/lead-workflow/t3-skill/lead/references
cp projects.example.md projects.md
cp model-profiles.example.json model-profiles.json
```

2. Symlink `lead` into your agent skill directories so edits take effect immediately:

```bash
SRC="/path/to/lead-workflow/t3-skill/lead"
ln -sfn "$SRC" "$HOME/.agents/skills/lead"
ln -sfn "$SRC" "$HOME/.gemini/config/skills/lead"
ln -sfn "$SRC" "$HOME/.claude/skills/lead"
ln -sfn "$SRC" "$HOME/.codex/skills/lead"
ln -sfn "$SRC" "$HOME/.pi/agent/skills/lead"
```

3. Open any top-level T3 Code thread and invoke `lead`, e.g.:
   - `lead: split this feature into parallel cards and launch writer threads`
   - `Use lead to pin this branch and launch an independent cross-vendor review thread`
   - `Use lead to bootstrap gate.py for this repository`
