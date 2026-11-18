# Codersforge — Public Contract

| | |
|---|---|
| Status | Draft v0.1 |
| Applies to | Codersforge schema version 1 |
| Companion | [DESIGN.md](DESIGN.md) explains *why*; this document defines *what* |

This is the contract between Codersforge and everything outside it: projects that
use it, tools that read its data, the TUI, forge adapters, and the independent
sample-repo harness that validates it. Anything here is a stable interface.
Anything not here is an internal detail and may change without notice.

**Keywords.** MUST, MUST NOT, SHOULD and MAY are used as in RFC 2119.

---

## 1. Stability

| Interface | Stability |
|---|---|
| Directory layout (§2) | Stable |
| IDs (§3) | Stable |
| Item front-matter (§4) | Stable, versioned by `schema` |
| Event log format (§5) | Stable, versioned by `v` |
| State machines and gates (§6, §7) | Stable |
| Messages (§8) | Stable |
| Role identity (§9) | Stable |
| `codersforge` CLI with `--json` (§10) | Stable |
| `config.yaml` (§11) | Stable, versioned by `schema` |
| Pack format (§12) | Stable, versioned by `schema` |
| `LEDGER.md` layout, `.index.sqlite`, human-readable `codersforge` output | **Unstable** — generated; do not parse. Use `codersforge … --json`. |

**Compatibility rules**

- A reader of schema version *N* MUST accept any record of version ≤ *N*.
- Adding an optional field is not a version change. Readers MUST ignore unknown
  fields.
- Removing a field, changing its meaning, or adding a required field increments
  the version. `codersforge migrate` upgrades older data.

---

## 2. Directory layout

All Codersforge state for a project lives under `.codersforge/` at the repository root.

```
.codersforge/
  config.yaml                      project config (§11)
  events.jsonl                     append-only event log (§5)
  charter/                         PRODUCT, RULES, CONVENTIONS, DESIGN, GLOSSARY, templates/
  epics/<EPIC-ID>/epic.md          open epics
  active/<ITEM-ID>/                open items' working artifacts
    spec.md  plan.md  tasks.md  verification.md  eval-packet.md  notes/
  archive/<ID>.md                  one rolled-up file per closed item or epic
  lessons/LESSONS.md               learning ledger
  security/                        scans/, containers/, reports/
  retros/                          retrospectives
  packs/                           project-local packs (§12)
  LEDGER.md                        GENERATED view
  .index.sqlite                    GENERATED cache
  .lock                            write lock
```

Rules:

- `.codersforge/` MUST NOT be committed to the product repository. `codersforge init` adds
  it to `.gitignore`; hooks MUST block staging any path under it.
- `.codersforge/` is its own git repository. Its remote, if any, MUST be private
  and SHOULD be end-to-end encrypted.
- `events.jsonl` is the source of truth. Everything marked GENERATED MUST be
  reproducible from it (plus the files it references).
- Only `codersforge` writes `events.jsonl`, `LEDGER.md`, `.index.sqlite`, and the `state`
  field of front-matter. Hooks MUST deny direct writes by any role.

---

## 3. Identifiers

### 3.1 Item IDs

Format: `<PREFIX>-<NNNN>` — prefix, hyphen, at least four digits, zero-padded.
Numbers beyond 9999 use as many digits as needed (`FEAT-10000`).

| Prefix | Kind |
|---|---|
| `EPIC` | Epic |
| `FEAT` | Feature |
| `BUG` | Bug |
| `CHORE` | Chore |
| `REFAC` | Refactor |
| `SPIKE` | Spike |
| `SEC` | Security finding |
| `RULE` | Charter rule |
| `ADR` | Decision record |
| `LESSON` | Lesson |

- IDs are allocated by `codersforge`, sequentially per prefix, and never reused.
- Every item has a **title**: 1–80 characters, single line.
- Anywhere an item is referenced for humans, it MUST be shown as
  `ID — title`, and where a file is involved, `ID — title — path`.

