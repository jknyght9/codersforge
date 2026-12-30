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
- Older records are upgraded as they are read, so a project keeps working before
  it is migrated. A record older than any known migration is exit 5
  (`migration_missing`); a record newer than this release is exit 5 and says to
  upgrade.

---

## 2. Directory layout

All Codersforge state for a project lives under `.codersforge/` at the repository root.

```
.codersforge/
  .git/                            its own git repository (never the product's)
  .gitignore                       keeps .lock, .index.sqlite and *.tmp out of it
  config.yaml                      project config (§11)
  events.jsonl                     append-only event log (§5)
  charter/                         PRODUCT, RULES, CONVENTIONS, DESIGN, GLOSSARY, templates/
  epics/<EPIC-ID>/epic.md          open epics
  active/<ITEM-ID>/                open items' working artifacts
    spec.md  plan.md  tasks.md  verification.md  eval-packet.md  notes/
  archive/<ID>.md                  one rolled-up file per closed item or epic
  migrations/<UTC time>/           originals of files a migration rewrote
  insights/INSIGHTS.md               GENERATED insights by tag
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
- Only `codersforge` writes `events.jsonl`, `LEDGER.md`, `.index.sqlite`, `archive/`, and
  the `state` field of front-matter. Hooks MUST deny direct writes by any role.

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
| `INSIGHT` | Insight |

- IDs are allocated by `codersforge`, sequentially per prefix, and never reused.
- Every item has a **title**: 1–80 characters, single line.
- Anywhere an item is referenced for humans, it MUST be shown as
  `ID — title`, and where a file is involved, `ID — title — path`.

### 3.2 Other identifiers

| Thing | Format | Example |
|---|---|---|
| Event ID | `evt_` + ULID | `evt_01JD3Q9X7Z8M4N2P5R6S7T8V9W` |
| Message ID | `msg_` + ULID | `msg_01JD3QA0B1C2D3E4F5G6H7J8K9` |
| Gate ID | `<ITEM-ID>:<KIND>:<n>`, or `<KIND>:<n>` for a project gate (n counts from 1 per item, or project, and kind) | `FEAT-0123:G2:1`, `CHARTER:2` |
| Session ID | Claude Code session ID, or `tui`, `console`, `ci`, `import` | `tui` |
| Finding ID | `<ITEM-ID>:F<n>` (n counts from 1 per item) | `FEAT-0123:F2` |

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
tags: []                 # free-form, used to load insights and docs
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

Front-matter rules:

- Keys appear in the order above. Unknown keys are an error (exit 5).
- `codersforge` writes values as JSON scalars and lists (`title: "Cleanup UI panel"`),
  which YAML reads; hand edits may use any YAML that parses to the same values.
- Everything in the front-matter can be rebuilt from the event log; the body
  below it belongs to the roles working on the item.
- `codersforge new` writes the `created` event, then the file. `codersforge rename`
  writes `renamed`, then rewrites the front-matter and keeps the body.
- `trust` from `codersforge new` is `operator` when the writer is the operator or
  the orchestrator, and `trusted` for any other role. Only an import creates
  `external` items.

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
  "v": 2,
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
| `v` | yes | Event schema version. This document defines 2. Version 1 called insights lessons (`lesson`, `lesson_id`, `LESSON-`); readers upgrade such events, and `codersforge migrate` rewrites them. |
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
| `created` | codersforge | `kind`, `path` (primary file, relative to `.codersforge/`), and the item's initial front-matter fields that are not null: `epic?`, `priority`, `severity?`, `release?`, `depends_on[]`, `rules[]`, `tags[]`, `trust` |
| `renamed` | codersforge | `from`, `to` |
| `state` | codersforge | `from`, `to`, `note?`, `gate?` (gate ID that authorized it); on archiving also `path`, `was` and `sha256` (§6.4) |
| `assigned` | codersforge | `role`, `task?` |
| `gate_opened` | codersforge | `gate` (ID), `kind` (§7), `summary`, `options[]`, `desk_only` (bool). The envelope has `item` unless it is a project gate |
| `gate_ruled` | codersforge | `gate`, `ruling` (one of the kind's rulings, §7.1), `revise_target?` (`requirements` \| `implementation`), `note?`, `review_by?` (UTC date), `party?`, `channel` (`tui` \| `console` \| `claude-app` \| `slack` \| `ntfy` \| `forge`) |
| `finding` | codersforge | `finding_id`, `severity`, `rule?`, `at?` (`path`, `path:line`, `path#anchor` or `path@mm:ss`), `summary`, `source` (`verifier` \| `security-auditor` \| `operator`) |
| `finding_resolved` | codersforge | `finding_id`, `how` (`fixed` \| `accepted` \| `invalid`), `verified_by` |
| `insight` | codersforge | `insight_id`, `from_item?`, `tags[]`, `summary` |
| `msg` | codersforge | §8 |
| `msg_state` | codersforge | `msg_id`, `state`, `until?` (snoozed) |
| `check_run` | codersforge | `check`, `command`, `result` (`pass` \| `fail` \| `error`), `duration_ms`, `output_path?` |
| `commit` | codersforge | `sha`, `branch`, `subject` |
| `pr` | codersforge | `forge`, `number`, `url`, `action` (`opened` \| `updated` \| `merged` \| `closed`) |
| `sync` | codersforge | `forge`, `direction`, `objects`, `result` |
| `budget` | codersforge | `tokens_used`, `limit`, `level` (`warn` \| `exceeded`) |
| `wall_violation` | codersforge | `wall`, `action` (`read` \| `write`), `attempted` (path or object), `denied` (true), `agent_type?` (an agent with no role; `actor` is then `orchestrator`) |
| `agent_start` | hook | `role`, `task?` |
| `agent_stop` | hook | `role`, `outcome` (`ok` \| `error` \| `missing_artifact`) |
| `tool_use` | hook | `tool`, `target?`, `allowed` (bool), `reason?` |
| `backed_up` | operator | `file`, `dir`, `events`, `tip`, `bytes`, `recipients` (count), `chain_ok` |
| `restored` | operator | `archive` (file name), `created`, `events`, `tip` (as recorded in the backup) |
| `migrated` | operator | `events` (count upgraded), `items` (IDs), `config` (bool), `oldest` and `current` (versions by kind), `backup` (folder), `old_tip` (hash of the old log's last line) |

Readers MUST ignore event types they do not know.

### 5.4 Derived state

The current state of an item is the `to` of its last `state` event, or
`INTAKE` if it has none. Gate status is derived from `gate_opened` and
`gate_ruled` events. Nothing else is authoritative.

---

## 6. State machines

Workflows are defined in `src/codersforge/workflows.yaml` and loaded by the
shared core. The diagrams and tables below are generated from that file.

`codersforge move <ID> <STATE>` MUST refuse (exit 2):

| Reason | When |
|---|---|
| `transition_not_allowed` | The transition is not listed for the item's type |
| `gate_not_ruled` | A required gate has not been opened, has not been given the required ruling, or was already used by an earlier transition |
| `condition_unmet` | Another requirement is not met; the detail names each one |
| `condition_unavailable` | A requirement this version cannot evaluate yet; it never passes by default |
| `use_command` | The transition is made by a command (`codersforge archive`), not `move` |

Two transitions with the same from and to are alternatives: either one's
requirements are enough. A gate authorizes one transition, and the `state`
event records it in `gate`; moving through that edge again needs a new gate.

Every open (non-terminal) state can also move to `PARKED`, and back only to
the state it came from, and to `ABANDONED` (terminal). Both need `--note`.
Security findings are never parked or abandoned. They leave `OPEN` only through
a risk response or a finding that they are not a risk (§7.4).

### 6.1 Project changes

`config.yaml` `workflows` can make a workflow stricter, never looser:

```yaml
workflows:
  feature:
    require:                      # add requirements to an existing transition
      - {from: BUILD, to: VERIFY, requires: [checks_pass]}
    insert:                       # put a new state into an existing transition
      - {state: PEER_REVIEW, between: [DOCS, PRESENT], requires: ["gate:PEER"]}
```

For `insert`, DOCS → PEER_REVIEW gets the new requirements and PEER_REVIEW →
PRESENT keeps DOCS → PRESENT's. A mistake is a config error (exit 5). Changing
`workflows` is a desk-only operator decision (`WORKFLOW` gate, §7.1).

### 6.2 Conditions

| Condition | Passes when |
|---|---|
| `gate:KIND` | The item's latest `KIND` gate has a passing ruling (`accept`, or as §7.1 says) and is unused |
| `gate_ruled:KIND=ruling` | The latest `KIND` gate is ruled exactly that and is unused |
| `gate_pending:KIND` | A new `KIND` gate is open and waiting for a ruling (a decision is being reconsidered) |
| `gate_revise:KIND[/target]` | The latest `KIND` gate is ruled `revise` (with that `revise_target`) and unused |
| `gate_if_opened:KIND` | No `KIND` gate was opened, or the latest one was accepted |
| `field_in:name=a,b` | The front-matter field is one of the values |
| `findings_open` | The item has a `finding` with no `finding_resolved` |
| `findings_closed` | It has none |
| `checks_pass` | Every check in `config.yaml` `checks` has a latest `check_run` of `pass` for the item |
| `pr_merged` | A `pr` event for the item has `action: merged` |
| `review_due` | The latest `RESPONSE` ruling's `review_by` date is before today (UTC) |
| `criteria_pass`, `integration_failed`, `fix_merged`, `recheck_failed`, `recheck_passed` | Not recorded yet in this version: always `condition_unavailable` |

### 6.3 Workflows

<!-- generated:workflows (scripts/gen_docs.py; edit src/codersforge/workflows.yaml) -->

#### Epic

```mermaid
stateDiagram-v2
    [*] --> INTAKE
    INTAKE --> BRIEF
    BRIEF --> BREAKDOWN
    BREAKDOWN --> ACTIVE: G0 accept
    ACTIVE --> INTEGRATION: children DONE or ABANDONED or CLOSED
    INTEGRATION --> ACTIVE: integration fails
    INTEGRATION --> REVIEW
    REVIEW --> DONE: EPIC_REVIEW accept
    REVIEW --> BREAKDOWN: EPIC_REVIEW revise
    DONE --> ARCHIVED: via archive
    ARCHIVED --> [*]
```

| From | To | Requires (all of) |
|---|---|---|
| BREAKDOWN | ACTIVE | `gate:G0` — G0 accept |
| ACTIVE | INTEGRATION | `children_in:DONE,ABANDONED,CLOSED` — children DONE or ABANDONED or CLOSED |
| INTEGRATION | ACTIVE | `integration_failed` — integration fails |
| REVIEW | DONE | `gate:EPIC_REVIEW` — EPIC_REVIEW accept |
| REVIEW | BREAKDOWN | `gate_revise:EPIC_REVIEW` — EPIC_REVIEW revise |

#### Feature

```mermaid
stateDiagram-v2
    [*] --> INTAKE
    INTAKE --> SPEC
    SPEC --> PLAN: G1 accept
    PLAN --> TESTS
    TESTS --> BUILD
    BUILD --> VERIFY
    VERIFY --> BUILD: findings open
    VERIFY --> DOCS: no open findings and all acceptance criteria pass and required checks pass
    DOCS --> PRESENT
    PRESENT --> MERGE: G2 accept and CONTAINER passed (if opened)
    PRESENT --> SPEC: G2 revise (requirements)
    PRESENT --> BUILD: G2 revise (implementation)
    MERGE --> DONE: PR merged
    DONE --> ARCHIVED: via archive
    ARCHIVED --> [*]
```

| From | To | Requires (all of) |
|---|---|---|
| SPEC | PLAN | `gate:G1` — G1 accept |
| VERIFY | BUILD | `findings_open` — findings open |
| VERIFY | DOCS | `findings_closed` — no open findings; `criteria_pass` — all acceptance criteria pass; `checks_pass` — required checks pass |
| PRESENT | MERGE | `gate:G2` — G2 accept; `gate_if_opened:CONTAINER` — CONTAINER passed (if opened) |
| PRESENT | SPEC | `gate_revise:G2/requirements` — G2 revise (requirements) |
| PRESENT | BUILD | `gate_revise:G2/implementation` — G2 revise (implementation) |
| MERGE | DONE | `pr_merged` — PR merged |

#### Bug

```mermaid
stateDiagram-v2
    [*] --> INTAKE
    INTAKE --> REPRO
    REPRO --> BUILD: severity critical or high
    REPRO --> BUILD: G1 accept
    BUILD --> VERIFY
    VERIFY --> BUILD: findings open
    VERIFY --> PRESENT: no open findings and all acceptance criteria pass and required checks pass
    PRESENT --> MERGE: G2 accept and CONTAINER passed (if opened)
    PRESENT --> BUILD: G2 revise
    MERGE --> DONE: PR merged
    DONE --> ARCHIVED: via archive
    ARCHIVED --> [*]
```

| From | To | Requires (all of) |
|---|---|---|
| REPRO | BUILD | `field_in:severity=critical,high` — severity critical or high |
| REPRO | BUILD | `gate:G1` — G1 accept |
| VERIFY | BUILD | `findings_open` — findings open |
| VERIFY | PRESENT | `findings_closed` — no open findings; `criteria_pass` — all acceptance criteria pass; `checks_pass` — required checks pass |
| PRESENT | MERGE | `gate:G2` — G2 accept; `gate_if_opened:CONTAINER` — CONTAINER passed (if opened) |
| PRESENT | BUILD | `gate_revise:G2` — G2 revise |
| MERGE | DONE | `pr_merged` — PR merged |

#### Chore

```mermaid
stateDiagram-v2
    [*] --> INTAKE
    INTAKE --> BUILD
    BUILD --> VERIFY
    VERIFY --> BUILD: findings open
    VERIFY --> PRESENT: no open findings and required checks pass
    PRESENT --> MERGE: G2 accept and CONTAINER passed (if opened)
    PRESENT --> BUILD: G2 revise
    MERGE --> DONE: PR merged
    DONE --> ARCHIVED: via archive
    ARCHIVED --> [*]
```

| From | To | Requires (all of) |
|---|---|---|
| VERIFY | BUILD | `findings_open` — findings open |
| VERIFY | PRESENT | `findings_closed` — no open findings; `checks_pass` — required checks pass |
| PRESENT | MERGE | `gate:G2` — G2 accept; `gate_if_opened:CONTAINER` — CONTAINER passed (if opened) |
| PRESENT | BUILD | `gate_revise:G2` — G2 revise |
| MERGE | DONE | `pr_merged` — PR merged |

#### Refactor

```mermaid
stateDiagram-v2
    [*] --> INTAKE
    INTAKE --> PLAN
    PLAN --> BUILD
    BUILD --> VERIFY
    VERIFY --> BUILD: findings open
    VERIFY --> PRESENT: no open findings and required checks pass
    PRESENT --> MERGE: G2 accept and CONTAINER passed (if opened)
    PRESENT --> BUILD: G2 revise
    MERGE --> DONE: PR merged
    DONE --> ARCHIVED: via archive
    ARCHIVED --> [*]
```

| From | To | Requires (all of) |
|---|---|---|
| VERIFY | BUILD | `findings_open` — findings open |
| VERIFY | PRESENT | `findings_closed` — no open findings; `checks_pass` — required checks pass |
| PRESENT | MERGE | `gate:G2` — G2 accept; `gate_if_opened:CONTAINER` — CONTAINER passed (if opened) |
| PRESENT | BUILD | `gate_revise:G2` — G2 revise |
| MERGE | DONE | `pr_merged` — PR merged |

#### Spike

```mermaid
stateDiagram-v2
    [*] --> INTAKE
    INTAKE --> RESEARCH
    RESEARCH --> PRESENT
    PRESENT --> DONE: G2 accept
    PRESENT --> RESEARCH: G2 revise
    DONE --> ARCHIVED: via archive
    ARCHIVED --> [*]
```

| From | To | Requires (all of) |
|---|---|---|
| PRESENT | DONE | `gate:G2` — G2 accept |
| PRESENT | RESEARCH | `gate_revise:G2` — G2 revise |

#### Security finding

```mermaid
stateDiagram-v2
    [*] --> OPEN
    OPEN --> MITIGATING: RESPONSE ruled mitigate
    OPEN --> AVOIDING: RESPONSE ruled avoid
    OPEN --> ACCEPTED: RESPONSE ruled accept
    OPEN --> SHARED: RESPONSE ruled share
    OPEN --> TRANSFERRED: RESPONSE ruled transfer
    OPEN --> CLOSED: NOT_A_RISK accept
    MITIGATING --> VERIFYING: fix or removal merged
    AVOIDING --> VERIFYING: fix or removal merged
    VERIFYING --> OPEN: Auditor re-check fails
    VERIFYING --> CLOSED: Auditor re-check passes and RESIDUAL accept
    ACCEPTED --> OPEN: review date passed
    SHARED --> OPEN: review date passed
    TRANSFERRED --> OPEN: review date passed
    MITIGATING --> OPEN: new RESPONSE gate opened
    AVOIDING --> OPEN: new RESPONSE gate opened
    ACCEPTED --> OPEN: new RESPONSE gate opened
    SHARED --> OPEN: new RESPONSE gate opened
    TRANSFERRED --> OPEN: new RESPONSE gate opened
    CLOSED --> ARCHIVED: via archive
    ARCHIVED --> [*]
```

This type cannot be parked and cannot be abandoned.

| From | To | Requires (all of) |
|---|---|---|
| OPEN | MITIGATING | `gate_ruled:RESPONSE=mitigate` — RESPONSE ruled mitigate |
| OPEN | AVOIDING | `gate_ruled:RESPONSE=avoid` — RESPONSE ruled avoid |
| OPEN | ACCEPTED | `gate_ruled:RESPONSE=accept` — RESPONSE ruled accept |
| OPEN | SHARED | `gate_ruled:RESPONSE=share` — RESPONSE ruled share |
| OPEN | TRANSFERRED | `gate_ruled:RESPONSE=transfer` — RESPONSE ruled transfer |
| OPEN | CLOSED | `gate:NOT_A_RISK` — NOT_A_RISK accept |
| MITIGATING | VERIFYING | `fix_merged` — fix or removal merged |
| AVOIDING | VERIFYING | `fix_merged` — fix or removal merged |
| VERIFYING | OPEN | `recheck_failed` — Auditor re-check fails |
| VERIFYING | CLOSED | `recheck_passed` — Auditor re-check passes; `gate:RESIDUAL` — RESIDUAL accept |
| ACCEPTED | OPEN | `review_due` — review date passed |
| SHARED | OPEN | `review_due` — review date passed |
| TRANSFERRED | OPEN | `review_due` — review date passed |
| MITIGATING | OPEN | `gate_pending:RESPONSE` — new RESPONSE gate opened |
| AVOIDING | OPEN | `gate_pending:RESPONSE` — new RESPONSE gate opened |
| ACCEPTED | OPEN | `gate_pending:RESPONSE` — new RESPONSE gate opened |
| SHARED | OPEN | `gate_pending:RESPONSE` — new RESPONSE gate opened |
| TRANSFERRED | OPEN | `gate_pending:RESPONSE` — new RESPONSE gate opened |

<!-- /generated:workflows -->

### 6.4 Archive

An item MAY be archived with `codersforge archive <ID>` from a state that has a
`via archive` transition: `DONE` or `ABANDONED`, and `CLOSED` for `SEC` items.
Any other state is refused (exit 2, `not_archivable`).

- Who: the orchestrator, the Presenter and the operator. Walls still apply, so
  only the operator archives a `SEC` item.
- What: the item's folder (`active/<ID>/` or `epics/<ID>/`) is rolled up into
  `archive/<ID>.md` and removed. The rollup has the item's front-matter (state
  `ARCHIVED`), its state history, gates, findings and insights, and every file
  text file from the folder in a fenced block. Any other file (a screenshot, say)
  is copied to `archive/<ID>.files/` and listed in the rollup with its size and
  SHA-256. A link, or a file over `limits.state_file_mb`, is refused (exit 5,
  `archive_link`, `archive_too_large`), never skipped.
