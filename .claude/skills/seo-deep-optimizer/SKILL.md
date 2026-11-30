---
name: seo-deep-optimizer
description: >-
  Audit and improve a website's organic search performance with one evidence-based pass
  per SEO evaluation method. Repair confirmed Medium-or-higher findings in authorized
  source, verify each repair, and repeat to scoped convergence.
  TRIGGER: "run the deep SEO optimizer", "audit and fix this site's SEO", organic search
  discoverability, measurement or release regressions across a site.
  SKIP: an explanation, a single property diagnosis, paid search, or a standalone visual review.
metadata:
  version: "1.0.1"
  delta: "Reconcile the site and maintained skill package for public distribution."
  updated: "2026-11-30"
  effort: high
  related_skills: deep-optimizer, ui-deep-optimizer, code-deep-optimizer, generative-engine-optimization
---

# Deep SEO Optimizer

Improve organic search eligibility, discovery, presentation, measurement and
landing-page usefulness for the site and platforms in scope. Judge defects
against owner intent, readable policy and observed evidence.

Use `$seo-deep-optimizer <site URL or source path>` with optional `--read-only`,
`--scope=<hosts, templates, markets or search surfaces>`, `--max-iter=N`
(default 5 complete sweeps), `--budget-minutes=N` (optional), or
`--resume=<ledger>`. These options guide the agent workflow. The bundled Python
tool reads the catalog and verifies ledgers. It performs no website edits.

Read [the run contract](references/run-contract.md). Load the applicable
families from [the method catalog](references/methods.json). Use
`python3 scripts/seo_check.py catalog --family C` for a bounded family,
or omit `--family` for the full inventory. The catalog has one distinct pass
per method, each with a Medium trigger, owned repair, acceptance test and
primary-source links. Each named field and engine method needs its own evidence.

## Establish scope and evidence

Find the authoritative site source, expected search policy, checked environment,
approved hosts and a representative URL census. Record intended indexable,
alternate, excluded, retired and private examples, including relevant templates,
markets and devices. Derive the plan from actual routes and capabilities. Every
catalog entry gets a row. Core checks run in every scope. Use `N_A` for an
optional feature verified absent, and `OUT_OF_SCOPE` for an explicit exclusion
frozen before repairs. Use `UNAVAILABLE` or `PARTIAL` for missing prerequisites.

Apply fixes by default when the request establishes authority to edit the source.
Use one diagnostic sweep for a public URL without an editable source or an
explicit read-only audit. Perform independent work when evidence is unavailable
for other passes. Distinguish raw HTML, rendered DOM, deployment response,
search-engine index state, field measurements and business outcomes.

## Run each pass and repair in place

1. For each applicable method, read its current evidence and identify exact
   affected URLs or cohorts. Record sample bounds, source/config locator,
   observed behavior, acceptance test and severity. Deduplicate root causes by
   stable finding ID and retain all affected method IDs.
2. Fix every corroborated Critical, High or Medium finding as it is encountered
   in an editable scope. Snapshot relevant source and record the original
   reproduction before mutation. Edit the authoritative template, configuration,
   content, data or measurement source that owns the problem.
3. Rerun the same test against the revised source and rendered or served output
   as applicable. Check an affected case and a protected negative control.
   Keep a fix open when verification fails. Invalidate dependent passes after
   every accepted change. Retain fixed, blocked and Low/Nit rows in the ledger.
4. Repeat the passes after edits until a full no-edit sweep covers the frozen scope
   at one current fingerprint, with zero open Critical/High/Medium findings.
   Obtain a fresh independent re-audit before reporting `CLEAN`. A corroborated
   new finding goes back into the loop within the sweep budget.

## Report the observed result

Use the shared optimizer severity ladder and the stopping rules in
[the run contract](references/run-contract.md). Give one row per evaluation,
the current evidence and source identity, fixes and verification, residual
findings, search/field follow-up and the precise stopping reason. Report the
coverage you actually observed. Search eligibility, search appearance, traffic
and conversion outcomes each require their own evidence.
