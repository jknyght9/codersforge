# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and versions follow
[Semantic Versioning](https://semver.org/).

## [Unreleased]

### Added

- `codersforge init [--project NAME]`: creates `.codersforge/` (mode 0700) with
  a default `config.yaml` and an empty event log, and adds it to `.gitignore`
  (FEAT-0013 — Config).
- Strict `config.yaml` validation: an unknown or misspelled key is an error
  that names the key path (FEAT-0013 — Config).
- Append-only event log with locking, fsync, envelope validation and a SHA-256
  hash chain; `codersforge verify` reports the first broken line
  (FEAT-0002 — Event store).
- Pinned role identity (FEAT-0003 — Role identity): commands that write events
  refuse without `CODERSFORGE_ROLE` (exit 2, `missing_identity`) or with a name
  that is not a role (`unknown_role`); events always carry the pinned role as
  `actor`.
- `codersforge hook identity`, the PreToolUse hook that pins a role from Claude
  Code's `agent_type`, runs plain `codersforge` calls under that role, and denies
  attempts to set the role.
- Shared core vendored at `src/codersforge/_core/`, with a `CORE_VERSION`
  manifest and a test that fails if the vendored files are edited in place.

### Changed

- `pyyaml` is now a runtime dependency.

## [0.0.1] - 2026-11-18

### Added

- Package scaffold and the `codersforge` command line with every v1 command
  from CONTRACT §10.2 registered. Commands report which feature implements
  them and exit with code 10 until that feature lands.
- Exit codes and the `--json` error envelope (CONTRACT §10.3).
- CI (lint, types, tests on Linux and macOS, Python 3.11–3.13; Bandit,
  pip-audit, gitleaks) and a release workflow using PyPI trusted publishing
  with build provenance attestations.
