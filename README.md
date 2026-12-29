# lead-workflow

[中文文档](README-zh.md)

**A zero-dependency verification gate toolkit and T3 Code standalone-thread coordinator skill (`lead`) for multi-agent software engineering.**

`lead-workflow` separates **generic engineering governance** (immutable commit pinning, contract freezing, cross-vendor evidence-based review, structured finding disposition, 2-round circuit breaker, parallel write-set conflict detection) from **per-project configuration**, and pairs it with a progressive-disclosure **T3 Code `lead` skill** that orchestrates work via visible, worktree-isolated top-level threads rather than opaque subagents.

---

## Why `lead-workflow`?

Most multi-agent setups fail in predictable ways:
- **Agents grade their own homework** — writers write weak tests or silently weaken assertions.
- **Reviews chase moving targets** — the branch changes mid-review, or reviewers produce speculative opinions without running commands.
- **Infinite rework loops** — round 3+ fix threads drift far from the original requirement and burn tokens.
- **Hidden coupling kills parallelism** — two cards touch different files yet collide on shared build targets, timeout-sensitive DB tests, worktree slots, or ports.
- **Coordinator context bloat** — reading full worker transcripts and 100 KB raw logs drains the coordinator's window.

`lead-workflow` addresses each with lightweight, script-enforced gates + clear operating rules:

| Principle | How it is enforced |
| --- | --- |
| **Pinned-commit reviews** | `tools/gate.py pin` freezes `CONTRACT.md`, records exact `head` / `base` / gate SHAs, runs cheap checks first, and voids (`VOID.json`) if the branch moves mid-review. |
| **Tamper-resistant gates** | `gate.py` runs rules & checklists from a read-only `git archive` snapshot at pin time — task branches cannot weaken the gate. |
| **Evidence-based cross-vendor review** | Writers, independent acceptance tests, and reviewers use different model vendors. Every blocking finding requires a runnable command, actual vs. expected output, and base-commit comparison (`base=通过` = regression, cannot be dismissed out of scope). |
| **Incremental fix verification + 2-round breaker** | Round 1+ uses `VERIFY` (incremental diff & carried findings only). Any finding still open after 2 fix rounds — or entering round 3 — halts automatically until the user picks an explicit option (`--user-ok`). |
| **High-cohesion, low-coupling task splitting** | `t3-skill/lead/references/decomposition.md` enforces write-set + hidden-resource orthogonality, wave scheduling, tiered model assignment, and ≤ 15 KB report budgets. |
| **Standalone T3 Code threads** | Every worker, acceptance-test, review, and fix runs in its own top-level T3 thread (`t3_thread_launch`) with managed worktrees, `outputSchema` structured handoffs, batch grouping (`t3_thread_group`), and compact reply templates (A–E). |

---

## Repository Layout

```text
lead-workflow/
├── tools/                     # Zero-dependency Python 3 gate CLI
│   ├── gate.py                # pin / check / rules / accept (snapshot-isolated)
│   ├── card.py                # Per-card rounds.json & frozen CONTRACT.md state
│   ├── dispose.py             # Coordinator disposition (ingest / set / close / list)
│   ├── findings.py            # Structured findings block parser & validator
│   ├── inflight.py            # Planned-path overlap check against active worktrees
│   ├── checklist.py           # Diff-triggered reliability checklist matcher
│   ├── task_lint.py           # Pre-dispatch task/review/verify sheet linter
│   └── report_lint.py         # Six-section handoff report validator
├── templates/                 # Task, full review, incremental verify, severity tiers
├── t3-skill/                  # T3 Code standalone-thread coordinator skill (`lead`)
│   ├── README.md
│   └── lead/
│       ├── SKILL.md
│       ├── references/
│       │   ├── decomposition.md
│       │   ├── model-profiles.example.json
│       │   ├── project-bootstrap.md
│       │   ├── projects.example.md
│       │   ├── reply-style.md
│       │   └── t3-features.md
│       └── templates/ACCEPT-TEST.md
├── tests/                     # Unit tests (unittest, zero external deps)
├── gates.default.json         # Default observe / enforce policy switches
├── manifest.sh / sync.sh      # Checksum manifest & multi-host sync helper
└── .githooks/pre-commit       # Keeps MANIFEST.sha256 in sync on commit
```