### 3.2 Other identifiers

| Thing | Format | Example |
|---|---|---|
| Event ID | `evt_` + ULID | `evt_01JD3Q9X7Z8M4N2P5R6S7T8V9W` |
| Message ID | `msg_` + ULID | `msg_01JD3QA0B1C2D3E4F5G6H7J8K9` |
| Gate ID | `<ITEM-ID>:<GATE>:<n>` (n counts from 1 per item and gate) | `FEAT-0123:G2:1` |
| Session ID | Claude Code session ID, or `tui`, `console`, `ci`, `import` | `tui` |

### 3.3 Branches

`codersforge/<item-id-lowercase>-<slug>`, slug from the title: lowercase ASCII,
hyphen-separated, at most 40 characters. Example: `codersforge/feat-0123-cleanup-ui-panel`.

---

## 4. Item front-matter

Every item's primary file (`spec.md` for most types, `epic.md` for epics,
`finding.md` for `SEC`) starts with YAML front-matter.

```yaml
---
schema: 1
id: FEAT-0123
title: Cleanup UI panel
type: feature            # epic | feature | bug | chore | refactor | spike | sec
state: BUILD             # mirror of the event log; written only by codersforge
epic: EPIC-0007          # optional
priority: normal         # urgent | high | normal | low
severity: null           # bugs and sec: critical | high | medium | low
release: null            # optional tag
depends_on: []           # item IDs
rules: [RULE-0007]       # rules the Verifier must check
tags: []                 # free-form, used to load lessons and docs
trust: operator          # operator | trusted | external (origin of the request)
created: 2026-11-18      # UTC date
---
```

| Field | Required | Notes |
|---|---|---|
| `schema` | yes | Integer. This document defines 1. |
| `id`, `title`, `type` | yes | Immutable after creation, except `title` (renames are events). |
| `state` | yes | Always equals the state derived from the event log. On mismatch, the event log wins and `codersforge reindex` rewrites the field. |
| `severity` | for `bug` and `sec` | Scale in §7.3. |
| `trust` | yes | Set at creation from the request's origin; never changed by an agent. `external` items require G1 under every autonomy level, and a RUN gate before any of their code executes. |
| everything else | no | Defaults as shown. |

---

## 5. Event log

### 5.1 Format

- File: `.codersforge/events.jsonl`, UTF-8, one JSON object per line, `\n` line
  endings, no blank lines.
- Append-only. A line, once written, MUST NOT be modified or removed.
  Corrections are new events.
- Each line is at most 64 KiB. Larger content goes in a file under
  `.codersforge/` and the event references its path.
- Writers MUST hold `.codersforge/.lock` (exclusive) while appending, and MUST
  flush and fsync before releasing it.
- Writers MUST compute `prev` from the last line under the lock. `codersforge verify`
  recomputes the chain and reports the first broken link, if any.
- Events are ordered by position in the file. `ts` is informational and is not
  used for ordering.

### 5.2 Envelope

Every event has these fields:

```json
{
  "v": 1,
  "id": "evt_01JD3Q9X7Z8M4N2P5R6S7T8V9W",
  "ts": "2026-11-18T16:04:11.523Z",
  "type": "state",
  "actor": "orchestrator",
  "session": "8f3c…",
  "item": "FEAT-0123",
  "title": "Cleanup UI panel",
  "data": { },
  "prev": "sha256:9f2c…"
}
```

| Field | Required | Notes |
|---|---|---|
| `v` | yes | Event schema version. This document defines 1. |
| `id` | yes | Unique (§3.2). |
| `ts` | yes | UTC, RFC 3339 with `Z`, millisecond precision. |
| `type` | yes | One of §5.3. |
| `actor` | yes | Pinned role identity of the writer (§9). Never taken from caller input. |
| `session` | yes | §3.2. |
| `item` | when the event concerns an item | Item ID. |
| `title` | whenever `item` is present | The item's title at the time of the event, so any reader can render `ID — title` without a lookup. |
| `data` | yes | Object; contents per type. May be `{}`. |
| `prev` | yes | `sha256:` + hex SHA-256 of the previous line's exact bytes (without its trailing `\n`); for the first event, of the empty string. Makes the log a hash chain. |

