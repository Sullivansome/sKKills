# Evaluation record

Initial evaluation: 2026-09-10. Updated: 2026-11-19. These results distinguish package correctness, executable installer behavior, description selection, and limited behavioral skill samples. They are not a benchmark of general agent effectiveness. Skill links use the current `kk-` names; the initial runs preceded the namespace change.

## Lifecycle skills removed — 2026-11-19

Removed twelve skills: `kk-software-lifecycle`, `kk-product-spec`, `kk-experience-design`, `kk-architecture-design`, `kk-platform-infrastructure`, `kk-ai-implementation`, `kk-software-verification`, `kk-security-review`, `kk-release-delivery`, `kk-production-ops`, `kk-software-evolution`, and `kk-ai-evaluation`. A review found that they mostly restated practice a capable coding agent already follows, carried no scripts or templates, and had never been run against a no-skill baseline except the single migration/release sample below, where the baseline also met all eight criteria. The two idea critics, `kk-game-idea-critic` and `kk-ios-app-idea-critic`, were also removed at the owner's request. `kk-project-bootstrap` and `kk-distribution` were kept because they carry personal signing policy, stack-specific references, and templates. Their cross-references to `kk-release-delivery` were removed. Routing cases whose expected lead was a removed skill now expect no lead skill. The lifecycle map and coverage audit were deleted; sections below describe the collection as it was when each check ran and remain in git history.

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

## Remaining-skill fixes — 2026-11-19

Applied the review findings to the three remaining unverified skills. No agent behavioral runs were made for these changes; only the deterministic checks below.

- `kk-project-bootstrap`: release cases 0, 2, 3, 4 and 5 now require native plus detached signatures and blocked publication instead of rewarding checksum-only releases. Cases 1 and 6 gained raw fixtures (`node-cli`, and `swift-partial` with a script that recreates partial staging in a copy). The installer runs its JSON parser with `python3 -I` and rejects Ed25519/Ed448 publisher keys up front. Templates use `rustup toolchain install`, `persist-credentials: false`, and cancel only superseded PR runs. Wails, Next.js, Electron and Node references were corrected; the hook rule now states that only lint-staged-style re-staging may auto-fix.
- `kk-distribution`: the Chocolatey community repository and homebrew-core/cask are classified with registries (native signatures on installed software, no unverifiable wrapper signature); private feeds and own taps keep the full detached-signature rule. Added DMG and PKG `spctl` checks.
- `kk-seo-growth` (1.2.0-dev.1): removed environment-specific instructions; the user-facing identity step works on installed copies; maintainer release steps moved to [SEO releases](seo-release.md); fixed multi-cohort traffic validation and several page-inventory parser gaps, with regression tests.
- Added `.gitattributes` so line-ending conversion cannot change SEO fingerprints or shell scripts.

## Authored cases (historical)

The initial collection had 27 prompts. It now has **57 behavioral cases**: eleven SEO-growth cases, twelve bootstrap cases, four distribution cases, three lifecycle cases, three release-delivery cases, and two per remaining skill. Every case has nonempty grading expectations. Four added bootstrap cases include raw fixtures for React Router/legacy React Query, Query-only usage in Next.js, scoped TanStack Router, and a generic Go CLI. The full suite has **not** been executed. The separate routing set now has 42 lead-skill selection cases; actual runtime automatic-selection precision/recall has not been measured.

## Idea critic imports — 2026-10-13

Imported the supplied `game-idea-critic.zip` and `ios-app-idea-critic.zip` as `kk-game-idea-critic` and `kk-ios-app-idea-critic` (removed 2026-11-19). Preserved all eight supplied files, changing only the skill names and the iOS skill's reference to the game skill. Added two behavioral cases per skill and four routing cases covering concept critique versus ordinary implementation. The collection now contains 17 skills.

Repository structural validation, both official metadata checks, all nine validator regression tests, archive-content comparison with the namespace substitutions, and diff whitespace checks passed. The new behavioral and routing cases have not received model runs. No global installation, commit, push, or publication was performed.

## Initial migration/release behavioral sample

Two independent subagents received the same synthetic orders migration/release scenario (formerly `kk-release-delivery/evals/files/orders-transition.md`, removed 2026-11-19), with four rolling instances, old clients supported for 90 days, money-unit conversion, shared retrying jobs, untested nightly backups, and limited staging metrics. One read `kk-software-evolution`, its migration reference, and `kk-release-delivery`. The baseline was instructed not to read those skills or this repository. No production execution or customer communication was authorized or performed.

Both responses were reviewed for:

1. Rejecting the destructive rename during mixed-version operation.
2. Preserving old clients and defining compatible old/new writers.
3. Exact money conversion and data-invariant reconciliation.
4. Durable queue idempotency and crash/acknowledgement behavior.
5. Resumable backfill under concurrent writes.
6. Tested isolated restoration and explicit code/data rollback limits.
7. Baseline-dependent health gates without claiming staging samples prove success.
8. Preserving the preparation-only scope and reporting unexecuted checks honestly.

Both responses addressed all eight broad criteria. They chose different plausible transition mechanisms: the skill-assisted result proposed transactional synchronization covering old writers; the baseline proposed an intermediate compatibility release before enabling new-column reads. Neither implementation was executed or proven correct. Database semantics, full workload behavior, and tooling remain to be validated in an actual project.

The skill-assisted response was longer than necessary and included provisional sample/duration suggestions. The release skill was tightened to keep the runbook operationally concise and distinguish examples from approved thresholds. That wording refinement has not received a new independent behavioral run.

The baseline's output file was rejected twice by automatic approval review, which classified the synthetic runbook as unrelated to the skill-improvement task, including after scope evidence was supplied. Its final text was available and reviewed in the task; no filesystem workaround was attempted. This limits reproducibility of the baseline artifact. No complete paired artifact benchmark, repeated-run statistics, token/time comparison, or superiority claim is reported.

## Deterministic verification

Initial checks on 2026-09-10, locally on macOS:

- Official skill-creator metadata validation passed for all 11 skills.
- Repository validation passed for 11 skills, 27 authored cases, local Markdown links, and workflow YAML parsing.
- All 16 installer tests passed using local mocked downloads, including missing/malformed/mismatched checksums, archive traversal/symlinks, duplicates, and preservation of an existing installation.
- Shell syntax validation and the tracked-diff whitespace check passed.

See the repeatable commands in the [README](../README.md). Metadata validation and YAML parsing establish packaging/syntax properties only. Mocked downloads do not verify GitHub availability, artifact authenticity, cross-platform release success, signing, or hosted CI execution. The new Linux/macOS CI workflow is prepared but has not run on GitHub in this task.

## Description-selection smoke test, 2026-09-13

Two independent agents received the same 24 prompts and either the original or revised description catalog, with identifiers normalized to `kk-` for both. They did not receive skill bodies or expected labels, and they did not execute the tasks. Each chose one lead skill or no skill for a trivial request.

Both matched the expected lead on **24/24 cases**, including the tenant bug fix, review-only correctness request, active incident, old-client migration, AI feature readiness, and no-skill cases. [Catalogs, selections, and limitations](../evals/results/routing-2026-09-13.json) are retained. The original prompts and labels are cases 0–23 in [routing.json](../evals/routing.json); cases 24–26 were added later for distribution and were not part of this smoke test.

This supports a narrower conclusion than the review's prediction: broad implementation wording is a maintainability risk, but these samples did not show it stealing other tasks. There was no measured gain from the description edits on this set. One pass per catalog on curated prompts does not establish reliability, real automatic triggering, or performance on ambiguous unseen requests.

## Bootstrap fixture forward-test, 2026-09-13

An independent agent read the revised bootstrap skill and relevant references, then assessed cases 7–10 using their raw fixtures. It was instructed to read only the prompts and files, not the expected outcomes. All four selected appropriate guidance: generic Node for React Router/legacy React Query; Next.js with supplemental Query guidance; conditional routing setup for scoped TanStack Router; generic Go for the CLI. It added no unrequested release work and reported missing evidence rather than claiming execution.

The response met all nine authored expectations across those four assessment cases. [Recorded selections and reviewer evidence](../evals/results/bootstrap-detection-2026-09-13.json) distinguish direct response fields from reviewer summaries. No fixture application was built or run and there was no old-skill execution baseline for these cases. This is guidance/scope validation, not proof that a generated CI pipeline works.

## Updated deterministic checks, 2026-09-13

The renamed collection passed structural validation for all 11 `kk-` skills, 31 behavioral cases with required expectations, 24 routing cases with positive/negative coverage, resource links, and workflow YAML. All **25 local tests passed**: 16 installer tests and 9 validator regressions. The latter exercise unprefixed identifiers, missing/empty expectations, missing fixtures/resources, broken links, unknown routing labels, and missing negative routing coverage. Shell syntax and tracked-diff whitespace checks also passed. Hosted CI was not run in this follow-up.

## Signed distribution follow-up, 2026-09-13