---

## Quick Start

### 1. Clone & Verify

Requirements: Python 3.9+ and `git` (zero third-party Python packages).

```bash
git clone https://github.com/jiangkoumo/lead-workflow.git ~/lead-workflow
cd ~/lead-workflow
git config core.hooksPath .githooks
python3 -B -m unittest discover -s tests -v
```

### 2. Install the `lead` Skill for T3 Code

```bash
cd ~/lead-workflow/t3-skill/lead/references
cp projects.example.md projects.md
cp model-profiles.example.json model-profiles.json
# Edit projects.md (your T3 projectId / environmentId / task dirs)
# and model-profiles.json (models available in your T3 orchestrator_capabilities)

SRC="$HOME/lead-workflow/t3-skill/lead"
ln -sfn "$SRC" "$HOME/.agents/skills/lead"
ln -sfn "$SRC" "$HOME/.gemini/config/skills/lead"
ln -sfn "$SRC" "$HOME/.claude/skills/lead"
ln -sfn "$SRC" "$HOME/.codex/skills/lead"
ln -sfn "$SRC" "$HOME/.pi/agent/skills/lead"
```

> `projects.md` and `model-profiles.json` are gitignored so your personal machine IDs, paths, and model profiles never leak into git commits.

### 3. Bootstrap a Project Layer (2 Minutes)

Each repository you govern gets a tiny local project-layer git repo with `project.json` and `checklist.json` (see [project-bootstrap.md](t3-skill/lead/references/project-bootstrap.md)). Then run the closed-loop CLI directly or let the `lead` coordinator run it for you:

```bash
# 1) Lint task sheet & check active worktree path conflicts before dispatch
python3 -B ~/lead-workflow/tools/task_lint.py --project "$PROJ" \
  --inflight-repo "$REPO" --inflight-base main "$TASK_MD"

# 2) Pin writer branch, freeze CONTRACT.md, run cheap checks, generate SHEET.md
python3 -B ~/lead-workflow/tools/gate.py --project "$PROJ" pin \
  --repo "$REPO" --ref feat/card-1 --base main \
  --dir "$GATE_DIR" --card CARD-1 --contract "$TASK_MD" --size 大

# 3) Ingest structured review findings and record coordinator dispositions
python3 -B ~/lead-workflow/tools/dispose.py ingest --dir "$GATE_DIR" --report "$REVIEW_REPORT"
python3 -B ~/lead-workflow/tools/dispose.py set --dir "$GATE_DIR" --id R0-F1 --verdict 确认

# 4) Verify branch didn't move and accept delivery
python3 -B ~/lead-workflow/tools/gate.py --project "$PROJ" accept \
  --dir "$GATE_DIR" --report "$WRITER_REPORT"
```

---

## Workflow Tiers

Choose the lightest tier that matches the risk of the task:

- **Tier 0 — Fast-Track (Skip Review)**: Pure docs/README/comments/typos/formatting, or obvious single-file fixes ≤ 15 logic lines (vetoed if touching locks/concurrency, persistence schemas, public API/CLI contracts, or security) — single fast worker runs targeted lint/tests, coordinator eyeballs the diff and accepts with zero review threads.
- **Tier 1 — Light**: 1–3 file small fixes or repos without a project layer — concise sheet (≤ 50 lines) → writer thread → optional lightweight `VERIFY` only if non-obvious.
- **Tier 2 — Standard Fast-Lane (Default)**: 80% of regular features, bugfixes, and PRs — concise sheet (≤ 80 lines) + `task_lint`/`inflight` → writer thread → `gate.py pin` + 1 cross-vendor review (reviewer runs inversion probe inline) → `dispose` / fix loop → `gate.py accept`.
- **Tier 3 — Full Isolation (High-Risk Only)**: Core concurrency/locks/timeouts, persistence formats, major architecture changes — Standard Fast-Lane + mandatory ownership design section + independent acceptance-test thread (must fail on base, pass on head) + diff-triggered reliability checklist.

---

## License

[MIT](LICENSE)