### 5.3 Event types (v1)

| `type` | Written by | `data` fields |
|---|---|---|
| `created` | codersforge | `kind`, `epic?`, `priority`, `severity?`, `depends_on[]`, `path` (primary file) |
| `renamed` | codersforge | `from`, `to` |
| `state` | codersforge | `from`, `to`, `note?`, `gate?` (gate ID that authorized it) |
| `assigned` | codersforge | `role`, `task?` |
| `gate_opened` | codersforge | `gate` (ID), `kind` (§7), `summary`, `options[]`, `desk_only` (bool) |
| `gate_ruled` | codersforge | `gate`, `ruling` (`accept` \| `revise` \| `reject` \| `accept_risk`), `revise_target?` (`requirements` \| `implementation`), `note?`, `expires?` (RISK only), `channel` (`tui` \| `console` \| `claude-app` \| `slack` \| `ntfy` \| `forge`) |
| `finding` | codersforge | `finding_id`, `severity`, `rule?`, `at?` (`path:line`), `summary`, `source` (`verifier` \| `security-auditor` \| `operator`) |
| `finding_resolved` | codersforge | `finding_id`, `how` (`fixed` \| `accepted` \| `invalid`), `verified_by` |
| `lesson` | codersforge | `lesson_id`, `from_item?`, `tags[]`, `summary` |
| `msg` | codersforge | §8 |
| `msg_state` | codersforge | `msg_id`, `state`, `until?` (snoozed) |
| `check_run` | codersforge | `check`, `command`, `result` (`pass` \| `fail` \| `error`), `duration_ms`, `output_path?` |
| `commit` | codersforge | `sha`, `branch`, `subject` |
| `pr` | codersforge | `forge`, `number`, `url`, `action` (`opened` \| `updated` \| `merged` \| `closed`) |
| `sync` | codersforge | `forge`, `direction`, `objects`, `result` |
| `budget` | codersforge | `tokens_used`, `limit`, `level` (`warn` \| `exceeded`) |
| `wall_violation` | codersforge | `wall`, `attempted` (path or object), `denied` (true) |
| `agent_start` | hook | `role`, `task?` |
| `agent_stop` | hook | `role`, `outcome` (`ok` \| `error` \| `missing_artifact`) |
| `tool_use` | hook | `tool`, `target?`, `allowed` (bool), `reason?` |

Readers MUST ignore event types they do not know.

### 5.4 Derived state

The current state of an item is the `to` of its last `state` event, or
`INTAKE` if it has none. Gate status is derived from `gate_opened` and
`gate_ruled` events. Nothing else is authoritative.

---

## 6. State machines

`codersforge move` MUST refuse any transition not listed for the item's type, and any
gated transition whose gate has not been ruled `accept` (or `accept_risk`).

Every non-terminal state can also move to `PARKED` (and back to the state it
came from) and to `ABANDONED` (terminal), with a note.

### 6.1 Epic

```mermaid
stateDiagram-v2
    [*] --> INTAKE
    INTAKE --> BRIEF
    BRIEF --> BREAKDOWN
    BREAKDOWN --> ACTIVE: G0 accept
    ACTIVE --> INTEGRATION
    INTEGRATION --> ACTIVE: integration fails
    INTEGRATION --> REVIEW
    REVIEW --> DONE: EPIC_REVIEW accept
    REVIEW --> BREAKDOWN: revise (G0 again)
    DONE --> [*]
```

### 6.2 Feature

