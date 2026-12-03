# Slop catalog

Patterns that generated code produces more often than careful human code. **Block** items
are fixed (or escalated) before a commit; **advisory** items are reported and left. Each
item says what to check so a finding can be confirmed, not guessed.

## Block

### Fake completeness
- Stubs presented as finished: `TODO: implement`, `pass`, `return None`/`[]`/`{}`,
  `throw new Error("not implemented")`, hardcoded or mock data returned from production
  code, placeholder URLs, keys or IDs. Confirm a production caller reaches it.
- Special cases that exist to make a test or demo pass: branches on a test's literal
  input, `if (process.env.NODE_ENV === 'test')` in product code, sleeps that hide races.
- Invented APIs: imports, methods, config keys, CLI flags or endpoints that do not exist
  in the installed version. Confirm by grep, type check, or the dependency's source or
  docs for the locked version.

### Hidden failure
- Swallowed errors: empty `catch`/`except`, `except Exception: pass`, `catch (e) {
  console.log(e) }` followed by normal flow, `.catch(() => {})`, `_ = err`, `try?` with
  the result ignored, unawaited promises or tasks whose failure nobody observes.
- Fallbacks that mask a broken invariant: `?? defaultValue`, `or {}`, `getOrDefault`
  where a missing value means corrupt state or a caller bug, silently clamping or
  coercing bad input. Keep fallbacks only where absence is a legitimate, documented case.
- Error messages that lose the cause (re-wrapping without the original), or return codes
  and `Result` values that callers drop.

### Tests that stopped testing
- Assertions deleted, loosened (`toBeTruthy` for an exact value, wider tolerance,
  snapshot regenerated without reading it), or expected values changed to match new
  output without a stated reason.
- Tests skipped, marked flaky, or excluded from the runner in the diff.
- Tests that only exercise mocks: the unit under test is mocked, or every collaborator
  that holds the behaviour is mocked and the assertion checks the mock was called.
- New behaviour with no test when the module has tests for comparable behaviour.

### Leftovers
- Debug output: `print`, `console.log`, `Debug.Log`, `dbg!`, `fmt.Println` added for
  investigation; temporary files, scratch scripts, `.orig`/`.bak`, notebooks.
- Commented-out code. Git keeps history.
- Secrets, tokens, personal paths (`/Users/<name>/`), local hostnames or ports in
  committed code or config.

### Type and lint escape hatches added without a reason
- `any`, `as unknown as T`, `!` non-null assertions, `# type: ignore`, `@ts-ignore`,
  `// eslint-disable`, `#[allow(...)]`, `@SuppressWarnings`, `unsafe`, `unwrap()` on
  input that can fail. Block when it hides a real type mismatch; advisory when the
  reason is real but unstated (ask for the one-line reason comment).

## Advisory

### Comments and docs
- Narration: comments that restate the next line (`// increment counter`), walk through
  steps (`// Step 1: ...`, `// Now we ...`), or address the reader (`// Here we
  ensure...`).
- Change-log comments: `// Updated to fix bug`, `// New implementation`, `// Changed from
  X`, `// Added for issue`. History belongs in the commit message.
- Docstrings that repeat the signature, on private trivial functions, or that are longer
  than the function. Keep comments that explain *why*, constraints, or non-obvious
  invariants.
- Emoji or marketing tone in logs, errors, comments or docs.

### Unneeded structure
- Abstractions with one implementation and no second caller in sight: interfaces,
  factories, strategy/registry/manager classes, generic type parameters used once.
- Wrappers that only forward (`getUser(id) { return this.repo.getUser(id) }`), and
  re-export or barrel files added for one import.
- Options, flags, config keys and parameters that no caller sets, or that every caller
  sets to the same value.
- Defensive checks for states the types or the caller already rule out (null checks on
  non-nullable values, `isinstance` on typed parameters, re-validating validated data).
- Backward-compatibility shims, deprecated aliases and version branches for code that
  has never been released or has no old callers.
- New dependencies for a few lines of code, or a second library for something the
  project already has one for.

### Duplication and drift
- Re-implemented helpers: the project already has a function, hook, util, constant or
  component that does this. Search by behaviour, not only by name.
- Parallel versions: `foo2`, `fooNew`, `foo_v2`, `fooFixed`, `utils/helpers2.ts`, a
  second config loader or HTTP client. One should replace the other.
- The same literal key, identifier, event name, route, error code or magic number
  written in several places that must stay equal; name it once.
- Naming, error-handling, logging and file-layout styles that differ from neighbouring
  code.

### Noise
- Logging at every step, or at a level that floods production logs.
- Unused imports, variables, parameters, private functions and exports introduced by the
  diff (block when the linter would fail CI).
- Unrelated changes: reformatting, reordering, renames or "while I was here" fixes
  outside the commit's purpose. Split them into their own commit.
- Over-long functions created by inlining several concerns; flag only when a reader must
  hold more than one concern at a time to change it.
