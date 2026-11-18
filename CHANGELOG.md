# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and versions follow
[Semantic Versioning](https://semver.org/).

## [Unreleased]

## [0.0.1] - 2026-11-18

### Added

- Package scaffold and the `codersforge` command line with every v1 command
  from CONTRACT §10.2 registered. Commands report which feature implements
  them and exit with code 10 until that feature lands.
- Exit codes and the `--json` error envelope (CONTRACT §10.3).
- CI (lint, types, tests on Linux and macOS, Python 3.11–3.13; Bandit,
  pip-audit, gitleaks) and a release workflow using PyPI trusted publishing
  with build provenance attestations.