```mermaid
stateDiagram-v2
    [*] --> INTAKE
    INTAKE --> SPEC
    SPEC --> PLAN: G1 accept
    PLAN --> TESTS
    TESTS --> BUILD
    BUILD --> VERIFY
    VERIFY --> BUILD: findings open
    VERIFY --> DOCS: all criteria and checks pass
    DOCS --> PRESENT
    PRESENT --> MERGE: G2 accept (and CONTAINER passed)
    PRESENT --> SPEC: G2 revise, requirements
    PRESENT --> BUILD: G2 revise, implementation
    MERGE --> DONE: pr merged
    DONE --> ARCHIVED: codersforge archive
    ARCHIVED --> [*]
```

| From | To | Condition |
|---|---|---|
| SPEC | PLAN | G1 accepted |
| VERIFY | BUILD | Findings open (fix loop) |
| VERIFY | DOCS | All acceptance criteria pass; required checks pass |
| PRESENT | MERGE | G2 accepted (and CONTAINER passed, if one was opened) |
| PRESENT | SPEC | G2 revise, target `requirements` |
| PRESENT | BUILD | G2 revise, target `implementation` |
| MERGE | DONE | `pr` event with `action: merged` |

### 6.3 Other types

| Type | Path |
|---|---|
| Bug | INTAKE → REPRO → (G1 unless severity is critical or high) → BUILD ⇄ VERIFY → PRESENT ─[G2]→ MERGE → DONE |
| Chore | INTAKE → BUILD ⇄ VERIFY → PRESENT ─[G2]→ MERGE → DONE |
| Refactor | INTAKE → PLAN → BUILD ⇄ VERIFY → PRESENT ─[G2]→ MERGE → DONE |
| Spike | INTAKE → RESEARCH → PRESENT ─[G2]→ DONE |
| Security finding | OPEN → REMEDIATING → VERIFYING → CLOSED; OPEN or REMEDIATING ─[RISK]→ RISK_ACCEPTED; RISK_ACCEPTED → OPEN when `expires` passes |

Bug:

```mermaid
stateDiagram-v2
    [*] --> INTAKE
    INTAKE --> REPRO
    REPRO --> BUILD: severity critical or high
    REPRO --> BUILD: G1 accept (medium or low)
    BUILD --> VERIFY
    VERIFY --> BUILD: findings open
    VERIFY --> PRESENT
    PRESENT --> MERGE: G2 accept
    PRESENT --> BUILD: G2 revise
    MERGE --> DONE: pr merged
    DONE --> [*]
```

Security finding:

```mermaid
stateDiagram-v2
    [*] --> OPEN
    OPEN --> REMEDIATING: BUG or CHORE spawned
    REMEDIATING --> VERIFYING: fix merged
    VERIFYING --> REMEDIATING: Auditor re-check fails
    VERIFYING --> CLOSED: Auditor re-check passes
    OPEN --> RISK_ACCEPTED: RISK accept_risk
    REMEDIATING --> RISK_ACCEPTED: RISK accept_risk
    RISK_ACCEPTED --> OPEN: expires passes
    CLOSED --> [*]
```

### 6.4 Archive

`DONE` and `ABANDONED` items MAY be archived with `codersforge archive`: their
`active/<ID>/` folder is rolled up into `archive/<ID>.md` and removed. Archiving
is recorded as a `state` event to `ARCHIVED`.

---

## 7. Gates

### 7.1 Kinds

| Kind | Opened when | Rulings | Desk-only by default |
|---|---|---|---|
| `CHARTER` | Charter created or changed | accept, revise, reject | yes |
| `ONBOARD` | Draft charter from an existing codebase | accept, revise | no |
| `G0` | Epic feature map ready | accept, revise, reject | no |
| `G1` | Spec ready | accept, revise, reject | no |
| `DEP` | New or upgraded dependency | accept, reject | no |
| `PACK` | Pack proposed or upgraded | accept, reject | yes |
| `MCP` | MCP server added or upgraded | accept, reject | yes |
| `CONTAINER` | Container image, Dockerfile or Compose change | accept (review passed), reject | no |
| `RISK` | A `SEC` finding will miss its deadline | accept_risk (with `expires`), reject | yes, when severity is critical or high |
| `ESC` | Loop exhausted, conflict, or out-of-scope request | free-form direction (`note` required) | no |
| `RUN` | Before code from an external contribution is built or tested | accept (sandboxed run), reject | no |
| `G2` | Evaluation packet ready | accept, revise, reject | no |
| `EPIC_REVIEW` | Epic integration verified | accept, revise | no |

