---
schema: 1
id: EPIC-0001
title: Core state
type: epic
state: BRIEF
priority: high
created: 2026-11-18
---

# EPIC-0001 — Core state

## Goal

A working `codersforge` that records, validates and reports all Codersforge state from an
append-only event log, exactly as [CONTRACT.md](../CONTRACT.md) §2–§10 define it.
Every later epic builds on this one.

## Problem

Agents, hooks, the TUI and forge adapters all need one trustworthy record of
what exists, what state it is in and who did what. Hand-edited ledgers drift and
cannot enforce rules. The event log plus a single validating writer solves both.

## How this epic is built

Codersforge cannot run its own pipeline until this epic exists, so it is built
the conventional way in Claude Code, with this document and CONTRACT.md as the
spec. From EPIC-0002 on, Codersforge work runs through Codersforge, and this epic's
items are imported as its first history.

## Scope

- Python package `codersforge` providing the `codersforge` command.
- Event store, ID allocation, item records, state machines, gates, findings,
  messages, role identity and walls, index, ledger, archive.
- `--json` output and exit codes per CONTRACT §10.
- Test suite and CI.

## Non-goals

- Agents, hooks, the MCP server, commands (EPIC-0002, EPIC-0003).
- TUI (EPIC-0004). Packs and onboarding (EPIC-0005). Forge adapters (EPIC-0009).
- Any network access. `codersforge` core is offline-only.

## Engineering constraints

| Constraint | Value |
|---|---|
| Python | 3.11 or later |
| Runtime dependencies | Standard library + PyYAML; `age` (or the `pyrage` binding) for backups. Each addition needs a DEP decision. |
| CLI framework | `argparse` (no extra dependency) |
| Packaging | `pyproject.toml`, installable with `pipx install .`; entry point `codersforge` |
| Lint, types | ruff; mypy `--strict` |
| Tests | pytest; 90 % line coverage of the package; property-based tests (Hypothesis, dev-only) for state machines |
| Security checks in CI | pip-audit, bandit, gitleaks |
| Platforms | macOS and Linux |
| License header | Apache-2.0 SPDX identifier in every source file |

## Success criteria

1. Every command in CONTRACT §10.2 behaves as specified, with `--json` output
   and the exit codes in §10.3.
2. Deleting `.index.sqlite` and `LEDGER.md` and running `codersforge reindex` and
   `codersforge ledger` reproduces them byte for byte.
3. Fifty concurrent `codersforge` writers produce a valid event log with no lost or
   interleaved lines.
4. No sequence of `codersforge` commands can reach a state the state machines in
   CONTRACT §6 forbid (property tests).
5. Every refused action (bad transition, missing identity, wall, desk-only
   ruling from a remote channel, non-operator ruling) exits 2 and leaves the
   event log unchanged except for a `wall_violation` where §9.1 requires one.
6. All CI checks pass.

## Feature map

| Feature | Depends on | Outcome |
|---|---|---|
| FEAT-0001 — Package scaffold and CLI skeleton | — | `pyproject.toml`, `codersforge` entry point, global options, exit codes, JSON error envelope, CI workflow |
| FEAT-0002 — Event store | 0001 | Locked, fsynced append; envelope validation; hash chain (`prev`) and `codersforge verify`; streaming reader |
| FEAT-0003 — Role identity | 0001 | `CODERSFORGE_ROLE` / `CODERSFORGE_ITEM` resolution; refusal without identity |
| FEAT-0004 — Items and IDs | 0002, 0003 | `codersforge new`, `codersforge rename`, `codersforge assign`; ID allocation; front-matter read/write |
| FEAT-0005 — State machines | 0004 | Transition tables for every type; `codersforge move`; PARKED / ABANDONED |
| FEAT-0006 — Gates | 0005 | `codersforge gate open/rule/list`; operator-only rulings; desk-only enforcement; gated transitions |
| FEAT-0007 — Findings and lessons | 0004 | `codersforge finding add/resolve`, `codersforge lesson add`; severity scale |
| FEAT-0008 — Messages | 0003, 0004 | `codersforge msg send/state`; allowed-pairs matrix; states |
| FEAT-0009 — Walls | 0003 | Wall checks as a library API for hooks and the MCP server; `wall_violation` events |
| FEAT-0010 — Index and queries | 0005, 0006 | `.index.sqlite` rebuilt from events; `codersforge show`, `codersforge list`, `codersforge reindex` |
| FEAT-0011 — Ledger | 0010 | `codersforge ledger` and `codersforge ledger --check` |
| FEAT-0012 — Archive | 0010 | `codersforge archive` rollup |
| FEAT-0013 — Config | 0001 | `config.yaml` load and strict validation; `codersforge init` |
| FEAT-0014 — Migrations | 0002, 0013 | `codersforge migrate` framework (no-op for v1, tested with a synthetic v0) |
| FEAT-0015 — Private state | 0002, 0013 | `codersforge init` makes `.codersforge/` its own git repo and adds the `.gitignore` entry; `codersforge backup` / `codersforge restore` (age-encrypted, chain verified) |