- Record: a `state` event to `ARCHIVED` whose `data` adds `path` (the rollup),
  `was` (the old primary file) and `sha256` (of the rollup, which in turn lists
  the hash of every file kept beside it).
- Order: the rollup is written first, then the event, then the folder is
  removed. Running `archive` again after an interruption removes the folder if
  the rollup still matches its hash, and refuses (exit 5, `archive_altered`)
  otherwise, keeping the folder.
- An archived item is frozen: `rename`, `assign`, `gate open` and `move` are
  refused (`item_archived`). `reindex` never rewrites a rollup; it exits 5
  (`archive_damaged`) naming any that is missing or does not match its hash.
- `LEDGER.md` counts archived items instead of listing them.

---

## 7. Gates

### 7.1 Kinds

| Kind | On | Opened when | Rulings | Desk-only |
|---|---|---|---|---|
| `CHARTER` | project | Charter created or changed | accept, revise, reject | always |
| `WORKFLOW` | project | `config.yaml` `workflows` added or changed (§6.1) | accept, reject | always |
| `ONBOARD` | project | Draft charter from an existing codebase | accept, revise | no |
| `PACK` | project | Pack proposed or upgraded | accept, reject | always |
| `MCP` | project | MCP server added or upgraded | accept, reject | always |
| `G0` | epic | Epic feature map ready | accept, revise, reject | no |
| `G1` | feature, bug | Spec ready | accept, revise, reject | no |
| `DEP` | any item | New or upgraded dependency | accept, reject | no |
| `CONTAINER` | any item | Container image, Dockerfile or Compose change | accept (review passed), reject | no |
| `RESPONSE` | sec | A risk response is chosen or reconsidered (§7.4) | accept, avoid, mitigate, share, transfer (`note` always; `--review-by` for accept, share, transfer; `--party` for share, transfer) | always (every gate on a `sec` item) |
| `RESIDUAL` | sec | A fix or removal is verified and the remaining risk needs an owner | accept (`note` required), reject | always |
| `NOT_A_RISK` | sec | Assessment finds the finding is not a risk | false_positive, duplicate, not_applicable (`note` with the evidence; for a duplicate, the original `SEC-` ID), reject | always |
| `ESC` | any item | Loop exhausted, conflict, or out-of-scope request | accept, reject (`note` required: the direction) | no |
| `RUN` | any item | Before code from an external contribution is built or tested | accept (sandboxed run), reject | no |
| `G2` | feature, bug, chore, refactor, spike | Evaluation packet ready | accept, revise (with `--target requirements` or `implementation`), reject | no |
| `EPIC_REVIEW` | epic | Epic integration verified | accept, revise | no |

