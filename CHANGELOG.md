# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and versions follow
[Semantic Versioning](https://semver.org/).

## [Unreleased]

**Run `codersforge migrate` once after upgrading** (as the operator): it moves
`config.yaml` to schema 3, removing `notify.digest` and `notify.adapters`,
which nothing used. Backups made by earlier releases still restore.

### Changed

- Codersforge now uses teaimforge 0.23. `limits.build_attempts`,
  `limits.verify_cycles`, `models`, `publish` and the `forge` rulings channel
  are now Codersforge's own settings rather than the core's; they work as
  before.
- A backup's `BACKUP.json` names its team under `team` instead of `forge`.
- `models` in `config.yaml` is no longer documented: it never chose a model.
  A role's model is the `model:` line in its agent file. The key is still
  accepted and ignored, so configs copied from the 0.1 and 0.2 docs keep
  loading; a later release removes it with `migrate`.

### Added

- `codersforge-mcp`, an MCP server that offers Codersforge's commands as
  typed tools. A write needs the signed identity that the `identity` hook adds
  to the call, so a tool runs as the role Claude Code started, not one the
  caller claims (CONTRACT §9).
- The Claude Code plugin wiring: `.claude-plugin/plugin.json`,
  `hooks/hooks.json` and `.mcp.json`.
- Notifications: `hook notify` shows what is waiting on the operator at the
  start of a session and with each prompt, and Slack gets it through the
  webhook named by `notify.slack.webhook_env` (`notify send`, `notify test`).
- `hook session-end` removes the session's signing key when a session ends.
- The charter: `hook charter` starts the session and every subagent with the
  core's rules, then Codersforge's own (nothing grades its own work, every
  loop is bounded, merge and release are the operator's, name things in full).
- An event that would hold a credential (a key, a token, a webhook URL, a JWT)
  is refused with `secret_in_record` (exit 2) and recorded as
  `secret_rejected`, which names the kind of secret, never its value.

## [0.2.0] - 2026-12-29

**Run `codersforge migrate` once after upgrading** (as the operator): it renames
the `forge:` section of `config.yaml` to `publish:`. Existing projects keep
working before you do; an old config is read as the new one.

### Changed

- Codersforge now uses teaimforge 0.21: autonomy levels and go-aheads, runs
  and budgets (warn or enforce), escalations and `inbox`, standing approvals,
  signals with the `intake` role, and `run due`. Sixteen new commands; see
  CONTRACT §10. No migration is needed; projects stay at `gated`.
- A chore, bug or feature may pass through VERIFY at most
  `limits.verify_cycles` times (default 3); the next attempt is refused and
  escalated to the operator, who can still move it.
- The `forge:` section of `config.yaml` is now `publish:` (config schema 2). It
  says where the team's work is published, not which git host you use.
- `codersforge archive` keeps a file that is not text (a screenshot attached as
  evidence, say) beside the rollup in `archive/<ID>.files/`, with its size and
  SHA-256 listed in the rollup, instead of refusing the item. `reindex` reports
  a kept file that is missing or altered.
- Backups and restores hash and copy files in chunks, so a large file is never
  read whole into memory.
- Codersforge now depends on the [teaimforge](https://pypi.org/project/teaimforge/)
  package (0.21) instead of carrying a copy of it inside `codersforge._core`.
  Installing Codersforge installs teaimforge; nothing else changes for users.

### Added

- `finding add --at` takes `path`, `path:line`, `path#anchor` (a slide or
  question) and `path@mm:ss` (a time in a recording).
- `limits.state_file_mb` (default 5): `archive` refuses, and the lane-guard hook
  denies a Write into `.codersforge/` of, any file larger than this.
- Walls can follow an item's fields to the content it works on
  (`{field:NAME}`, `{parent}`, `{parent.field:NAME}`), for teams that need them.

## [0.1.0] - 2026-12-01

**Run `codersforge migrate` once after upgrading** (as the operator). Existing
projects keep working before you do; `codersforge migrate --check` says whether
anything is left.

### Changed

- Lessons are now **insights**: `codersforge insight add`, IDs `INSIGHT-0001`,
  the `insight` event, and `insights/INSIGHTS.md`. The event log format is now
  version 2. Older logs are read as before, and `codersforge migrate` rewrites
  them (lessons become insights with the same numbers), backs up and removes
  `lessons/LESSONS.md`, and keeps the originals in `migrations/`.
- `codersforge show` prints an item's insights where it printed lessons, and its
  JSON has `insights` where it had `lessons`.
- The generic commands now come from the shared core's command line, so every
  team built on it behaves the same. Codersforge keeps its own options on `new`,
  `list --epic`, and the fields `show` prints. A few option help texts are
  shorter; no other command, option, output or exit code changed.

### Added

- An epic cannot move from `ACTIVE` to `INTEGRATION` until every item in it is
  `DONE`, `ABANDONED` or (for security findings) `CLOSED`, and it has at least
  one. Before, an epic could reach integration with work still open.
- `codersforge list --parent EPIC-…` and a Children section in `codersforge show`
  for an epic (`children` in its JSON).
- A wall around `.codersforge/` for agents with no Codersforge role: another
  team's agents and general-purpose agents such as `Explore` can no longer read
  or write Codersforge's state. Before, they could write item files directly.
- Item types cannot be named `insight`, `lesson`, `person` or `message`, or use
  those prefixes; the shared core reserves them.

## [0.0.1] - 2026-12-01

First release: the core state layer (EPIC-0001). Every v1 command in CONTRACT
§10.2 is implemented. The agents, packs and TUI come in later releases.

### Added

- The `codersforge` command line, exit codes and the `--json` error envelope
  (CONTRACT §10.3).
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
- `codersforge new`, `codersforge rename` and `codersforge assign`
  (FEAT-0004 — Items and IDs): IDs are allocated per prefix under the write lock
  and never reused; each item gets a primary file with validated front-matter;
  output names items as `ID — title — path`.
- `codersforge move` (FEAT-0005 — State machines): workflows for all seven item
  types are defined in `src/codersforge/workflows.yaml` and enforced; refusals
  name their reason (`transition_not_allowed`, `gate_not_ruled`,
  `condition_unmet`, `condition_unavailable`, `use_command`); `PARKED` and
  `ABANDONED` with a note.
- `config.yaml` `workflows`: a project can add requirements to a transition or
  insert a state into one, never loosen a workflow.
- CONTRACT §6 diagrams and tables are generated from `workflows.yaml`
  (`python scripts/gen_docs.py`); a test fails if they drift.
- `codersforge gate open`, `codersforge gate rule` and `codersforge gate list`
  (FEAT-0006 — Gates): only the operator rules; a gate is ruled once; desk-only
  gates refuse remote channels; the desk-only baseline (CHARTER, WORKFLOW,
  MCP, PACK, and every gate on a security finding) can be extended in
  `config.yaml` but not reduced; project gates (`CHARTER:1`) carry no item;
  each gate kind declares its own rulings.
- Security findings follow NIST SP 800-39 risk responses: `RESPONSE` (accept,
  avoid, mitigate, share, transfer), `RESIDUAL` before closing a fix, and
  `NOT_A_RISK` for false positives, duplicates and findings that do not apply.
  Findings are never parked or abandoned.
- `codersforge finding add`, `codersforge finding resolve`, `codersforge lesson add`
  and `codersforge show` (FEAT-0007 — Findings and lessons): finding IDs are
  `<ITEM-ID>:F<n>`; only the Verifier, the Security Auditor and the operator raise
  findings; the raising role or the operator resolves them; only the operator
  accepts one, and Security Auditor findings are never accepted.
- `codersforge msg send` and `codersforge msg state` (FEAT-0008 — Messages): only
  the orchestrator relays; the allowed-pairs matrix is enforced, and a denied
  pair is recorded as blocked (`pair_denied`) before it is refused; nobody can
  message the Security Auditor or the operator; `config.yaml` can remove pairs
  but never add them.
- Walls (FEAT-0009): the Verifier cannot read the Developer's notes while an
  item is in VERIFY; only the Security Auditor writes security findings; no
  role reads the raw event log or writes it, `config.yaml`, `.claude/`,
  `.mcp.json` or `~/.claude/`. Every refusal is a `wall_violation` event.
  `codersforge hook lane-guard` applies the walls to Claude Code file tools.
- `codersforge list` and `codersforge reindex` (FEAT-0010 — Index and queries):
  `.index.sqlite` is rebuilt whenever the log has changed, and `list --json`
  always equals a replay of the log; `reindex` repairs front-matter from the
  log and recreates missing item files.
- Fixed: the `state` wall protected `events.lock` instead of the real lock file
  `.lock`; it now covers `.lock` and `.index.sqlite` too.
- `codersforge ledger [--check]` (FEAT-0011 — Ledger): `LEDGER.md` and
  `lessons/LESSONS.md` are generated from the log, byte for byte the same for
  the same log; `--check` exits 2 when either is stale or hand-edited. Roles
  cannot edit either file.
- `codersforge archive <ID>` (FEAT-0012 — Archive): rolls a `DONE`,
  `ABANDONED` or closed `SEC` item into `archive/<ID>.md` with its history,
  gates, findings, lessons and files, records the rollup's SHA-256, and removes
  the folder. Archived items are frozen, `reindex` reports a missing or altered
  rollup (exit 5) instead of rewriting it, and the ledger counts archived items.
- `codersforge migrate [--check]` (FEAT-0014 — Migrations): older events,
  item front-matter and `config.yaml` are upgraded as they are read and
  rewritten once by `migrate`, operator only, after copying the originals into
  `migrations/<UTC time>/`. The log keeps its event IDs and timestamps, gets a
  fresh hash chain, and ends with a `migrated` event naming the backup and the
  old log's last hash. Nothing needs migrating yet; `--check` exits 2 when
  something does.
- Private state (FEAT-0015): `codersforge init` makes `.codersforge/` a git
  repository of its own. `codersforge backup` streams it through age into an
  encrypted archive outside the project (no unencrypted copy on disk), and
  `codersforge restore` verifies every file and the hash chain before moving it
  into place, never over an existing `.codersforge/`. Both are operator-only.
  `config.yaml` gains `backup.recipients` and `backup.dir`. Roles cannot read
  or write `.codersforge/.git/`.
- Shared core vendored at `src/codersforge/_core/`, with a `CORE_VERSION`
  manifest and a test that fails if the vendored files are edited in place.
- CI on Linux and macOS for Python 3.11 to 3.15 (lint, types, tests, Bandit,
  pip-audit, gitleaks), and a release workflow using PyPI trusted publishing
  with build provenance attestations.