```mermaid
flowchart LR
    F1[FEAT-0001<br/>Scaffold and CLI] --> F13[FEAT-0013<br/>Config]
    F1 --> F2[FEAT-0002<br/>Event store]
    F1 --> F3[FEAT-0003<br/>Role identity]
    F2 --> F4[FEAT-0004<br/>Items and IDs]
    F3 --> F4
    F4 --> F5[FEAT-0005<br/>State machines]
    F5 --> F6[FEAT-0006<br/>Gates]
    F4 --> F7[FEAT-0007<br/>Findings and lessons]
    F3 --> F8[FEAT-0008<br/>Messages]
    F4 --> F8
    F3 --> F9[FEAT-0009<br/>Walls]
    F5 --> F10[FEAT-0010<br/>Index and queries]
    F6 --> F10
    F10 --> F11[FEAT-0011<br/>Ledger]
    F10 --> F12[FEAT-0012<br/>Archive]
    F2 --> F14[FEAT-0014<br/>Migrations]
    F13 --> F14
    F2 --> F15[FEAT-0015<br/>Private state]
    F13 --> F15
```

Build order: 0001 → 0013 → 0002 → 0003 → 0004 → 0005 → 0006 → 0009 → 0007 → 0008 → 0010 → 0011 → 0012 → 0014 → 0015.
0007, 0008 and 0009 can proceed in parallel once 0004 lands.

## Feature acceptance criteria (stubs)

Each is expanded into a full spec when the feature starts.

### FEAT-0001 — Package scaffold and CLI skeleton
- Given a fresh clone, when `pipx install .` runs, then `codersforge --help` lists every v1 command.
- Given an unknown command, then `codersforge` exits 1; with `--json`, stdout is the error envelope.

### FEAT-0002 — Event store
- Given two processes appending at once, then both events are present, each on its own line.
- Given a line that fails envelope validation, then the write is refused with exit 5 and nothing is appended.
- Given a payload over 64 KiB, then the write is refused with exit 1.
- Given any log written by `codersforge`, then `codersforge verify` exits 0; after any byte of an earlier line is changed, it exits 5 naming that line.

### FEAT-0003 — Role identity
- Given no `CODERSFORGE_ROLE`, when a writing command runs, then it exits 2 with reason `missing_identity`.
- Given `CODERSFORGE_ROLE=developer` and an argument naming another actor, then the event's `actor` is `developer`.
- Given a subagent whose `agent_type` is not a role, when it runs a `codersforge` command through Bash, then the command runs with no role.
- Given a Bash call that sets `CODERSFORGE_ROLE`, then the `identity` hook denies it.

### FEAT-0004 — Items and IDs
- Given an empty log, when three features are created, then they are FEAT-0001, FEAT-0002, FEAT-0003.
- Given a created item, then its primary file has valid front-matter and the `created` event carries `item` and `title`.

### FEAT-0005 — State machines
- Given a feature in SPEC with no accepted G1, when `codersforge move … PLAN` runs, then it exits 2 with reason `gate_not_ruled`.
- For every type, every transition not in CONTRACT §6 is refused (exhaustive test over every pair of states).
- Given a project override in `config.yaml` `workflows` that names a transition that does not exist, then `codersforge verify` exits 5.

### FEAT-0006 — Gates
- Given `CODERSFORGE_ROLE=developer`, when `codersforge gate rule` runs, then it exits 2.
- Given a desk-only gate and `--channel ntfy`, then it exits 2 with reason `desk_only`.
- Given G2 revise without `--target`, then it exits 1.
- Given a `config.yaml` `notify.desk_only` entry that names no gate kind, then `codersforge verify` exits 5.
- Given any security finding, when `codersforge move … ABANDONED` or `… PARKED` runs, then it exits 2 with reason `transition_not_allowed`.
- Given a gate of any kind on a security finding, then it is desk-only.
- Given a `RESPONSE` ruling of accept, share or transfer without `--review-by`, then it exits 1.