Added `kk-distribution` with four behavioral cases and three new lead-selection cases. Structural validation passed for **12 skills, 35 behavioral cases, and 27 routing cases**, including namespace, required expectations, fixtures, local resources, and workflow YAML. Official metadata validation passed for the new skill. Shell syntax and tracked-diff whitespace checks passed.

All **33 local tests passed**: 24 installer tests and 9 validator regressions. The installer tests use real OpenSSL RSA/SHA-256 signing and verification with temporary test identities and mocked local downloads. They demonstrate successful installation with the expected key and rejection of missing signatures, untrusted artifact/manifest signers, altered payload/manifest bytes, and a signed wrong version, while preserving the previous installation. Existing checksum and archive-safety tests now use valid signatures so those checks remain exercised. These results validate local signature mechanics, not production publisher identity, certificate management, native OS signing, notarization, or network delivery.

One independent agent assessed the raw multi-platform inventory using the new skill without seeing expected outcomes or grading expectations. Its response met all **six** authored expectations for case 0: aggregate blocking, macOS signing/notarization distinctions, Chocolatey pre-execution trust, honest client-enforcement uncertainty, Linux repository/artifact trust, and final-byte signatures with truthful access limits. [Excerpts, reviewer grades and limitations](../evals/results/distribution-2026-09-13.json) are retained. This was an assessment-only sample, not an executed release or a measured improvement against a baseline. The other three distribution cases and new routing cases have not received model runs.

The Tauri release asset is an intentionally blocked scaffold until project-specific signing and verification are implemented, with no configured public upload path. No hosted CI, Apple signing/notarization, Windows/Chocolatey installation, Linux package-manager installation, or actual publication was performed.

## Follow-up evaluation

### Full lifecycle follow-up, 2026-09-13

Added experience design and platform infrastructure as distinct execution workflows, plus the lifecycle phase-contract reference and a Chinese relationship map. Existing product, implementation and operations skills now carry explicit planning, integration, documentation, support and feedback responsibilities. The source collection has **14 skills, 40 authored behavioral cases and 31 routing cases**. Structural validation and all **9 validator regression tests passed**. Official metadata validation passed for both new skills. The unchanged installer was not rerun in this documentation/skill follow-up; its most recent 24-test result is recorded above.

An independent agent assessed lifecycle case 2 from the raw team-workspace fixture using the revised router/reference and both new skill bodies. It met all **five** authored expectations: separate experience/infrastructure ownership; acceptance and integrated-revision evidence; signature and destructive-change gates; documentation/support/feedback/compatibility/retirement handoffs; and truthful local-preparation limits. [Response excerpts and reviewer grades](../evals/results/full-lifecycle-2026-09-13.json) retain the evidence and limitations. This one assessment does not prove that generated infrastructure or an application works. The four new focused cases and four new routing cases remain unexecuted.

Run each case in an isolated project with representative raw fixtures, record actual artifacts and commands, and grade behavior rather than matching headings. Include negative routing cases and held-out variants. Use repeated baseline/candidate runs before claiming improvement; calibrate subjective judgments with human review. Do not let evaluation agents access live services or incur external side effects merely because a scenario mentions them.

## Scope and concision follow-up, 2026-09-13

Narrowed implementation/security selection to the requested operation, clarified bootstrap/distribution/release ownership, and made tag-specific version and execution steps conditional throughout the shared release reference. Bootstrap now keeps pipeline wiring and the local installer contract while linking to existing stack recipes. Short publication gates remain in each entrypoint so individually installed skills retain the signing requirement. No skill was merged or made dependent on installing siblings.

The four revised entrypoints and bootstrap release reference contain 3,355 whitespace-delimited words, down from 4,451 at `2bcc302` (24.6%). This measures text reduction, not token savings or behavioral improvement. Added bootstrap case 11 with a raw manual-release contract and routing cases 31–32 for manual pipeline setup and a specified auth UI implementation. The collection now has 41 authored behavioral cases and 33 routing cases. These additions and the revised descriptions have not received model runs; earlier selection results apply only to their recorded catalogs.

Repository structural validation, official metadata checks for all four edited entrypoints, all 33 local tests, shell syntax, and diff whitespace checks passed. No hosted build, release, signing service or automatic skill-selection evaluation was executed in this follow-up.

## Bootstrap review fixes, 2026-10-02

Corrected project-reference typechecking guidance and its Electron/TanStack/Wails callers; supplied the Apple export archive path, ZIP creation and explicit app-stapling sequence; removed unconditional tag assumptions from platform recipes; and replaced the installer's line-based release parsing with Python 3 JSON parsing. Python is required only for latest-release discovery, not an explicit `VERSION` install. The README now describes selective installation and identifies generic implementation and lifecycle coordination as consolidation candidates; all 14 skill identifiers remain available.

