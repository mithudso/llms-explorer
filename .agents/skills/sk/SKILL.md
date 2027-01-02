---
name: sk
description: >-
  Research topics, map concept families, deepen one concept, and compile full research suites using the connected MongoDB research library as the durable working store.
  TRIGGER: "$sk dr TOPIC", "$sk cfe SUBJECT", "$sk rabbithole CONCEPT", "$sk full-suite SUBJECT", "continue the SK research queue", "expand the SK frontier".
  SKIP: ordinary library lookup without research, repository-only code changes, an unrelated document rewrite, or a plain dr, cfe, rabbithole or full-suite request that names neither SK nor the Mongo research library (check the global skill's installed storage policy).
metadata:
  default_model: gpt-6.1-sol
  default_effort: medium
---

# SK research router

Use the connected `research_*` MCP tools. MongoDB holds the run, prompts, source
snapshots, claims, attempts, queues, checkpoints and generated artifacts. A client
needs no checkout, shared home directory or local research files. The global `dr`,
`cfe`, `rabbithole` and `full-suite` skills handle requests naming neither SK nor the Mongo
research library. Resolve the installed global skill and check its storage policy
before dispatch. It can use local files or MongoDB depending on the installation.

Parse the first word after `$sk` as the mode. Codex also exposes the plugin's
`dr`, `cfe`, `rabbithole` and `full-suite` skills through `/skills`; namespacing
in that picker is client supplied. Claude's plugin commands are `/sk:dr`,
`/sk:cfe`, `/sk:rabbithole` and `/sk:full-suite`. These are invocation surfaces
for the same protocol. Do not put a colon in a skill's base name.

Read [mongo-protocol.md](references/mongo-protocol.md) and
[evidence.md](references/evidence.md), then only the requested mode:

| Mode | Outcome | Instructions |
| --- | --- | --- |
| `dr` | Sourced research for one topic and any requested skill artifact | [dr.md](references/dr.md) |
| `cfe` | Five-neighborhood map, complete scored gap queue, and scoped research | [cfe.md](references/cfe.md) |
| `rabbithole` | Measured depth inside one concept | [rabbithole.md](references/rabbithole.md) |
| `full-suite` | Family research and requested artifact, export or index receipts | [full-suite.md](references/full-suite.md) |

`--continue-queue` resumes eligible rows from a frozen queue census;
`--expand-frontier` plans additional candidates. Read the corresponding sections
of `mongo-protocol.md`. Frontier planning starts paid research only with
`--research` or when it is already inside the authorized full-suite scope.

Accept `--resume RUN_ID`, `--dry-run`, `--depth quick|standard|saturate`,
`--threshold N`, `--max-rounds N`, `--max-passes N`, explicit `--max-concepts N`,
`--budget-minutes N`, `--budget-usd N` and, for `full-suite`, `--no-scout`, where
relevant. Preserve
saved options on resume unless the user changes them. A bare command needs a
subject or a resolvable run ID; ask for that missing input before creating a run.
A lookup, status request or `--dry-run` (`--dryRun`) uses stored evidence only.
Stop before scout requests, paid calls, leases, writes or bookkeeping.

Invoke the separate claim-validation agent after research is saved when a
veracity audit is wanted. See [claim validation](references/claim-validation.md).
The researcher proceeds independently.

On a successful finish, the run records an independent [frontier expansion](references/frontier-expansion.md) handoff.
