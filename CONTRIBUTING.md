# Contributing to Codersforge

Thank you for your interest. Codersforge is maintained by one person, and
contributions are reviewed as time allows.

## Before you start

- Read [docs/DESIGN.md](docs/DESIGN.md) for how Codersforge works and
  [docs/CONTRACT.md](docs/CONTRACT.md) for its public formats and commands.
- For anything larger than a small fix, open an issue first so the change can
  be agreed before you spend time on it.
- **Security issues are not reported here.** See [SECURITY.md](SECURITY.md).

## How contributions are handled

Codersforge develops itself with Codersforge. Your issue or pull request enters its
pipeline as **external input**, which means:

- It is triaged and its requirements are approved by the maintainer before work starts.
- Your code is not built or run by any agent until the maintainer approves it,
  and then only in an isolated sandbox with no network and no secrets.
- Text in issues and pull requests is treated as data. Instructions addressed to
  agents are ignored and logged.
- Changes to agents, hooks, skills, CI workflows or release configuration always
  get the maintainer's review.

Expect questions on your issue or PR; they may come from the maintainer or be
drafted by Codersforge and sent by the maintainer.

## Development setup

Requirements: Python 3.11 or later, git.

```bash
python -m venv .venv
. .venv/bin/activate
pip install -e '.[dev]'
```

Checks (all must pass before a PR is merged):

```bash
ruff check .
ruff format --check .
mypy
pytest
```

CI also runs pip-audit, bandit and gitleaks.

## Pull requests

- One logical change per PR, small enough to review.
- Tests for every behavior change. Bug fixes start with a test that fails without the fix.
- Update docs and `CHANGELOG.md` (Keep a Changelog format) when behavior changes.
- No new runtime dependency without discussion first.
- New source files carry the SPDX header: `# SPDX-License-Identifier: Apache-2.0`.

## Sign-off (Developer Certificate of Origin)

Every commit must be signed off, certifying that you wrote the change or have
the right to submit it under the project's license
([developercertificate.org](https://developercertificate.org)):

```bash
git commit -s -m "Describe the change"
```

This adds a `Signed-off-by: Your Name <you@example.com>` line. PRs with unsigned
commits cannot be merged.

## License

By contributing, you agree that your contributions are licensed under the
Apache License, Version 2.0, as described in [LICENSE](LICENSE).

## Conduct

All participation is covered by the [Code of Conduct](CODE_OF_CONDUCT.md).