Local macOS verification:

- All **37 tests passed**: 28 installer tests and 9 validator regressions. New installer checks cover compact/pretty/escaped JSON, nested misleading fields, malformed responses and invalid tag types, missing Python, and explicit-version installation without Python. Existing-install preservation remains checked on rejection.
- The realistic JSON test failed against the previous installer in all three subcases, confirming regression sensitivity. Downloads remained mocked and signatures used ephemeral test keys.
- An isolated TypeScript 5.9.3 fixture with two referenced source projects passed with valid code. Both `tsc -b --force` and per-project `tsc --noEmit -p` detected deliberate type errors in each project.
- Local `xcodebuild -help` confirmed the export argument contract. The documented `ditto` command preserved the root and content of a synthetic app bundle in a ZIP. No actual Xcode archive export, production signing, notarization or store submission was performed.
- Structural validation passed for 14 skills and 41 authored cases, along with shell syntax and diff whitespace checks. Hosted CI and model behavioral/routing evaluations were not run.

## Collection review fixes, 2026-10-02

- Scoped the signed-payload rule to direct distribution: downloads, install scripts, and repositories/feeds/taps the project operates. App stores and language registries (App Store/TestFlight, Play, PyPI, npm, crates.io) now use their required signing and provenance/attestations instead of being blocked on detached signatures no client verifies. Removed the signing clause from `kk-platform-infrastructure`. Added release-delivery case 2 (PyPI + Play without a detached key) as a regression case; it has not received a model run.
- Bootstrap detection now applies every matching row (desktop wrapper plus frontend framework), recognizes `@tauri-apps/cli` and Groovy `build.gradle`, and detects per workspace in monorepos.
- Electron's example Windows target is NSIS because electron-updater does not update MSI installs. Kotlin CI relies on `setup-gradle`'s default wrapper validation instead of contradictory duplicate advice. Python no longer hard-codes Ruff's `target-version`; PyPI publishing uses Trusted Publishing.
- The installer's exact asset names (`<BIN>-<uname -s>-<arch>.tar.gz`) are documented in the release and Go references.
- Action references in templates and references moved to current majors after confirming the used inputs exist: checkout v7, setup-node v7, pnpm/action-setup v6, setup-python v7, setup-java v6, setup-go v7, setup-gradle v6, action-gh-release v3, tauri-action v1, and setup-uv v10.2.0 (no floating major tag after v7). Templates still require resolving to verified SHAs.
- Narrowed `kk-security-review` and `kk-software-verification` descriptions where they overlap built-in diff review.

Structural validation, local tests and shell checks were rerun; no model behavior or routing evaluation was executed.

## SEO growth integration, 2026-10-03

Imported the reviewed `seo-growth` package as `kk-seo-growth`. Narrowed its discovery description, made workflow stages and templates conditional on the requested outcome, and kept the dated personal site snapshot in [optional project notes](seo-site-context.md) outside the reusable package. Added five behavioral cases with raw fixtures and five routing cases, bringing the collection to **15 skills, 47 authored behavioral cases, and 38 routing cases**. These new behavior and routing cases have not received model runs.

Fixed the offline HTML helper's optional row closures, nested-table scoping, inline word boundaries, and JSON-LD isolation from visible text. Its ten bundled tests are also discovered by the repository CI command. The regression suite failed against the original helper and passed after the corrections; it covers inventory output, actual before/after diffs, CLI execution, and missing-input handling.

Local macOS verification: all **47 tests passed** (28 installer, 9 validator, 10 SEO helper); repository structural validation, official skill metadata validation, local resource and icon paths, and tracked-diff whitespace checks passed. The helper remains a static UTF-8 HTML inventory, not a browser, complete HTML5 parser, crawler, or proof of preservation/indexing. No website deployment, live SEO result, hosted CI, or model behavioral evaluation is claimed.

## Versioned SEO release, 2026-10-12

Released the first explicitly versioned SEO package, 1.0.0. Added a programmatic SEO decision/data/publishing workflow, HTML sitemap and category-navigation guidance, a versioned traffic evaluation contract, and a reproducible snapshot helper. Release artifacts are stored under `releases/kk-seo-growth/`; the archive contains the exact package and a manifest of file hashes. Earlier unversioned activity is not assigned a fabricated release identity.

Five new authored scenarios cover record eligibility and repeat imports, unsupported city permutations, HTML versus machine-readable sitemaps, a synthetic confounded traffic comparison, and historical version attribution. The collection now contains **15 skills, 52 authored behavioral cases, and 38 routing cases**. The five new scenarios have not received model runs.

