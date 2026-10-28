## Pull Request Checklist

- [ ] PR title follows semantic convention: `feat(scope): description`, `fix(scope): description`, etc.
- [ ] PR body includes **`Closes #N`** reference (see **[Issue Gate](.github/workflows/issue-gate.yml)**)
- [ ] **All changed .t27 specs include `test {}`, `invariant {}`, or `bench {}` blocks** (LAW 5)
- [ ] **PR does not add more foreign lines than it deletes** (LAW 1: Only t27)
- [ ] **If adding new foreign code, label `owner-approved-foreign` is required** (AGENTS.md 'Only t27')
- [ ] Tests added/updated: `./scripts/tri test` passes locally
- [ ] Specs changed → seals refreshed: `./scripts/tri seal specs/path/to/module.t27 --save`
- [ ] Foreign-line budget not exceeded: at most 40 added lines per file, 80 per PR

## Description

<!-- Briefly describe what this PR does and why. Reference the issue it closes: `Closes #N` -->

## Changes

<!-- List the main files and directories changed, with .t27 spec paths -->

### .t27 Specs Changed

- `specs/.../module.t27` — description of change

### Generated Code Changed

- `gen/zig/...` — description of change
- `gen/c/...` — description of change
- `gen/verilog/...` — description of change

### Foreign Code Changed (if applicable)

- `tools/...` — description of change
- `bootstrap/...` — description of change
- `Dockerfile` — description of change
- `.github/workflows/...` — description of change

### Docs Changed

- `AGENTS.md` — description of change
- `OWNERS.md` — description of change
- `NOW.md` — description of change
- Other doc files...

## Testing

<!-- Exact commands to verify -->

```bash
# Run the full test suite
./scripts/tri test

# Validate conformance vectors
./scripts/tri validate-conformance

# Seal changed specs
./scripts/tri seal specs/path/to/changed_module.t27 --save

# Verify the Only t27 gate (automatic via CI)
```

## Documentation

<!-- Link to updated docs, e.g., OWNERS.md, SOUL.md, or architecture ADRs -->

> **Note:** All spec changes must be justified with a GitHub Issue reference (`Closes #N`).
> The "Only t27" gate (`specs/policy/own_language.t27`) will auto-check foreign code budgets.

---

**φ² + 1/φ² = 3 | TRINITY**
