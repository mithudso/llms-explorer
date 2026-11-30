---
name: deep-optimizer
description: >-
  Route mixed-artifact optimization work to the matching deep-optimizer family member, or plan a resumable folder/session sweep. TRIGGER: "which optimizer fits these files", "run deep optimizer", "sweep this folder", "optimize everything changed this session". Covers whole applications, technical SEO, commands, code, prose, prompts, skills, agents, evals, SQL, MongoDB MQL, UI, graphics, llms files and trading strategies. SKIP: a single known artifact uses its specialist: code-deep-optimizer; writing-expert (references/document-critique.md); prompt-deep-optimizer; skill-optimizer; agent-deep-optimizer; deep-eval-optimizer; deep-query-optimizer; deep-mongodb-mql-query-optimizer; ui-deep-optimizer; design-deep-optimizer; llms-deep-optimizer; deep-strategy-optimizer. Whole-tree skill taxonomy uses skill-tree-architect.
origin: local
model: claude-opus-5-5
effort: high
version: "1.5.1"
updated: "2026-11-30"
category: meta
whenToUse:
  - "Which optimizer should review these mixed files?"
  - "Sweep this folder with the matching optimizers"
  - "Optimize all files changed in this session"
related_skills:
  - code-deep-optimizer
  - skill-optimizer
  - agent-deep-optimizer
  - deep-eval-optimizer
  - ui-deep-optimizer
metadata:
  version: "1.5.1"
  changelog_ref: references/CHANGELOG.md
delta: "Reconcile the site and maintained skill package for public distribution."
---

> **Output rules:** Skip preamble and recaps. When delivering fixes, output diffs/edits directly. Required structured outputs (convergence tables, findings tables) are not preamble; keep them.

# deep-optimizer — convergence-loop optimizer family ROUTER

The optimizer family uses domain-specific multi-pass audits, verifies changes, and loops to a supported exit.

**Check the write mode.** Most members can fix editable targets in place. `prompt-deep-optimizer` reports the rewrite and writes the target only under its opt-in `--write` flag — a production prompt is usually a string embedded in source, so an unrequested write lands in the middle of a code file. Check the Writes column before assuming a run changed anything on disk.

| Sub-hub | Domain | Alias | Writes | Key gates |
|---|---|---|---|---|
| `application-deep-optimizer` | Whole-product outcomes, capabilities, end-to-end journeys, simplification, operations and automation | `/application-deep-optimizer` | editable authorized targets; report-only otherwise | 240 methods in 30 domains; impact-grounded Medium+ implementation; current no-edit sweep, running acceptance and independent review |
| `command-deep-optimizer` (when installed) | Commands, pipelines, short sequences and individual application tasks | `/command-deep-optimizer` | recommendation and bounded verification | equivalent results and effects, evidence on the named target |
| `code-deep-optimizer` | Source files & repos (any language/framework) | `/cdo` | in place | build/lint/tests verify gate; 18 passes |
| `ddo` | Improve an editable spec, RFC, runbook or KB | `/ddo` | fixes in place by default | invokes document-critique, verifies edits and runs the convergence loop |
| `document-critique` | Findings-only prose review | load by skill ID | report only | one diagnostic pass set with grounded findings and edit proposals |
| `prompt-deep-optimizer` | Production prompts shipped in code | `/pdo` | **report only; `--write` opt-in** | 16 passes; injection guard; algorithm pick; `pdo_tools.py selfcheck` executed gate; evidence grading (EXECUTED/ISOLATED/SIMULATED) |
| `skill-optimizer` | `SKILL.md` files | `/sko` | in place | 16 passes A–P; Pass H trigger eval; hub sync |
| `agent-deep-optimizer` | Claude Code subagent definitions (`~/.claude/agents/*.md`, `.claude/agents/`, plugin agents read-only) | `/ado` | in place | 16 passes A–P; `ado_tools.py schema` deterministic gate; 10+10 delegation eval; optional `claude -p --agent` load check; registry `agent:<name>` verify |
| `deep-eval-optimizer` | Skill evaluation suites | `/deo` | in place | 12-pass evaluation audit and optional measured execution |
| `deep-query-optimizer` | SQL queries (Postgres/MySQL/SQLite/SQL Server) | `/dqo` | in place | EXPLAIN/EXPLAIN ANALYZE verify; index DDL |
| `design-deep-optimizer` | Graphic/brand & UI/UX screens | `/deso` | in place | 11-pass critique; WCAG verify; code-backed fixes |
| `ui-deep-optimizer` | Existing interface visual design, workflows and interaction | `/ui-deep-optimizer` | editable targets; report-only otherwise | 70 methods; immediate Medium+ repairs per pass; fresh rendering and complete no-edit sweep |
| `seo-deep-optimizer` | Organic search eligibility, discovery, presentation, content and measurement | `/seo-deep-optimizer` | editable authorized targets; report-only otherwise | One method per pass, immediate Medium+ repairs, current no-edit sweep and independent evidence |
| `deep-strategy-optimizer` | Trading strategies, indicators, their cards & backtests | `/dso` | in place | 310 passes, one per evaluation method, in 10 families (adds optimization levers); strategy/indicator applicability filter; project test + figure-verification gate; opt-in held-out promotion |
| `llms-deep-optimizer` | `llms.txt` / `llms-full.txt` / `llms-facts.txt` / family indexes; topical llms files from fact pools | `/ldo` | in place | 16 passes P0–P15; `llms_lint.py` deterministic gate; FTS5 keyword + vector + agent-usability probes |

