---
name: kk-cleanup-review
description: Review code for AI slop and avoidable complexity. Commit mode reviews the staged diff before every commit, fixes blocking slop (stubs, swallowed errors, weakened tests, invented APIs, debug leftovers, narration comments) and stamps the change set so the commit gate lets it through. Audit mode reviews a named feature or module for cleanup (duplicated rules, dead code, unclear data ownership, caller contract, lifecycle, retry and gameplay authority issues) and reports findings without editing. Use when a commit is blocked by the kk-cleanup-review gate, or when the user asks to check changes for slop, review before committing, or audit a module for cleanup. Not for correctness-only bug hunts or security reviews (use /code-review or /security-review), nor for applying a large refactor.
---

# Cleanup review

Two modes share one catalog. **Commit mode** runs on every commit (the gate below enforces
it) and is diff-scoped. **Audit mode** is a deep, review-only pass over a feature
or module. Pick audit mode only when the user names a feature, module or directory to clean
up; otherwise use commit mode.

What to look for:
- [references/slop-catalog.md](references/slop-catalog.md): patterns generated code
  produces, each marked block or advisory. Read it in both modes.
- [references/module-audit.md](references/module-audit.md): structural checks
  (duplication, ownership, contracts, lifecycle, partial failure, gameplay paths). Audit
  mode applies them to the whole module; commit mode only to the changed code.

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
  and quick. Do not install new tools in commit mode. A tool result is evidence; your
  reading is a judgement. Report which was which.

## Commit mode

1. Get the change set. When the gate blocked a commit, review the exact
   `git diff <base> <tree>` its message names: that is what the commit would contain,
   including for `git commit -a` and `git commit PATH...`. Otherwise use
   `git diff --cached`. Start with `--stat`. If nothing is staged that should be, stop and
   say so; do not stage files yourself unless the user asked for the commit to include
   them.
   **Large changes.** Count reviewable lines with `--numstat`, excluding generated,
   vendored, lock and binary files. Above about 1,500 changed lines or 40 files, say so
   and suggest splitting the commit by concern before reviewing. If the user keeps one
   commit, split the review by area (directory or concern) and review the areas in
   parallel with subagents when available. Give each one this skill's catalogs, its file
   list and the commit's purpose, then merge, de-duplicate and verify their findings
   yourself before fixing or stamping. Report which areas got the full review.
2. Read the whole diff, then read the surrounding code of each changed symbol: its
   definition, direct callers, and the existing helpers in the same module or a shared
   util that it might duplicate. Go further only to verify a finding.
3. Check the diff against every **block** and **advisory** item in the slop catalog.
   Also check that the diff does only what the commit is for: unrelated reformatting,
   drive-by renames and stray files are findings.
4. Apply the structural checks in [references/module-audit.md](references/module-audit.md)
   to what the diff adds or changes, limited to the changed code and its direct callers.
   Typical commit-time catches: a business rule or contract string (event name, save
   key, route, error code) that now exists in a second place or no longer matches its
   reader; a subscription, timer, task or handle with no matching release; a write to
   state another component owns; a caller whose inputs, defaults or errors no longer
   match; a multi-step state change with no failure handling or a non-idempotent retry;
   a client-trusted gameplay value; per-frame lookups or allocations; a save format
   change without migration. Block when the diff introduces a concrete failure;
   otherwise report as advisory. Leave whole-module tracing, dead-code sweeps and
   pre-existing issues to audit mode; mention a pre-existing issue only when the diff
   makes it worse.
5. Fix **block** findings in the staged change when the fix does not change intended
   behaviour (delete the debug log, remove the narration comment, re-raise the swallowed
   error, restore the deleted assertion). When a fix would change behaviour or needs a
   decision (a stub that needs a real implementation, a test that may be wrong), stop
   and ask the user; do not stamp.
6. Re-stage only the files you changed, re-read the final diff, then stamp it **as its
   own Bash command**: `python3 <this skill>/scripts/review_gate.py stamp -C <dir>
   --note "<findings>"`, with `--all` for `git commit -a` or `-- PATH...` for a path
   commit. The hook's message gives the exact command. The hook checks a whole command
   before any of it runs, so `stamp && git commit` in one command is always blocked.
   The note is the review record: what was reviewed (files or areas, and any not fully
   reviewed), block findings fixed, advisory findings left, or "no findings". Then retry
   the same commit as a separate command.
7. In your reply, list what you fixed and the **advisory** findings you left, each with
   `file:line` and one line of reasoning. Keep it short; nothing found is a valid result.

Never stamp a change set you have not reviewed. If the user explicitly says to skip the
review for this commit, stamp it and say in the reply that the review was skipped.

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
when none exist. Each of those commits goes through commit mode.

## Commit gate

`scripts/review_gate.py hook` is a Claude Code `PreToolUse` hook. It denies any Bash
`git commit` whose content has no matching stamp, and tells Claude to run this skill.
Content means HEAD plus the tree the commit would create: `git write-tree` of the index,
or of a temporary index for `-a`, `-i` and path commits, so it is fast even with large
binaries and any edit after stamping invalidates the stamp. It finds commits behind
`env`, `command`, `time`, `nice`, `timeout`, `xargs`, `bash -c`, `eval`, `git -C`,
`cd dir &&` and git aliases (including `!` shell aliases). It refuses `git commit -p`
and `--pathspec-from-file`, whose content it cannot know. It lets through commits with
nothing to commit and commits that conclude a merge, cherry-pick, revert or rebase.

When it cannot tell what would be committed, it blocks. **Stage in one Bash command and
commit in another**: `git add -A && git commit` is refused, as is any earlier step in the
same command that might change files or the index. Use literal directories and paths, not
`$VAR`, globs or pathspec magic. Redirects, pipes after the commit and heredoc messages
are fine.

Each stamp needs a findings note. Notes go to `<git-dir>/kk-cleanup-review/log.jsonl`
with the tree and file list; `review_gate.py log -C <dir>` shows them, and a commit's
`git log --format=%T` matches its entry. This is a record, not proof: the agent that
commits also reviews and stamps.

It only sees commits Claude runs as Bash commands. Commits typed in a terminal, or made
by scripts, make targets or other programs that Claude runs, are not gated. Edits made by
the repository's own pre-commit hooks happen after the check. Set
`KK_CLEANUP_REVIEW=off` in Claude Code's environment to disable it.

Install it in `~/.claude/settings.json` (all projects) or a project's
`.claude/settings.json`, with the absolute path of the installed skill:

```json
{
  "hooks": {
    "PreToolUse": [
      {
        "matcher": "Bash",
        "hooks": [
          {
            "type": "command",
            "command": "python3 /absolute/path/to/kk-cleanup-review/scripts/review_gate.py hook",
            "timeout": 30
          }
        ]
      }
    ]
  }
}
```

Don't add an `"if": "Bash(git *)"` filter. Wrapped forms such as `bash -c "git commit"`
may not match it, and then the script never runs. The script returns at once for
commands that don't mention git.