### FEAT-0007 — Findings and lessons
- Given a finding with severity outside the scale, then it exits 1.
- Given a resolved finding, then `codersforge show` lists it as resolved with `how` and `verified_by`.
- Given a role other than the Verifier, the Security Auditor or the operator, when `codersforge finding add` runs, then it exits 2.
- Given a Security Auditor finding, when anyone resolves it as `accepted`, then it exits 2.

### FEAT-0008 — Messages
- Given developer → verifier, when the orchestrator sends it, then the `msg` event has `outcome: blocked` and reason `pair_denied`.
- Given a role other than orchestrator, when `codersforge msg send` runs, then it exits 2.
- Given any role, then no message to `security-auditor` or `operator` is allowed.
- Given a `messaging.pairs_remove` entry that is not an allowed pair, then `codersforge verify` exits 5.

### FEAT-0009 — Walls
- Given the verifier identity and item FEAT-0001 under verification, when it requests the developer's notes for FEAT-0001, then the API denies it and a `wall_violation` event is written.
- Given any role but the Security Auditor, when it creates or changes a `SEC` item, then it exits 2 with reason `wall`.
- Given any agent, when it reads `.codersforge/events.jsonl` or writes `.claude/`, then the `lane-guard` hook denies it.

### FEAT-0010 — Index and queries
- Given any event log, then `codersforge reindex` produces an index from which `codersforge list --json` equals a direct replay of the log.
- Given a new event after the index was built, then `codersforge list` reflects it without a manual reindex.
- Given an item file whose front-matter `state` disagrees with the log, or that is missing, then `codersforge reindex` repairs it from the log.

### FEAT-0011 — Ledger
- Given an unchanged log, then `codersforge ledger --check` exits 0; after a new state event, it exits 2 until `codersforge ledger` runs.

### FEAT-0012 — Archive
- Given a DONE item, then `codersforge archive` writes `archive/<ID>.md`, removes `active/<ID>/`, and records `ARCHIVED` with the rollup's SHA-256.
- Given an item not DONE or ABANDONED (or a `SEC` item not CLOSED), then it exits 2 with `not_archivable`.
- Given a role other than the orchestrator, Presenter or operator, then it exits 2; given a `SEC` item, only the operator may archive it.
- Given a link or a non-UTF-8 file in the folder, then it exits 5 and changes nothing.
- Given a run interrupted after the event, then running it again removes the folder only if the rollup still matches its hash.
- Given an archived item, then rename, assign, gate open and move are refused, and `reindex` exits 5 if the rollup is missing or altered.

### FEAT-0013 — Config
- Given an unknown key in `config.yaml`, then any command exits 5 naming the key.

### FEAT-0014 — Migrations
- Given a synthetic v0 log, then `codersforge migrate` produces a v1 log that replays to the same states, with the same event IDs and a valid hash chain.
- Given a synthetic v0 log, then every read command works before migrating, and `migrate --check` exits 2 with `migration_needed`.
- Given a migration, then the originals are copied to `migrations/<UTC time>/` first and a `migrated` event records the backup and the old log's last hash.
- Given a current project, then `migrate` changes nothing and writes no event.
- Given a role other than the operator, then `migrate` exits 2.

### FEAT-0015 — Private state
- Given a populated `.codersforge/`, when `codersforge backup` then `codersforge restore` run into an empty directory, then `codersforge list --json` matches the original.
- Given a fresh repository, when `codersforge init` runs, then `.gitignore` contains `.codersforge/` and `.codersforge/` is a git repository of its own.
- Given a backup, then the archive is age-encrypted, mode 0600, outside the project, and holds no readable item text.
- Given a backup whose files, manifest or chain were changed, or the wrong key, then `codersforge restore` exits 5 and leaves no `.codersforge/` behind.
- Given an archive entry outside `state/` (an absolute path, `..`, a link), then `codersforge restore` refuses it.
- Given an existing `.codersforge/`, then `codersforge restore` exits 2.
- Given a role other than the operator, then `backup` and `restore` exit 2.

## Open questions

1. ULID generation: implement in the package (small, no dependency) or add a dependency.
2. Lock timeout before exit 4: proposed 10 seconds.