### 7.2 Rules

- Only the `operator` identity can rule a gate, except under a standing approval:
  a role may rule a gate with `--under NAME` when the approval covers its kind and
  ruling (and item type, if it names one), the item runs at `delegated` or
  `unattended`, and the gate is not desk-only. The ruling records the approval.
  `codersforge gate rule` MUST refuse any other caller (exit 2, `operator_only`).
- A desk-only gate MUST be refused when `channel` is `claude-app`, `slack`, `ntfy` or
  `forge` (exit 2, `desk_only`). `--channel` defaults to `tui` in the TUI's session
  and `console` otherwise.
- Desk-only is fixed when the gate opens and recorded in `gate_opened`. It is the
  "always" rows above plus `config.yaml` `notify.desk_only`, whose entries are `KIND`
  or `KIND-<severity>`. A project can add entries; it cannot remove the baseline.
- `revise` on G2 MUST carry `revise_target`; other kinds take no target.
- Rulings that need a `review_by` date (a UTC date after today), a `party` or a
  `note` MUST carry them (§7.1).
- Every gate on a `sec` item is desk-only, whatever its kind (`DEP`, `CONTAINER`,
  `ESC` and `RUN` included).
- A gate is ruled once. Re-deciding opens a new gate (`n + 1`). Only one gate of a
  kind can be open on an item (or the project) at a time.