### 7.2 Rules

- Only the `operator` identity can rule a gate. `codersforge gate rule` MUST refuse any
  other caller.
- A desk-only gate MUST be refused when `channel` is `claude-app`, `slack`, `ntfy` or `forge`.
- `revise` on G2 MUST carry `revise_target`.
- `accept_risk` MUST carry `expires` (UTC date) and `note`.
- A gate is ruled once. Re-deciding opens a new gate (`n + 1`).

### 7.3 Severity scale

`critical`, `high`, `medium`, `low`, aligned with CVSS v4.0 qualitative ratings
(9.0–10.0, 7.0–8.9, 4.0–6.9, 0.1–3.9). A vulnerability listed in CISA's Known
Exploited Vulnerabilities catalog is `critical` when `security.kev_is_critical`
is true. Deadlines come from `security.deadlines` (§11).

---

## 8. Messages

All inter-role communication goes through the orchestrator and is recorded as
events. No role addresses another role or the operator directly.

### 8.1 `msg` event data

| Field | Notes |
|---|---|
| `msg_id` | §3.2 |
| `from` | Pinned identity of the role that originated it |
| `to` | Role name |
| `kind` | `question` \| `answer` \| `finding` \| `proposal` \| `handoff` |
| `priority` | `urgent` \| `normal` \| `low` |
| `reply_to` | `msg_id`, optional |
| `body` | Text, at most 8 KiB; larger content by path |
| `outcome` | `relayed` \| `answered` \| `blocked` \| `escalated` |
| `reason` | Required when `outcome` is `blocked` or `escalated` |

### 8.2 States

```mermaid
stateDiagram-v2
    [*] --> sent
    sent --> blocked: pair denied
    sent --> delivered: next invocation of recipient
    delivered --> acked: recipient acted
    delivered --> snoozed
    snoozed --> delivered: until passes
    blocked --> [*]
    acked --> [*]
```

Each change after `sent` is a `msg_state` event.

### 8.3 Allowed pairs

Enforced by `codersforge`. The default matrix (`config.yaml` → `messaging.pairs` may only
**remove** pairs, never add the denied ones below):

| From | To | Kinds allowed |
|---|---|---|
| product-analyst | architect | all |
| architect | product-analyst, developer | all |
| developer | architect | all |
| developer | test-engineer | `question` |
| test-engineer | developer | `answer` |
| data-analyst | architect, developer | all |
| architect, developer | data-analyst | all |
| verifier | developer | `finding` |
| security-auditor | any role | `finding` |
| developer | verifier | **denied** |
| any role | security-auditor | **denied** |
| any role | operator | **denied** — use a gate or ESC |

---

## 9. Role identity

- Role names: `orchestrator`, `product-analyst`, `architect`, `test-engineer`,
  `developer`, `verifier`, `data-analyst`, `tech-writer`, `presenter`,
  `security-auditor`, `operator`.