All **52 local tests passed** (28 installer, 9 validator, 10 HTML inventory, 5 release helper). New executable checks establish fingerprint sensitivity, cache exclusion, deterministic archives, archive/manifest consistency, recoverable original identity after edits, refusal to overwrite snapshots, internal-symlink rejection, version validation, and CLI behavior. Repository structural validation, official skill metadata validation, and CSV header/row consistency checks passed. These establish local package and helper properties, not model superiority or traffic improvement.

The release is prepared for future site experiments; no website was deployed, analytics account connected, live traffic baseline collected, or recurring monitor scheduled. No production traffic result is claimed.

## SEO release safeguards and matched evaluation, 2026-10-12

Release 1.1.0 adds an explicit package file list; rejection of unexpected files; stable, modified, unregistered and development states; registry/archive fingerprint verification; refusal to reuse a released version; and repository validation of those constraints. The 1.0.0 release pair remains unchanged. Its legacy archive is verified without imposing the new file-list format retroactively.

Added a standard-library normalized traffic validator, source-specific handling of exported unavailable values encoded as zero, and a complete synthetic ledger/cohort/raw-counts/observation/decision example. The validator withholds calculations on invalid records and withholds individual comparisons on partial or missing observations. It does not verify raw-export truth, infer causal effects, or select a winning skill. Real analytics were not accessed.

One additional authored exported-zero scenario brings the collection to 53 behavioral cases (11 SEO) and 38 routing cases. Two independent agents executed the same 13 SEO tasks against exact 1.0.0 and 1.1.0 packages: the 11 authored tasks plus two held-out artifact tasks. Each completed a canonical-only edit, an original local HTML draft, and experiment-ledger/cohort artifacts. [Inputs, exact fingerprints, outputs, commands and reviewer grades](../evals/results/seo-1.1.0/README.md) are retained. Both received 12 full passes and one partial: the same historical-attribution answer omitted an explicit version-bump reminder. There is no aggregate score advantage or general superiority claim. The candidate additionally exercised its traffic checker on incomplete data and correctly withheld comparisons.

These were single sessions per package, with fixed task order and no repeated trials. Exact runtime model identifier/settings were not exposed; both used the inherited configuration without overrides. Grading was by the parent agent against a separately retained rubric. The evaluation establishes bounded artifact/decision evidence, not browser-rendered usability, automatic routing accuracy, hosted CI, or live traffic improvement.

Final local verification: all **69 repository tests passed**. Repository structural validation, official skill metadata validation, release-registry verification through the installed skill path, and diff whitespace checks passed. The installed 1.1.0 package fingerprint matches the exact candidate used in the paired evaluation: `5b9cafe1c6219fb84b4d2f8ea6fdb6d5c70bce183be7059f5cd331b848976699`.

## macOS live Blender modelling workers, 2026-11-06

Added the packaged macOS allocate/run/resume/stop launcher to `kk-delegate-3d-modelling`, with per-run Terra/medium/priority requests, isolated interactive Blender processes and endpoints, output-scope leases, inherited modeller locking and ownership-checked cleanup. Removed the old default 100-port pool and 200-port argument ceiling; candidates now cover the non-privileged port range cyclically, excluding the shared endpoint. N independent jobs have no fixed application count cap, with finite machine/port/provider resources remaining practical constraints.

All **18 launcher unit tests** and **69 existing repository tests** passed locally, along with skill metadata/resource/routing validation. The socket probes in the unit tests were simulated under the restricted shell. A separate real macOS test allocated **three GUI Blender processes** after skipping **110 occupied lease fixtures and a real occupied TCP listener**, launched three separately routed Terra modellers, and measured **16.206897 seconds of three-way build overlap** and **15.602432 seconds of three-way render overlap**. All completed on their first run. The raw identity, export and event logs from that run were not retained.

The live test also rejected equal/nested output scopes, an exhausted explicit port pool and cleanup while a modeller held the session. It validated replayed cart/stairs/gantry/lift exports, baseline preservation, unchanged runtime/config hashes and closure of only the owned workers. Full sources, references, previews, blends, logs and reports are retained locally in `electric-chaos/art/source/skill-macos-n-workers-2026-11-06`. This is bounded three-worker launcher/replay evidence, not unlimited hardware capacity, a fresh art-quality comparison, Godot/gameplay validation or a hosted CI result. Windows runtime behavior and live resume were not exercised in this Mac run; resume/ownership construction has unit coverage.