- A gate authorizes one transition (§6). Moving through the same edge again needs a
  new gate.

### 7.3 Severity scale

`critical`, `high`, `medium`, `low`, aligned with CVSS v4.0 qualitative ratings
(9.0–10.0, 7.0–8.9, 4.0–6.9, 0.1–3.9). A vulnerability listed in CISA's Known
Exploited Vulnerabilities catalog is `critical` when `security.kev_is_critical`
is true. Deadlines come from `security.deadlines` (§11).

---


### 7.4 Security findings: risk responses

Security findings follow the risk responses of NIST SP 800-39, *Managing
Information Security Risk*: accept, avoid, mitigate, share or transfer. Every
decision on a finding is the operator's, at the desk.

| Response | State | Requires | Returns to `OPEN` when |
|---|---|---|---|
| Mitigate | `MITIGATING` → `VERIFYING` → `CLOSED` | `note`; closing needs the Auditor's re-check and a `RESIDUAL` accept | the re-check fails |
| Avoid (remove what creates the risk) | `AVOIDING` → `VERIFYING` → `CLOSED` | `note`; closing as for mitigate | the re-check fails |
| Accept | `ACCEPTED` | `note`, `review_by` | `review_by` passes |
| Share | `SHARED` | `note`, `review_by`, `party` | `review_by` passes |
| Transfer | `TRANSFERRED` | `note`, `review_by`, `party` | `review_by` passes |
| Not a risk (assessment, not a response) | `CLOSED` | `NOT_A_RISK` ruling and evidence | — |