- The source of identity is Claude Code's hook input (`agent_type`):
  - absent (the main session) → `orchestrator`;
  - a role name, bare (`developer`) or under the plugin (`codersforge:developer`) →
    that role;
  - anything else (`Explore`, `general-purpose`, another plugin's agents) → no
    role: the agent may run read-only commands but not write;
  - `operator` is never taken from an agent definition.
- The `identity` hook (PreToolUse, `codersforge hook identity`) MUST:
  - run a Bash call that is only a `codersforge` command (also `python -m codersforge`
    or a path ending in `codersforge`) as
    `env -u CODERSFORGE_ROLE -u CODERSFORGE_SESSION CODERSFORGE_ROLE=<role> CODERSFORGE_SESSION=<session> <command>`,
    rebuilt from the parsed words, and allow it;
  - deny a `codersforge` command inside a pipeline, chain, redirect, subshell,
    variable or command expansion, or multi-line command, saying how to run it;
  - deny any Bash call that mentions `CODERSFORGE_ROLE` or `CODERSFORGE_SESSION`;
  - give no decision on other calls, so normal permissions apply;
  - deny when it cannot read its input;
  - add a `_codersforge_identity` field to `codersforge` MCP tool calls, signed with
    HMAC-SHA256 using a per-session secret shared only between the hook and the
    MCP server (with the MCP server, EPIC-0002).
- `codersforge` reads identity only from `CODERSFORGE_ROLE` (and the session from
  `CODERSFORGE_SESSION`, default `console`); the MCP server only from a valid signed
  identity field. Commands have no option that names an actor, and event data
  cannot change the envelope's `actor`. On write, `actor` MUST be a role in this
  section.
- `operator` is set only by the TUI and the console session (in a terminal:
  `CODERSFORGE_ROLE=operator`).
- `CODERSFORGE_ITEM` MAY be set to the item the role is working on.
- A call with no identity is refused (exit 2, `missing_identity`; an unknown role
  is `unknown_role`), except commands that write no events: `codersforge init`,
  `codersforge verify`, `codersforge show`, `codersforge list`, `codersforge gate list`,
  `codersforge ledger --check` and `codersforge hook identity`.
- Limit: the hook sees command text, not the processes it starts. A script that
  calls `codersforge` indirectly inherits the session's environment. The signed MCP
  identity is the authoritative channel, and lane rules MUST deny roles writes to
  agent definitions (`.claude/agents/`, the plugin's `agents/`).

### 9.1 Walls

| Wall | Role | Denied |
|---|---|---|
| `verifier` | verifier | The developer's notes, messages and `active/<ID>/notes/` for the item under verification |
| `test-first` | test-engineer | The item's source changes until its acceptance tests are committed |
| `auditor` | all roles except security-auditor | Writes to `.codersforge/security/` and to `SEC` findings |

A denied read or write returns exit code 2 (§10.3) and writes a
`wall_violation` event.

---

## 10. The `codersforge` CLI

### 10.1 Global options

| Option | Meaning |
|---|---|
| `--json` | Machine-readable output on stdout, one JSON document. Stable. |
| `--root <path>` | Repository root. Default: nearest ancestor containing `.codersforge/`. |
| `--quiet` | Errors only. |

Human-readable output is terse by design: what changed, and what needs the
operator. It is not stable.

### 10.2 Commands (v1)

| Command | Effect |
|---|---|
| `codersforge init [--project NAME]` | Create `.codersforge/` with a default `config.yaml` and an empty `events.jsonl`, and add `/.codersforge/` to `.gitignore`. The project name defaults to the directory name. Refuses (exit 2, `already_initialized`) if `.codersforge/` exists |
| `codersforge new <type> "<title>" [--epic ID] [--priority P] [--severity S] [--depends-on ID…]` | Allocate an ID, create the item, write `created` |
| `codersforge move <ID> <STATE> [--note …]` | Validated transition (§6) |
| `codersforge rename <ID> "<title>"` | Write `renamed` |
| `codersforge assign <ID> <role> [--task …]` | Write `assigned` |
| `codersforge gate open <ID> <KIND> --summary … [--option …]` | Write `gate_opened` |
| `codersforge gate rule <GATE-ID> <ruling> [--target …] [--note …] [--expires …] --channel …` | Operator only (§7.2) |
| `codersforge gate list [--open]` | List gates |
| `codersforge finding add <ID> --severity S [--rule RULE-ID] [--at path:line] "<summary>"` | Write `finding` |
| `codersforge finding resolve <FINDING-ID> --how …` | Write `finding_resolved` |
| `codersforge msg send --to <role> --kind K [--priority P] [--reply-to MSG] "<body>"` | Orchestrator only; applies §8.3 |
| `codersforge msg state <MSG-ID> <state> [--until …]` | Write `msg_state` |
| `codersforge lesson add [--from ID] [--tag T…] "<summary>"` | Write `lesson` |
| `codersforge show <ID>` | Item, state, gates, history |
| `codersforge list [--type T] [--state S] [--epic ID] [--open]` | List items |
| `codersforge ledger [--check]` | Regenerate `LEDGER.md`; `--check` fails if it is stale |
| `codersforge reindex` | Rebuild `.index.sqlite` and front-matter `state` from events |
| `codersforge archive <ID>` | Roll up a closed item (§6.4) |
| `codersforge migrate` | Upgrade schema versions |
| `codersforge verify` | Validate `config.yaml` and check the event log's hash chain; exit 5 (`chain_broken`) at the first broken link |
| `codersforge backup [--to PATH]` | Write an encrypted, timestamped archive of `.codersforge/` |
| `codersforge restore <ARCHIVE>` | Restore an archive and verify the event log replays |
| `codersforge hook identity` | PreToolUse hook entry point: hook input on stdin, Claude Code hook output (or nothing) on stdout (§9) |

Later epics add commands (`codersforge packs`, `codersforge import`, `codersforge portfolio`, …); each is
added to this table when it ships.

### 10.3 Exit codes

| Code | Meaning |
|---|---|
| 0 | Success |
| 1 | Usage error |
| 2 | Refused: invalid transition, lane or wall violation, missing identity, gate not ruled, desk-only from a remote channel |
| 3 | Not found |
| 4 | Conflict: lock not acquired in time, or concurrent change |
| 5 | Data error: malformed event log or front-matter |
| 10 | Internal error |

With `--json`, errors are `{"error": {"code": <int>, "reason": "<word>", "detail": "<text>"}}`.

---

## 11. `config.yaml`

```yaml
schema: 1
project: example-web-app
autonomy: gated                 # supervised | gated | unattended
packs: {}                       # name: version (§12)
checks: {}                      # name: command
coverage_min_changed_lines: 80
limits:
  build_attempts: 5
  verify_cycles: 3
  tokens_per_item: 400000
models:
  default: sonnet
  architect: opus
  verifier: opus
  security-auditor: opus
mcp: {}                         # see DESIGN §10A
messaging:
  pairs_remove: []              # pairs to remove from the default matrix
  urgent_escalate_after: 2h
security:
  severity_scale: cvss-4.0
  kev_is_critical: true
  deadlines: {critical: immediate, high: immediate, medium: 15d, low: 30d}
  cooldown_days: 7
  licenses_allowed: [MIT, Apache-2.0, BSD-2-Clause, BSD-3-Clause, ISC]
  framework: nist-ssdf-1.1
quality:
  max_cyclomatic_complexity: 10
  max_duplication_pct: 3
forge:
  kind: none                    # none | github | forgejo
notify:
  desk_only: [CHARTER, RISK-critical, RISK-high, MCP, PACK]
```

Unknown keys MUST be rejected by `codersforge` (typos must not be silently ignored).
Durations are `<n>m`, `<n>h`, `<n>d`, or `immediate`.

---

## 12. Pack format

```
<pack-name>/
  pack.yaml         required
  checks.yaml       optional
  mcp.yaml          optional
  hooks/            optional
  charter/          optional
  context/          optional
  setup.md          optional
```

```yaml
schema: 1
name: supabase                  # lowercase, digits, hyphens
version: 0.1.0                  # semver
summary: Supabase projects
detect:                         # any match proposes the pack
  any_file: [supabase/config.toml]
  package_json_deps: ["@supabase/supabase-js"]
  pyproject_deps: []
requires: []                    # other packs
adds: [checks, mcp, hooks, charter, context]
```

Packs are resolved in order: project-local (`.codersforge/packs/`), personal
(`~/.codersforge/packs/`), built-in. A pack is used only after a PACK gate
records its name and version in `config.yaml`.