## Routing

Identify the artifact type and route. Record the selected member's release; use its actual pass catalog for coverage counts.

- **Whole application as a product** ("what should this app add/remove", end-to-end value, capability gaps, operating process or automation) → `application-deep-optimizer`. This takes precedence over code/UI routing when the user requests holistic application improvement. Narrow code, repo setup and interface requests retain their specialists.
- **Site organic search** (technical SEO, discovery, search presentation, content and measurement) → `seo-deep-optimizer`. Route an across-site HTML/CMS/configuration audit here when the explicit goal is search. Keep whole-site scope intact instead of dispatching each file independently.
- **One command, pipeline, short sequence or specific application operation** → `command-deep-optimizer` when installed. Use the domain specialist for diagnosis and `ui-deep-optimizer` for changes to controls or user journeys.
- **Code (`.js`, `.ts`, `.py`, `.go`, `.rs`, `.java`, any source file or repo)** → `code-deep-optimizer`
- **Prose document (spec, RFC, README, runbook, KB article, weekly update)** → ddo for repairs or convergence. For an explicit findings-only review, invoke `document-critique` directly.
- **Production prompt (system prompt, agent instruction block, tool template in codebase)** → `prompt-deep-optimizer`
- **Skill file (`SKILL.md`, Claude Code skill)** → `skill-optimizer`
- **Subagent definition (`~/.claude/agents/<name>.md`, `.claude/agents/<name>.md`, an `--agents` JSON entry; "my agent never gets picked", "least-privilege tools for this agent")** → `agent-deep-optimizer`. The body is a system prompt, but the artifact is the whole file (frontmatter grant, precedence, routing, final-report contract); `prompt-deep-optimizer` gets only a bounded sub-dispatch over the body.
- **Skill evaluation suite** → `deep-eval-optimizer`
- **SQL query** → `deep-query-optimizer`
- **llms file (`llms.txt`, `llms-full.txt`, `llms-small.txt`, `llms-facts.txt`, a `<stem>.llms/` export dir, a family index) or "build an llms file for <topic>"** → `llms-deep-optimizer`. Route here for links/descriptions/facts/serving of the file itself; a `SKILL.md` about a site still goes to `skill-optimizer`. *Building* a concept pack (everything about X across docsets) is `llms-concept-abstractor` (`/lca`), which hands the result here with `--ldo`.
- **MongoDB MQL / aggregation pipeline** → `deep-mongodb-mql-query-optimizer`
- **Existing UI/UX interface, workflow, screen, or HTML/CSS** → `ui-deep-optimizer`. Graphic/brand assets and asset-only visual critiques → `design-deep-optimizer`.
- **Trading strategy, indicator or scorecard, strategy card, or the backtest/research that measured it** → misc-catch-all (references/deep-strategy-optimizer.md). Route here for "is this number real" or "is this signal real" (lookahead, cost path, overfitting, evidence floor, hit rate vs base rate); route to `code-deep-optimizer` for the same file's code health. Educational market questions go to `trading-and-investing`, not here.