A deferral is an acceptance with a `review_by` date and the planned treatment
in its note. Any response can be reconsidered: opening a new `RESPONSE` gate
lets the finding return to `OPEN`, where the new ruling takes it on. A finding
that will miss its deadline (§7.3) needs a `RESPONSE` ruling before the
deadline passes.

## 8. Messages

All inter-role communication goes through the orchestrator and is recorded as
events. No role addresses another role or the operator directly.

### 8.1 `msg` event data

| Field | Notes |
|---|---|
| `msg_id` | §3.2 |
| `from` | The team role the orchestrator is relaying for (`--from`). The event's `actor` is always `orchestrator` |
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

Each change after `sent` is a `msg_state` event. The orchestrator records
`delivered`; the recipient (pinned identity) records `acked` and `snoozed`, and
`snoozed` needs `--until` (a future time with a time zone). A snoozed message is
delivered again only after `until`.

A message to a pair §8.3 does not allow is still written, with `outcome:
blocked` and `reason: pair_denied`, and `codersforge msg send` then exits 2. An
`answer` with `--reply-to` must go from the original recipient back to its
sender, and records `outcome: answered`.

Limit: the orchestrator states `--from`. Once the SubagentStop hook records
each subagent's output (EPIC-0002), `--from` will be checked against it.

