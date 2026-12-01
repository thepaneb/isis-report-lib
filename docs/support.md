# Support and deprecation policy

This policy applies from **1.0.0**. It covers the Python API, CLI flags, the
payload schema and options, bundled templates and optional extras.

## Supported releases

- The **last two minor releases** are supported with bug and security fixes.
  For example, while 1.2 is current, 1.2 and 1.1 are supported; 1.0 is not.
- Patch releases are cut for the current minor. A supported older minor
  receives a security backport when one is practical.
- **Python 3.11+** is supported. Dropping a Python version is announced at
  least one minor ahead in the release notes and `CHANGELOG.md`.
- Pre-1.0 releases (0.x) are not covered by this policy.

## Deprecation window

Public API, CLI flags, payload keys/options, template contracts and extras are
deprecated for **at least one minor release** before removal:

1. The deprecated surface keeps working and emits a warning (see below).
2. A later minor may remove it; removal is listed under `### Removed` in the
   CHANGELOG and in the release notes.
3. A replacement or migration path is documented when one exists.

**Security exception:** a vulnerable or unsafe surface may be removed or
changed immediately, with the rationale in the release notes and a `Security`
entry in the CHANGELOG. A known vulnerability is not kept for a deprecation
window.

## How deprecations are announced

| Surface | Warning |
|---|---|
| Python API | `DeprecationWarning` via `warnings.warn(..., stacklevel=2)`, naming the current version and the removal target |
| CLI | A line on `stderr` (exit code unchanged) and a note in `--help` |
| Payload keys/options | Validation warning naming the key/path without echoing values; docs and CHANGELOG |
| Templates | Docs/CHANGELOG note and, where practical, a Jinja warning |
| Extras/dependencies | Release notes and CHANGELOG; pip cannot warn at runtime |

Use an actionable message, for example:

```text
X is deprecated since 1.2 and will be removed in 1.4; use Y instead.
```

## Adding a deprecation

1. Warn at the public boundary (API, CLI or validation), not deep in the
   pipeline; include the current version and the removal target.
2. Add a `### Deprecated` entry to
   [`CHANGELOG.md`](https://github.com/thepaneb/isis-report-lib/blob/main/CHANGELOG.md)
   under `[Unreleased]`.
3. Update the docs and include a replacement/migration example when one exists.
4. Add a test that asserts the warning and keeps the old behavior working.
5. Open or reference a removal issue for the target minor; remove the surface
   only after the window.
6. Regenerate [`docs/api.md`](api.md) if a public signature or docstring changed.

## Versioning

The project follows [Semantic Versioning](https://semver.org/): patch releases
fix bugs, minor releases add features and may deprecate, and major releases may
remove deprecated surfaces. The `print_background=True` default in 0.18.0 was a
documented behavior change, not a 1.0 breaking change.

## Questions

Open a discussion or an issue with the `question` label. Security reports must
use the private advisory flow in [SECURITY.md](security.md), never a public
issue. Contribution rules are in
[CONTRIBUTING.md](https://github.com/thepaneb/isis-report-lib/blob/main/CONTRIBUTING.md)
and the [contributing page](contributing.md).
