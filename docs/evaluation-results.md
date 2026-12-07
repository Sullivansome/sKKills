# Evaluation record

Updated: 2026-12-07. These results separate structural checks from observed skill behavior. They are not a benchmark of general agent effectiveness. Records for removed skills are in git history up to `ac023df`.

## Bootstrap, distribution and SEO skills removed — 2026-12-07

Removed `kk-project-bootstrap`, `kk-distribution` and `kk-seo-growth` at the owner's request, with their tests, release archives and recorded results. A review found that none was installed or had a recorded Skill call in the saved Claude Code transcripts. Several bootstrap recipes were wrong or stale, distribution was mostly policy with few runnable signing commands, and the SEO skill's only matched test was against its own previous version, which tied. Routing cases that involved only removed skills were dropped; the remaining cases keep their ids. To restore one: `git checkout ac023df -- kk-distribution`.

## kk-cleanup-review: manual only, 2026-12-07

At the owner's request the commit gate hook, its script and its tests were removed. The skill runs only when the user types `/kk-cleanup-review` (`disable-model-invocation: true`). Predicting a commit's content by parsing shell commands had grown to about 600 lines and still had gaps. Commit mode became diff mode, which does not stage, stamp or commit. The evals and routing cases 53–55 were updated; none have model runs. The two entries below describe the removed gate.

## kk-cleanup-review: gate fixes from first use, 2026-12-04

Feedback from someone who used the skill found six gaps, all addressed. Path commits (`git commit -m msg file`) were checked against the staged diff. The gate now identifies a commit by HEAD plus the tree it would create (`git write-tree`, with a temporary index for `-a`, `-i` and path commits), which also fixes slow hashing of large binaries: 0.17 s for a staged 200 MB file. Commits behind `env`, `command`, `time`, `nice`, `timeout`, `xargs`, `bash -c`, `eval` and git aliases were missed, and so may have been the hook's `"if": "Bash(git *)"` filter, which the install snippet no longer uses. A stamp and commit in one command now get a specific message. Commit mode has a large-change rule (split the commit, or split the review by area), and eval case 4 covers it. Each stamp needs a findings note, logged with the tree and file list in the git directory. Reviewing this change before committing found more gaps: `git add -A && git commit` passed whenever nothing was staged beforehand, `$VAR` directories and `if`/`{ }` forms were missed, and redirects and heredoc text were misread. The gate now uses its own shell lexer and blocks when it cannot tell what would be committed. `tests/test_review_gate.py` has 18 tests, including one that checks the logged tree matches the real commit. No model runs.

## kk-cleanup-review — 2026-12-03

New skill with two modes: a diff-scoped commit review against a slop catalog, and a review-only module audit adapted from the owner's cleanup prompt. Its distinguishing piece is `scripts/review_gate.py`, a Claude Code `PreToolUse` hook that denies `git commit` until the exact staged change set (or `git diff HEAD` for `-a`) has been stamped as reviewed; `tests/test_review_gate.py` covers command parsing and the gate against real temporary repositories. Because the 2026-11-19 removal found review skills restating default behaviour, the catalog lists only checks with a verification step and the evals include a clean diff that must produce no findings. The four behavioral cases (case 3 covers structural checks in commit mode) and routing cases 53–58 have no model runs, and there is no baseline comparison yet against `/code-review` or `/simplify`.

## kk-3d-modelling: Tripo only, 2026-12-01

At the owner's request the skill now triggers only on explicit Tripo requests. Tripo generates the base model (phase 02) and Blender does cleanup, UVs, materials, rig and export. The behavioral cases ask for Tripo, and case 5 is a negative case for a request that doesn't mention it. Routing cases 44, 45 and 47 (no Tripo) now expect this skill not to lead. Cases 42 and 46 mention Tripo, and cases 51 and 52 were added. None of these have model runs.

## kk-3d-modelling — 2026-11-25

New skill for modelling one asset at a time in live Blender through `mcp-for-blender` 2.2.4 (tool names taken from its `tools/list`). `scripts/inspect_glb.py` was checked against a real Blender 5.2 export and has regression tests in `tests/test_inspect_glb.py`. The five behavioral cases have not been run. The previous Codex parallel-worker skill is in `archive/`.

## Lifecycle skills removed — 2026-11-19

Removed twelve lifecycle skills that mostly restated practice a capable coding agent already follows, carried no scripts or templates, and had no no-skill baseline except one sample, where the baseline also met all eight criteria. The idea critics `kk-game-idea-critic` and `kk-ios-app-idea-critic` were removed at the owner's request.

## macOS live Blender modelling workers, 2026-11-06

Added the packaged macOS allocate/run/resume/stop launcher to `kk-delegate-3d-modelling`, with per-run Terra/medium/priority requests, isolated interactive Blender processes and endpoints, output-scope leases, inherited modeller locking and ownership-checked cleanup. Removed the old default 100-port pool and 200-port argument ceiling; candidates now cover the non-privileged port range cyclically, excluding the shared endpoint. N independent jobs have no fixed application count cap, with finite machine/port/provider resources remaining practical constraints.

All **18 launcher unit tests** and **69 existing repository tests** passed locally, along with skill metadata/resource/routing validation. The socket probes in the unit tests were simulated under the restricted shell. A separate real macOS test allocated **three GUI Blender processes** after skipping **110 occupied lease fixtures and a real occupied TCP listener**, launched three separately routed Terra modellers, and measured **16.206897 seconds of three-way build overlap** and **15.602432 seconds of three-way render overlap**. All completed on their first run. The raw identity, export and event logs from that run were not retained.

The live test also rejected equal/nested output scopes, an exhausted explicit port pool and cleanup while a modeller held the session. It validated replayed cart/stairs/gantry/lift exports, baseline preservation, unchanged runtime/config hashes and closure of only the owned workers. Full sources, references, previews, blends, logs and reports are retained locally in `electric-chaos/art/source/skill-macos-n-workers-2026-11-06`. This is bounded three-worker launcher/replay evidence, not unlimited hardware capacity, a fresh art-quality comparison, Godot/gameplay validation or a hosted CI result. Windows runtime behavior and live resume were not exercised in this Mac run; resume/ownership construction has unit coverage.