## Sweep mode: `--sweep <folder|session>`

For "run X on every file in this folder" and "run the optimizers on everything created this
session". The router enumerates, routes each file to its member, and keeps a resumable ledger;
the members still own their own loops. Engine: `scripts/sweep.py` (stdlib; `--help` for usage).

1. **Plan.** Resolve the packaged `scripts/sweep.py` from the installed or release-pinned skill. For a folder, run `python3 <helper> plan --folder <DIR>`. For a Git session run `python3 <helper> plan --session` inside its checkout. Session scope includes the dirty tree and branch commits; `--base REF` or `--since TIME` sets the commit scope. Record the printed ledger path for every subsequent command. A folder uses `<DIR>/.sweep/ledger.json`, a session uses `<git root>/.sweep/session.json`. Show the counts, including skipped files and their reasons. Use `--map .ext=member` for an explicit route override, or `--prose findings` for findings-only prose while keeping specialized Markdown routes.
2. **Dispatch.** Run `python3 <helper> next --ledger <LEDGER> --n 4`. Each claim includes its relative path, member, invocation and claim ID. Resolve paths against the ledger's root. Dispatch the claimed members within the caller's concurrency and delegation limits. Batch code rows into one scoped code review when they share a repository. Serialize ledger commands; only the member work runs concurrently.
3. **Record.** For a completed member run, record the SHA-1 git blob hash of the final bytes when its gates pass (`git hash-object -- <absolute-file>`). Run `python3 <helper> done --ledger <LEDGER> <path> --claim <CLAIM> --status done --verified-sha <RESULT_SHA> --findings N --note "<member status>"`. A content mismatch leaves the row open. Record blocked or incomplete work with `--status failed` and its outstanding gate in `--note`.
4. **Resume.** Run `python3 <helper> status --ledger <LEDGER>`. After confirming that prior workers have stopped, `reset --ledger <LEDGER>` releases interrupted claims. Re-run `plan` with the original scope, mapping and prose mode. Completed rows survive when both the verified result hash and route still match. Changed contents or a new route require another review. A failed row stays visible until an explicit `retry --ledger <LEDGER> <path>`; acquire a fresh claim with `next` before dispatch. Report its original failure first.
5. **Report.** Give final status counts, open paths and each member's outcome. The member owns its convergence loop. An ambiguous implicit ledger requires an explicit folder, session or ledger selector.

Routing in the plan: `SKILL.md` -> `/sko`; `agents/*.md` -> `/ado`; `*.sql` -> `/dqo`; `llms*.txt`
or `*.llms/` -> `/ldo`; `prompts/` or `*.prompt*` -> `/pdo`; `strategy_cards/*.md` -> `/dso`;
`evals/evals.json` -> `/deo`; images -> `/deso`; `.html`, `.css` -> `/ui-deep-optimizer`; source code -> `/cdo`; other
prose (`.md`, `.txt`, `.rst`, `.docx`, `.pdf`) -> `/ddo`.

## Cross-hub map

| Hub | Owns |
|---|---|
| `deep-optimizer` | This router — all optimizer siblings |
| `mongodb-expert` | `deep-mongodb-mql-query-optimizer` (MQL/aggregation optimizer) |
| `software-engineering-patterns` | `/code-review` (one-shot diff review, not a convergence loop) |
| `skill-tree-architect` | Whole-tree taxonomy rebalance (not a per-artifact optimizer) |
| `agent-asset-parity-auditor` (agent) | Roster-wide missing / ignored / stale-copy agent audit (not a per-artifact optimizer) |
