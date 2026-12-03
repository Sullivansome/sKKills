# Module audit

Review a feature or module for avoidable complexity that makes changes harder. Review
only. The slop catalog applies too; this file adds the structural checks that need the
whole module rather than one diff.

## Before reading code

- Fix the scope: the entry points (public API, routes, commands, scenes, jobs, event
  handlers) and the directories in and out of scope. Ask if the user's scope is unclear.
- Run whatever the project already has for lint, type check, tests and coverage, and any
  configured dead-code or duplication tool (for example knip, ts-prune, vulture,
  `cargo udeps`, staticcheck, jscpd). Their output is a starting list, not findings;
  verify each hit. Do not add tools to the project.
- Note which parts have tests. A cleanup proposal for untested behaviour must say so.

## Trace

Start at the entry points and trace callers, including automated ones: schedulers,
queues, webhooks, CLI scripts, migrations, editor or build tooling, other services, and
tests that call internal APIs. Follow dependencies only as far as needed to verify a
finding.

## Checks

- **Duplicated business rules** that must change together (validation, pricing, damage,
  permissions, limits). Name every copy.
- **Parallel implementations** that an existing function or pattern could replace.
- **Repeated contract strings**: protocol keys, event names, IDs, routes, storage keys,
  error codes that must stay equal across files or across client and server.
- **Removable wrappers and abstractions** that make the flow harder to follow.
- **Dead code**: unreachable branches, unused exports, endpoints, flags, config, settings
  and assets no longer referenced. Check dynamic references (reflection, string lookups,
  serialized fields, editor wiring) before calling anything dead.
- **Data ownership**: the source of truth, who reads and writes it, and where competing
  writes, caches or stale derived state can disagree.
- **Caller contract mismatches**: inputs, defaults, nullability, units, errors, side
  effects, and support for older data or older clients, across direct and automated
  callers.
- **Error handling policy**: where errors are swallowed, logged and ignored, converted
  to defaults, or retried without limit; whether the module handles the same failure
  differently in different places.
- **Event boundaries and lifecycle**: publishers that depend on specific subscribers;
  subscribers that outlive their owner or register twice; timers, coroutines, async
  tasks, file handles and connections without cancellation or disposal; required
  business steps without explicit ordering and failure handling.
- **Partial failure and retry**: for operations that change state in several steps,
  what a failure leaves behind and what a retry does (duplicates, double charges, half
  migrated records). Check idempotency keys and transactions.
- **Concurrency**: shared mutable state without ownership, check-then-act races, missing
  awaits, work started but never joined.
- **Configuration**: magic numbers and thresholds that belong in config, config that no
  environment overrides, environment-specific branches in code.
- **Tests**: tests coupled to implementation detail that would block the proposed fix;
  missing tests around behaviour the fix would touch.

## Gameplay paths

Where applicable:
- **Authority**: which side owns each piece of state; how client prediction and
  reconciliation interact with authoritative state; client-trusted values (damage,
  position, currency, cooldowns) that the server should own.
- **State transitions and cleanup** across scene loads, reconnects, respawns, pause and
  pooled-object reuse (fields not reset on return to pool, handlers still attached).
- **Hot paths**: per-frame, per-tick, per-physics-step or high-volume work. Flag
  repeated lookups (`Find*`, `GetComponent`, queries, string-keyed lookups),
  allocations (closures, LINQ, boxing, string formatting) and redundant work where call
  frequency makes the cost relevant. Mark each as `suspected` or `measured` and say
  how to measure it (profiler marker, frame-time capture).
- **Determinism and time**: frame-rate-dependent logic, unscaled vs scaled time, random
  sources that must be seeded for replay or lockstep.
- **Save data**: format changes without versioning or migration for existing saves.

## Report

For each actionable finding: affected files and callers, the maintenance cost or the
concrete failure scenario, the smallest fix, any observable behaviour the fix changes,
and confidence (`confirmed`, `suspected`, `measured`). Order by impact. Leave incidental
duplication alone when sharing it would couple unrelated code. End with what was not
reviewed. If nothing is worth changing, say so.