### 8.3 Allowed pairs

Enforced by `codersforge`. Any pair not listed is denied. `config.yaml` →
`messaging.pairs_remove` (entries `from>to`, e.g. `developer>test-engineer`) may only
**remove** allowed pairs, never add one:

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
  - on every call to a Codersforge MCP tool (`mcp__plugin_codersforge_<server>__<tool>`),
    remove any `teaim_identity` argument the caller supplied and add one holding
    the pinned role and session, the time and the call's `tool_use_id`, signed
    with HMAC-SHA256 under a per-session key over those, the tool name and a hash
    of the other arguments (teaimforge's signed identity, served by
    `codersforge-mcp`). The operator and intake are never signed.
- `codersforge` reads identity only from `CODERSFORGE_ROLE` (and the session from
  `CODERSFORGE_SESSION`, default `console`); the MCP server only from a valid signed
  identity field: a write needs a signature for exactly that call, at most 60
  seconds old and used once, or it is refused and recorded as
  `identity_rejected`, with reason `identity_missing`, `identity_invalid`,
  `identity_expired` or `identity_replayed` (the command line's `missing_identity`
  is a different refusal: no `CODERSFORGE_ROLE`); read-only tools run without one. Commands have no option that names an actor, and event data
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
  identity is the authoritative channel, and the `state` wall (§9.1) denies roles
  writes to agent definitions and settings.

### 9.1 Walls

