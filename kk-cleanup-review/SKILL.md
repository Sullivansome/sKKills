---
name: kk-cleanup-review
description: Manually triggered cleanup review for AI slop and avoidable complexity. Use ONLY when the user explicitly invokes it (/kk-cleanup-review); never start it because a commit is about to happen. With no argument it reviews the current changes and fixes clear slop (stubs, swallowed errors, weakened tests, invented APIs, debug leftovers). With a feature, module or directory it audits that code (duplicated rules, dead code, data ownership, caller contracts, lifecycle, retries, gameplay authority) and reports without editing. Not for correctness-only bug hunts or security reviews.
disable-model-invocation: true
---

# Cleanup review

Runs only when the user invokes it:

- `/kk-cleanup-review` → **diff mode**: review the current changes and fix clear slop.
- `/kk-cleanup-review <feature, module or directory>` → **audit mode**: a deep,
  review-only pass over that code.

What to look for:
- [references/slop-catalog.md](references/slop-catalog.md): patterns generated code
  produces, each marked block or advisory. Read it in both modes.
- [references/module-audit.md](references/module-audit.md): structural checks
  (duplication, ownership, contracts, lifecycle, partial failure, gameplay paths). Audit
  mode applies them to the whole module; diff mode only to the changed code.

## Ground rules

- **Every finding cites `file:line` and a concrete cost.** Name the caller that breaks,
  the rule that must change in two places, or the failure a user would see. "Could be
  cleaner" is not a finding.
- **Verify before reporting.** For each candidate, read the definition and its callers.
  An "invented API" needs a failed grep or type check; "unused" needs a search that
  includes dynamic dispatch, reflection, serialization, string keys, editor/inspector
  wiring and other repositories you were told about. Drop what you cannot confirm, or
  label it `suspected` with what would confirm it.
- **Match the codebase, not your taste.** A pattern used consistently across the
  project is the convention. Flag drift from it, not the convention itself.
- **Prefer deletion.** The smallest fix usually removes code. Do not propose new
  abstractions, layers or dependencies to fix slop.
- **Leave incidental duplication alone** when sharing it would couple unrelated code.
- Skip generated, vendored and lock files, snapshots, migrations already applied, and
  assets. Say which paths you skipped.
- Run the project's existing lint, type check and fast tests when they are configured
  and quick. Do not install new tools. A tool result is evidence; your
  reading is a judgement. Report which was which.

## Diff mode

1. Get the change set: what the user named (a commit, branch or range), else the staged
   changes, else all uncommitted changes including untracked files. Start with `--stat`
   and say which set you are reviewing. If there are no changes, say so and stop.
   **Large changes.** Count reviewable lines with `--numstat`, excluding generated,
   vendored, lock and binary files. Above about 1,500 changed lines or 40 files, say so
   and suggest splitting the change by concern. If the user wants it reviewed whole, split
   the review by area (directory or concern), in parallel with subagents when available.
   Give each one this skill's catalogs, its file list and the change's purpose, then
   merge, de-duplicate and verify their findings yourself before fixing anything. Report
   which areas got the full review.
2. Read the whole diff, then read the surrounding code of each changed symbol: its
   definition, direct callers, and the existing helpers in the same module or a shared
   util that it might duplicate. Go further only to verify a finding.
3. Check the diff against every **block** and **advisory** item in the slop catalog.
   Also check that the diff does only what the change is for: unrelated reformatting,
   drive-by renames and stray files are findings.
4. Apply the structural checks in [references/module-audit.md](references/module-audit.md)
   to what the diff adds or changes, limited to the changed code and its direct callers.
   Typical catches: a business rule or contract string (event name, save
   key, route, error code) that now exists in a second place or no longer matches its
   reader; a subscription, timer, task or handle with no matching release; a write to
   state another component owns; a caller whose inputs, defaults or errors no longer
   match; a multi-step state change with no failure handling or a non-idempotent retry;
   a client-trusted gameplay value; per-frame lookups or allocations; a save format
   change without migration. Block when the diff introduces a concrete failure;
   otherwise report as advisory. Leave whole-module tracing, dead-code sweeps and
   pre-existing issues to audit mode; mention a pre-existing issue only when the diff
   makes it worse.
5. Fix **block** findings in the working tree when the fix does not change intended
   behaviour (delete the debug log, remove the narration comment, re-raise the swallowed
   error, restore the deleted assertion). When a fix would change behaviour or needs a
   decision (a stub that needs a real implementation, a test that may be wrong), ask the
   user. For changes that are already committed, report instead of editing.
6. Re-read the final diff and run the relevant tests. Do not stage or commit unless the
   user asked; if the reviewed changes were staged, say which files now have unstaged
   fixes.
7. In your reply, list what you fixed, what needs a decision, and the **advisory**
   findings you left, each with `file:line` and one line of reasoning. Keep it short;
   nothing found is a valid result.

## Audit mode

Review only: do not edit files. Follow [references/module-audit.md](references/module-audit.md).
Start at the feature's entry points, trace callers including automated paths (jobs,
schedulers, event handlers, editor tooling, tests that act as callers), and follow
dependencies only as far as needed to verify a finding. Apply the slop catalog to the
code in scope as well.

Return all actionable findings in scope, ordered by impact. For each: affected files and
callers, the maintenance cost or concrete failure scenario, the smallest fix, any
observable behaviour the fix would change, and confidence (`confirmed`, `suspected`, or
`measured` for performance). End with what was not reviewed and why. If nothing is
worth changing, say so.

When the user then asks to clean up, sequence the fixes as small commits, each behaviour
preserving unless stated, with tests around the affected behaviour before the change
when none exist.