| Wall | Restricted | Denied |
|---|---|---|
| `verifier` | verifier | Reading or writing `.codersforge/active/<ID>/notes/` while `<ID>` is in `VERIFY` (the Developer's notes). The Developer's messages never reach the Verifier (§8.3) |
| `auditor` | every role except security-auditor | Writing `.codersforge/security/` or `.codersforge/active/SEC-*/`; `codersforge new sec`, `rename`, `assign`, `finding add` and `finding resolve` on `SEC` items |
| `state` | every role | Reading `.codersforge/events.jsonl` (it holds every message), `migrations/` (copies of it) or `.git/` (its history); writing it, `.lock`, `.index.sqlite`, `LEDGER.md`, `insights/INSIGHTS.md`, `archive/`, `migrations/`, `.git/`, `.gitignore`, `config.yaml`, `.claude/`, `.mcp.json` or `~/.claude/` (agent definitions, settings, hooks and MCP servers change only through codersforge or an operator decision) |
| `team` | every agent with no Codersforge role | Reading or writing anything under `.codersforge/`. Added by the core to every team: another team's agents, and general-purpose agents such as `Explore`, stay out of Codersforge's state |
| `test-first` | test-engineer | The item's source changes until its acceptance tests are committed. Not enforced yet: it needs per-item branches (EPIC-0003) |

"Every role" includes the orchestrator and agents with no role (`Explore`,
another plugin's agents). The operator is never walled.

A denied read or write exits 2 with reason `wall` (§10.3) and writes a
`wall_violation` event. The `lane-guard` hook (PreToolUse, `codersforge hook
lane-guard`) applies the path rules to Read, Write, Edit, MultiEdit,
NotebookEdit, Glob, Grep and the paths a Bash command names; `codersforge`
applies the item rules itself.

Limits: a search (Glob, Grep) started above a walled folder is not blocked, and
a Bash command can reach a path without naming it. Each role's agent definition
keeps its tools narrow; the hook is the backstop, and every attempt is logged.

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
| `codersforge init [--project NAME]` | Create `.codersforge/` with a default `config.yaml` and an empty `events.jsonl`, make it a git repository of its own (a warning, not an error, if git is not installed), and add `/.codersforge/` to the product's `.gitignore`. The project name defaults to the directory name. Refuses (exit 2, `already_initialized`) if `.codersforge/` exists |
| `codersforge new <type> "<title>" [--epic ID] [--priority P] [--severity S] [--depends-on ID…]` | Allocate an ID, write `created`, create the primary file. `bug` and `sec` need `--severity`; other types refuse it. `--epic` must name an epic and `--depends-on` existing items (exit 3 if not) |
| `codersforge move <ID> <STATE> [--note …]` | Write `state` if §6 allows it, and update the front-matter; `PARKED` and `ABANDONED` need `--note` |
| `codersforge rename <ID> "<title>"` | Write `renamed` |
| `codersforge assign <ID> <role> [--task …]` | Write `assigned`. Only team roles (§9, not `orchestrator` or `operator`) take assignments |
| `codersforge gate open <KIND> [ID] --summary … [--option …]` | Write `gate_opened`. Item gates need the item ID; project gates take none (§7.1) |
| `codersforge gate rule <GATE-ID> <ruling> [--target …] [--note …] [--review-by …] [--party …] [--channel …] [--under APPROVAL]` | Write `gate_ruled`. The operator, or a role under a standing approval that covers the ruling (§7.2) |
| `codersforge gate list [--open] [--item ID]` | List gates as `GATE-ID — summary — on ID — title — status` |
| `codersforge finding add <ID> --severity S [--rule RULE-ID] [--at PLACE] "<summary>"` | Write `finding` on an open item. Only the Verifier, the Security Auditor and the operator raise findings; `--at` is a relative `path`, `path:line`, `path#anchor` or `path@mm:ss`, with no `..` and no spaces |
| `codersforge finding resolve <FINDING-ID> --how fixed\|accepted\|invalid` | Write `finding_resolved`, once, by the role that raised it or the operator (`verified_by`). Only the operator accepts, and Security Auditor findings are never accepted: they become `SEC` items with a risk response (§7.4) |
| `codersforge msg send --from <role> --to <role> --kind K [--priority P] [--reply-to MSG] "<body>"` | Orchestrator only; applies §8.3, recording a denied pair as blocked (exit 2) |
| `codersforge msg state <MSG-ID> delivered\|acked\|snoozed [--until …]` | Write `msg_state` (§8.2) |
| `codersforge insight add [--from ID] [--tag T…] "<summary>"` | Write `insight` with the next `INSIGHT-` ID. Tags are lower-case words joined by hyphens, at most 10 |
| `codersforge show <ID>` | An item with its gates, findings, insights, children (for an epic) and state history, or an insight. Read-only |
| `codersforge list [--type T] [--state S] [--epic ID] [--parent ID] [--open]` | List items in ID order (`--epic` and `--parent` both give an epic's items) as `ID — title — state — type`; `--open` keeps items not in a terminal state or `ABANDONED`. Read-only; served from `.index.sqlite`, which is rebuilt first whenever the log has changed |
| `codersforge ledger [--check]` | Regenerate `LEDGER.md` (needs you, in progress, planned, parked, done, abandoned, and a count of archived items) and `insights/INSIGHTS.md` from the log. `--check` regenerates them in memory and exits 2 (`ledger_stale`) if either file differs, hand edits included; it is read-only |
| `codersforge reindex` | Rebuild `.index.sqlite`, rewrite any front-matter `state` or `title` that disagrees with the log, and recreate missing item files from the log. Archive rollups are only checked: exit 5 (`archive_damaged`) if one is missing or altered |
| `codersforge archive <ID>` | Roll up a closed item into `archive/<ID>.md` and remove its folder (§6.4). Orchestrator, Presenter or operator |
| `codersforge migrate [--check]` | Operator only. Copy every file it will change into `migrations/<UTC time>/`, rewrite older events (same IDs and timestamps, fresh hash chain), item front-matter and `config.yaml` at the current versions, and write `migrated`. It also backs up and removes `lessons/LESSONS.md`, which `insights/INSIGHTS.md` replaced. Nothing older is not an error. Archive rollups are never rewritten. `--check` is read-only and exits 2 (`migration_needed`) naming what is older |
| `codersforge verify` | Validate `config.yaml` and check the event log's hash chain; exit 5 (`chain_broken`) at the first broken link |
| `codersforge backup [--to DIR] [--recipient KEY…]` | Operator only. Stream `.codersforge/` (git history included; `.lock`, `.index.sqlite` and `*.tmp` left out) through age into `DIR/<project>-<UTC time>.tar.gz.age`, mode 0600, encrypted to each age or SSH public key. `DIR` defaults to `backup.dir`, keys to `backup.recipients`; `DIR` MUST be outside the project. The archive ends with `BACKUP.json` (team, time, event count, last hash, SHA-256 of every file). Writes `backed_up`, which records whether the chain verified. Needs `age` (exit 3, `age_missing`) |
| `codersforge restore <ARCHIVE> --identity FILE` | Operator only. Refuses if `.codersforge/` exists. Decrypts into a private folder beside it, accepting only regular files under `state/`; checks every file against `BACKUP.json` and the log's hash chain against the recorded last hash (exit 5, `backup_invalid` or `backup_unreadable`); then moves it into place, adds the `.gitignore` entry, and writes `restored` |
| `codersforge hook charter` | SessionStart and SubagentStart hook entry point: gives every agent the core's charter, then Codersforge's own rules |
| `codersforge hook identity` | PreToolUse hook entry point: hook input on stdin, Claude Code hook output (or nothing) on stdout (§9) |
| `codersforge hook lane-guard` | PreToolUse hook entry point that applies the walls to file access (§9.1), and counts tool calls against an open run's budget; denies when it cannot read its input |
| `codersforge hook notify` | SessionStart and UserPromptSubmit hook entry point: shows what is waiting on the operator (`notify.about`) |
| `codersforge hook session-end` | SessionEnd hook entry point: removes the session's signing key |
| `codersforge notify send` | Send Slack (`notify.slack.webhook_env`) what it has not had yet; also runs after every writing command. `notify.quiet_hours` holds all but urgent ones; each delivery writes `notified` |
| `codersforge notify test` | Send a test message to Slack |
| `codersforge autonomy show [--item ID]` | The project's autonomy level (`supervised`, `gated`, `delegated`, `unattended`) and items held lower. Read-only |
| `codersforge autonomy set LEVEL [--item ID] [--channel …] [--note …]` | Change the level, or hold one item lower (`inherit` releases it). The orchestrator may only lower; only the operator raises, and only at the desk |
| `codersforge go <ID> [--to STATE] [--channel …] [--note …]` | Operator only. Let a supervised item make its next move, or only the named one. A supervised move without one is refused and escalated once |
| `codersforge run start [--replace]` | Orchestrator or operator. Open a run: park items whose escalations went unanswered past `escalation.park_after`, then return the work plan |
| `codersforge run status` | The open run, its budget (tool calls, minutes) and the work plan. Read-only |
| `codersforge run end done\|blocked\|budget\|error [--note …]` | Close the open run |
| `codersforge run due` | Exit 0 when an `unattended` team should wake (a signal since the last run, or `schedule.every`), 1 otherwise. Read-only |
| `codersforge inbox` | Everything waiting on the operator: gates to rule and open escalations. Read-only |
| `codersforge escalation raise <SUBJECT> --reason … [--item ID]` | Tell the operator the team is blocked on them, once per subject |
| `codersforge escalation resolve <ESC-ID> --note …` | Operator only. Close an escalation by hand |
| `codersforge budget report <ID> --tokens N` | Record tokens spent on an item. Past `limits.tokens_per_item` it warns, or under `limits.budget_mode: enforce` holds the item until the operator acts |
| `codersforge approval grant <NAME> --covers gate:KIND=RULING[@TYPE] --until DATE [--max N/PERIOD]` | Operator only, at the desk. A standing approval for items at `delegated` or `unattended`; never for desk-only gates or `sec` items. A role then rules a covered gate with `gate rule … --under NAME` |
| `codersforge approval revoke <NAME>` | Operator only. Ends an approval at once |
| `codersforge approval list` | Standing approvals and their use. Read-only |
| `codersforge approval use <ACTION> [--item ID]` | Ask before an action the team declares; Codersforge declares none yet |
| `codersforge signal post <SOURCE> <KIND> --summary … [--ref …]` | The `intake` role (cron, CI), the orchestrator or the operator. Report something from outside, as declared under `signals` in `config.yaml`: it becomes an item, an escalation or a wake-up |

Later epics add commands (`codersforge packs`, `codersforge import`, `codersforge portfolio`, …); each is
added to this table when it ships.

### 10.3 Exit codes

| Code | Meaning |
|---|---|
| 0 | Success |
| 1 | Usage error |
| 2 | Refused: invalid transition, lane or wall violation, missing identity, gate not ruled, desk-only from a remote channel, a secret in the record (`secret_in_record`) |
| 3 | Not found |
| 4 | Conflict: lock not acquired in time, or concurrent change |
| 5 | Data error: malformed event log or front-matter |
| 10 | Internal error |

With `--json`, errors are `{"error": {"code": <int>, "reason": "<word>", "detail": "<text>"}}`.

---

## 11. `config.yaml`

```yaml
schema: 3
project: example-web-app
autonomy: gated                 # supervised | gated | delegated | unattended
packs: {}                       # name: version (§12)
checks: {}                      # name: command
coverage_min_changed_lines: 80
limits:
  build_attempts: 5
  verify_cycles: 3
  tokens_per_item: 400000
  run_tool_calls: 500           # per run, counted by the lane-guard hook
  run_minutes: 120              # per run
  budget_mode: warn             # warn | enforce (stop team roles past a budget)
  state_file_mb: 5              # largest file .codersforge/ takes (archive, Write hook)
escalation:
  park_after: 24h               # an unanswered escalation parks its item
signals: {}                     # source: {kind: {becomes: item|escalate|wake, type: bug}}
schedule:
  every: null                   # e.g. 6h: how often an unattended team wakes
models:
  default: sonnet
  architect: opus
  verifier: opus
  security-auditor: opus
mcp: {}                         # see DESIGN §10A
messaging:
  pairs_remove: []              # from>to pairs to remove from the matrix (§8.3)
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
publish:                        # was forge: before schema 2; `codersforge migrate` renames it
  kind: none                    # none | github | forgejo
notify:
  about: [gate_opened, escalation]  # also budget_stopped, identity_rejected, run_ended, secret_rejected
  slack:
    webhook_env: null           # name of the environment variable holding the webhook URL
  quiet_hours: null             # e.g. 22:00-07:00: hold all but urgent notifications
  desk_only: []                 # added to the baseline (§7.2); entries KIND or KIND-severity
backup:
  recipients: []                # age (age1…) or SSH public keys that can decrypt backups
  dir: null                     # default folder for `codersforge backup`, outside the project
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
