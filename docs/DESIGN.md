# Codersforge — Design

| | |
|---|---|
| Status | Draft v0.2 — for review |
| Date | 2026-11-17 |
| Maintainer | Jacob Stauffer |
| Repo | `github.com/jknyght9/codersforge` |

Formats, schemas and the `codersforge` interface are specified in [CONTRACT.md](CONTRACT.md).

Codersforge is a Claude Code plugin that runs a gated, multi-agent product team:
it takes product and feature requirements, tracks them, builds, tests, verifies,
documents, and presents each result to the operator for evaluation. A companion
TUI shows the work and the agents live, so nothing important lives only in
Claude's chat output.

---

## 1. Goals and non-goals

**Goals**

1. Turn operator intent (product purpose, epics, feature requests, bugs) into
   merged, verified, documented changes with the operator deciding at defined gates.
2. Keep every agent in a lane that is **enforced** (identity, tool and MCP
   allowlists, hooks), not just described in a prompt.
3. Make the state of all work visible at all times, and reach the operator
   wherever they are when something needs them, without reading chat output.
4. Make the system — not the model — learn from operator feedback and verifier
   findings, measurably.
5. Treat security and elegance as continuous processes, built on NIST SSDF
   (SP 800-218), covering code, dependencies and infrastructure.
6. Be one product-development system for any number of projects, in any
   stack: a stack-neutral core, with stack-specific behavior in approved packs.
7. Publish progress to GitHub / Forgejo so others can follow the product.

**Non-goals (v1)**

- Not a general project-management tool for humans; humans interact as operator,
  contributors, or outside issue filers.
- Not autonomous release to production. Merge and release stay operator actions.
- Not a replacement for deterministic scanners: tools detect, agents judge.

---

## 2. Design principles

1. **Files are the record; events are the signal.** Every role reads its inputs
   from disk and writes its outputs to disk, so a fresh agent can resume any item.
   Hand-offs are driven by events, never by someone noticing a changed file (§8A).
2. **State changes go through one door.** Only `codersforge` changes state. It validates
   the change and appends an event. Generated views are never hand-edited.
3. **One relay.** The operator talks to the orchestrator; the orchestrator talks
   to the agents. Every message is logged; the orchestrator relays but does not
   decide (§8A).
4. **Identity is pinned, not claimed.** Each role runs with a fixed identity that
   `codersforge`, the MCP server and hooks read from the environment, never from arguments.
5. **Lanes and walls are enforced in code.** Tool and MCP allowlists per role;
   hooks deny out-of-lane writes and unsafe git commands; `codersforge` refuses and logs
   any read across a wall.
6. **Nothing grades its own work.** Acceptance tests are written blind to the
   implementation; verification and security auditing are done by separate roles
   whose independence is enforced, not assumed.
7. **Least privilege, approved by the operator.** Anything that grants access or
   changes the rules — dependencies, MCP servers, packs, containers, charter
   changes, risk acceptances — passes a gate.
8. **Every loop is bounded.** Max iterations, then escalate to the operator.
9. **The operator decides at gates; everything between runs unattended**
   (default autonomy: gated).
10. **Surface what matters; name things in full.** What needs the operator goes
    to one place (NEEDS YOU) and to their phone, not into scrollback. Every
    reference is `ID — title — path`, never a bare ID.
11. **Instructions are soft, checks are hard.** Any rule that can become a lint
    rule, test or hook does.
12. **Stack-neutral core.** The core knows no language, framework or database;
    packs carry stack knowledge.
13. **Security and elegance are continuous.** Every change is checked, and the
    whole codebase is swept on a schedule; findings carry deadlines.

---

## 3. Work hierarchy and item types

```mermaid
flowchart TD
    P["Product<br/>(charter)"] -->|"has many"| E["Epic<br/>an outcome spanning several PRs"]
    E -->|"has many"| F["Feature<br/>one PR, vertically sliced,<br/>independently verifiable"]
    P -.->|"may also have"| S["Feature without an epic<br/>(small fixes)"]
    F -->|"has many"| T["Task<br/>a step the Architect plans<br/>inside a feature"]
    S -->|"has many"| T
    T:::task
    classDef task stroke-dasharray: 4 3
```

Tasks (dashed) are not tracked as records of their own; they live in the
feature's `tasks.md`.

- Features may exist without an epic (small fixes).
- **Release / milestone** is a tag on items, orthogonal to the hierarchy.

### Item types

| Type | Prefix | Pipeline | Output |
|---|---|---|---|
| Epic | `EPIC-` | Epic workflow (§6.1) | Merged set of features + epic review |
| Feature | `FEAT-` | Full feature pipeline (§6.2) | PR |
| Bug | `BUG-` | Reproduce (failing test) → fix → verify | PR |
| Chore | `CHORE-` | Build → verify | PR |
| Refactor | `REFAC-` | Plan → build → verify, behavior unchanged, existing tests untouched | PR |
| Spike | `SPIKE-` | Time-boxed research, no merge | Decision record or finding |
| Security finding | `SEC-` | Raised by the Security Auditor; the operator chooses a NIST SP 800-39 risk response (accept, avoid, mitigate, share, transfer); never parked or abandoned | Remediation PR with residual-risk acceptance, a dated acceptance, share or transfer, or a recorded "not a risk" assessment |

Other identifiers: `RULE-` (charter rules), `ADR-` (decision records),
`INSIGHT-` (learning ledger), `GATE` events reference the item they gate.

**ID scheme:** flat, global, zero-padded per prefix (`FEAT-0123`), assigned by
`codersforge` and never reused. Items can move between epics without renaming. Every ID
has a mandatory short title.

---

## 4. The charter — capturing purpose, rules, and look and feel

Created by `/codersforge:charter` (operator interview) for a new product, or
drafted by `/codersforge:onboard` for an existing codebase (§17).

```
.codersforge/charter/
  PRODUCT.md        purpose, users, problems solved, non-goals, success measures
  RULES.md          numbered hard rules (RULE-0001 …), each with rationale and enforcement
  CONVENTIONS.md    code style, layout, naming, error handling, test style
  DESIGN.md         look and feel: design tokens, typography, spacing, accessibility, voice
  templates/        golden reference components and files to imitate
  GLOSSARY.md       domain terms, so every agent names things the same way
```

**Rule format** (`RULES.md`):

```markdown
### RULE-0007 — No secrets in browser storage
- Rationale: localStorage/sessionStorage are readable by any injected script.
- Applies to: frontend
- Enforcement: lint (eslint-plugin-no-secrets + custom rule), verifier checklist
- Added: 2026-11-17 (operator) · Source: INSIGHT-0012 — Token persisted in localStorage
```

**Precedence when sources conflict:** RULES > PRODUCT/DESIGN > CONVENTIONS > item spec.
An agent that finds a conflict escalates instead of choosing.

**Change control:** charter files are writable only through a charter-change
proposal that the operator approves (gate `CHARTER`). Hooks deny direct edits by
any role.

**Templates over prose:** `templates/` holds real files (e.g. a reference React
component, a reference API route, a reference test). Agents copy patterns from
working examples far more reliably than from descriptions.

---

## 5. Roles and lanes

The orchestrator is the main Claude Code session driven by `/codersforge:*`
commands. All other roles are subagents with explicit tool allowlists, write
paths and context manifests.

| Role | Purpose / definition of done | Reads (context manifest) | May write | May not |
|---|---|---|---|---|
| **Orchestrator** | Route work, advance state via `codersforge`, enforce limits, escalate | `codersforge` index, item front-matter, config | via `codersforge` only | Source, tests, charter |
| **Product Analyst** | Epic briefs and feature specs with numbered acceptance criteria (Given/When/Then), non-goals, open questions | Charter, epic, intake request, glossary | `epic.md`, `spec.md` | Source |
| **Architect** | Plan, ordered tasks, interfaces, test strategy, ADRs, epic feature map | Charter, capability docs, ADRs, spec | `plan.md`, `tasks.md`, `docs/adr/` | Source (read-only) |
| **Test Engineer** | ≥1 failing acceptance test per criterion, written blind to implementation | Spec, conventions, test templates, test data | `tests/acceptance/**`, `tests/e2e/**` | Source |
| **Developer** | Implement tasks on the feature branch, unit tests, all checks green | Spec, plan, current task, conventions, templates, relevant capability docs, relevant insights | `src/**`, `tests/unit/**`, commits on feature branch | Acceptance/e2e tests, charter, push, merge, main |
| **Verifier** | Per-criterion pass/fail with evidence; correctness, security and rule-compliance review of the diff | Spec, diff, test/check output, applicable RULEs | `verification.md` | Any source or test (read + run only) |
| **Data Analyst** | Data contracts (schemas, models, migrations) review; realistic test/seed data; process metrics, retrospectives, insight-promotion proposals | Spec/plan (when data is touched), event log, insights | `tests/fixtures/**`, `docs/data/**`, `.codersforge/retros/**`, insight proposals | Source logic |
| **Tech Writer** | Capability docs, user docs, changelog updated from spec + diff | Spec, diff, existing docs | `docs/**` (not `docs/adr`), `CHANGELOG.md` | Source, tests |
| **Presenter** | Evaluation packet; archive rollup on close; draft PR | All item artifacts, metrics | `eval-packet.md`, archive file, PR (draft) | Merge |
| **Security Auditor** (CISO function) | Scheduled and event-driven review of the whole codebase and dependencies; triage scanner output; create `SEC-` findings and remediation items; re-verify fixes; propose security rules | Whole repo (read-only), scanner results, SBOM, advisories, RULEs, threat model | `.codersforge/security/**`, `SEC-` findings and items via `codersforge` | Any source, test or charter file; closing its own findings without re-verification |

The Security Auditor reports to the operator, not the orchestrator: no other role
can close, downgrade or suppress its findings. Every decision on a finding is a
desk-only operator ruling: a NIST SP 800-39 risk response, a residual-risk
acceptance after Auditor re-verification, or an assessment that it is not a
risk (CONTRACT §7.4). Findings are never parked or abandoned.

**Model per role** is the `model:` line in the role's agent file (`inherit`,
`sonnet`, `opus`, `haiku`, `fable` or a full model ID); `config.yaml` cannot
change it. Suggested defaults: Opus for Architect, Verifier and Security
Auditor; Sonnet for Developer, Test Engineer, Tech Writer, Product Analyst and
Data Analyst; a small model for Presenter formatting. Roles can later point to
local models.

**Context manifests** are part of each agent definition. They make "why did the
agent do that" answerable: it is whatever it was given.

---

## 5A. Commands

Slash commands are what the operator types in Claude Code; each maps to roles,
`codersforge` calls and gates. All of them run in the orchestrator session.

| Command | Purpose | Roles invoked | `codersforge` calls | Gates it can open |
|---|---|---|---|---|
| `/codersforge:init` | Set up `.codersforge/` in a repo | — | `codersforge init` | — |
| `/codersforge:onboard` | Map an existing codebase; draft charter; propose packs and servers | Architect (explorer), Data Analyst, Security Auditor | `codersforge new`, `codersforge gate open` | ONBOARD, PACK, MCP, CHARTER |
| `/codersforge:charter` | Create or change the charter through an interview | Product Analyst | `codersforge gate open` | CHARTER |
| `/codersforge:intake "<request>"` | Turn a request into an epic or item | Product Analyst | `codersforge new` | — |
| `/codersforge:run [ID]` | Advance the next ready item, or a given one, until it reaches a gate | Per workflow (§6) | `codersforge move`, `codersforge assign`, `codersforge msg`, `codersforge finding` | G0, G1, G2, DEP, CONTAINER, ESC |
| `/codersforge:status [ID]` | Snapshot: what needs the operator, what is in flight | — | `codersforge list`, `codersforge gate list` | — |
| `/codersforge:rollup` | What changed since the operator last asked | — | events since a watermark | — |
| `/codersforge:decide [GATE]` | Walk open gates one at a time and record rulings | — | `codersforge gate rule` | — |
| `/codersforge:approve <GATE> [note]` | Accept one gate | — | `codersforge gate rule … accept` | — |
| `/codersforge:revise <GATE> <requirements\|implementation> <note>` | Send an item back | — | `codersforge gate rule … revise` | — |
| `/codersforge:resume` | Rebuild state from the event log after a crash and continue | — | `codersforge reindex` | — |
| `/codersforge:audit` | Security sweep (normally scheduled, headless) | Security Auditor | `codersforge new SEC`, `codersforge finding` | RESPONSE |
| `/codersforge:quality-sweep` | Quality sweep (normally scheduled, headless) | Architect | `codersforge new REFAC` | — |
| `/codersforge:packs [detect\|upgrade]` | Propose packs or pack upgrades | Architect | `codersforge gate open` | PACK, MCP |
| `/codersforge:import <adapter>` | Bring in work from a forge or markdown ledgers | — | `codersforge import` | — |
| `/codersforge:console` | Start the long-running console session (watcher, notifications, remote rulings) | — | — | — |
| `/codersforge:portfolio` | Cross-project view of packs, servers and pending gates | — | `codersforge portfolio` | — |

The TUI's operator actions call the same `codersforge` commands.

---

## 6. Workflows

### 6.1 Epic workflow

```mermaid
flowchart LR
    I[Epic intake] --> B[Epic brief]
    B --> BD[Breakdown:<br/>feature map]
    BD --> G0{{"G0<br/>operator approves<br/>feature map"}}
    G0 -->|accept| RUN["Features run §6.2<br/>(in parallel where<br/>dependencies allow)"]
    G0 -->|revise| BD
    RUN --> IV[Integration verify]
    IV -->|fails| RUN
    IV --> ER{{"Epic review<br/>operator"}}
    ER -->|accept| RU[Roll up and archive]
    ER -->|revise: re-plan| BD
```

- **Epic brief** (Product Analyst): goal, problem, scope, non-goals, epic-level
  success criteria, open questions.
- **Breakdown** (Product Analyst + Architect, Data Analyst if data is involved):
  feature stubs with one-line goals, dependency graph, sequencing, cross-feature
  interfaces, ADRs.
- **Re-planning:** adding, cutting or splitting features is a feature-map change
  and goes back through G0.
- **Integration verify** (Verifier): epic success criteria against the merged
  whole — features passing individually does not prove they compose.

### 6.2 Feature workflow

```mermaid
flowchart LR
    IN[Intake] --> SP[Spec]
    SP <-->|clarify| Q([Operator questions])
    SP --> G1{{"G1<br/>approve spec"}}
    G1 -->|accept| PL[Plan]
    G1 -->|revise| SP
    PL --> TF[Tests first]
    TF --> BU[Build]
    BU --> VE[Verify]
    VE -->|"findings (max 3 cycles)"| BU
    VE -->|"cycles exhausted"| ESC{{ESC}}
    VE --> DO[Docs]
    DO --> PR[Present]
    PR --> G2{{"G2<br/>evaluate"}}
    G2 -->|"revise: requirements"| SP
    G2 -->|"revise: implementation"| BU
    G2 -->|accept| ME["Merge<br/>(operator)"]
    ME --> AR[Archive]
```

### 6.3 Other item types

| Type | Stages |
|---|---|
| Bug | INTAKE → REPRO (Test Engineer writes failing test; G1 unless severity is Critical or High) → BUILD → VERIFY → PRESENT → G2 |
| Chore | INTAKE → BUILD → VERIFY → PRESENT → G2 |
| Refactor | INTAKE → PLAN → BUILD → VERIFY (existing tests unchanged and passing) → PRESENT → G2 |
| Spike | INTAKE → RESEARCH (time-boxed) → FINDING/ADR → G2 (accept finding) |

### 6.4 Gates

| Gate | When | Operator decides |
|---|---|---|
| CHARTER | Charter created or changed | Approve / amend |
| ONBOARD | Draft charter from existing codebase | Confirm each inferred item |
| G0 | Epic feature map | Approve / reshape |
| G1 | Feature spec | Approve / answer questions / reshape |
| DEP | Developer wants a new dependency | Approve / deny |
| PACK | A stack pack is proposed, or a new pack version | Approve / reject / edit what it adds |
| MCP | An MCP server is added or upgraded | Approve / reject / change role scoping |
| CONTAINER | A container image, Dockerfile or Compose file is added or changed | Review report must pass, or each failing check must become a `SEC-` finding with a desk-only risk response, before G2 / merge |
| RESPONSE | A security finding needs a risk response, or a response is reconsidered | Accept, avoid, mitigate, share or transfer (NIST SP 800-39). Accept, share and transfer carry a **review date** (the finding returns for review); share and transfer name the party. Always desk-only |
| RESIDUAL | A mitigated or avoided finding is re-verified | Operator accepts the remaining risk before the finding closes. Desk-only |
| NOT_A_RISK | Assessment finds a finding is a false positive, a duplicate or not applicable | Ruled with the evidence. Desk-only |
| ESC | Any loop exhausted or conflict found | Direct the next step |
| RUN | Before any agent builds or tests code from an external contribution | Approve a sandboxed run / reject |
| G2 | Evaluation packet | Accept / revise (requirements or implementation) / reject |
| MERGE | After G2 accept | Merge (operator action) |

### 6.5 Autonomy levels

| Level | Behavior |
|---|---|
| supervised | Pause after every stage |
| **gated (default)** | Pause only at gates in §6.4 |
| unattended | Run until a gate that cannot be skipped (DEP, ESC, G2, MERGE, CHARTER) |

Set per project; overridable per item.

---

## 7. Loops and limits

| Loop | Participants | Limit | On exhaustion |
|---|---|---|---|
| Inner build | Developer ↔ checks | `limits.build_attempts` per task (default 5) | ESC |
| Verify / fix | Verifier ↔ Developer | `limits.verify_cycles` (default 3) | ESC with open findings |
| No-progress detector | Orchestrator | Same finding twice in a row | ESC early |
| Clarification | Product Analyst ↔ operator | Before G1 only | — |
| Revision | Operator → SPEC or BUILD | Unlimited, each round logged | — |
| Flaky test | Verifier | 1 rerun; flagged | Recorded as finding, not failure |
| Token budget | Orchestrator | `limits.tokens_per_item` | Warn at 80 %, ESC at 100 % |

---

## 8. State and data model

### 8.1 Layout

```
.codersforge/
  config.yaml                 project config (§13)
  charter/                    §4
  events.jsonl                append-only event log — the source of truth
  epics/EPIC-0007/epic.md     brief + feature map (while open)
  active/FEAT-0123/           working artifacts for an open item
    spec.md  plan.md  tasks.md  verification.md  eval-packet.md  notes/
  archive/FEAT-0123.md        one rolled-up record per closed item
  archive/EPIC-0007.md
  insights/INSIGHTS.md          learning ledger (§9)
  retros/                     Data Analyst retrospectives
  LEDGER.md                   GENERATED — planned / in progress / done
  .index.sqlite               GENERATED cache, rebuilt from events
```

**`.codersforge/` is never committed.** It holds internal deliberations, agent
messages and security research, so it stays on the operator's machine: `codersforge init`
adds it to `.gitignore`, and `secret-guard` blocks any attempt to stage it. What
the outside world sees is published deliberately through forge sync (§14):
issues, PRs, release notes and — only after a fix ships — security advisories.
See §8.7 for backups.

### 8.2 Event format (`events.jsonl`, schema v1)

```json
{"v":1,"ts":"2026-11-17T21:04:11Z","id":"evt_01J…","item":"FEAT-0123","title":"Cleanup UI panel",
 "type":"state","from":"BUILD","to":"VERIFY","actor":"orchestrator","session":"…","note":"tasks 5/5 done"}
```

Event types: `created`, `state`, `assigned`, `gate_opened`, `gate_ruled`,
`finding`, `insight`, `check_run`, `agent_start`, `agent_stop`, `tool_use`,
`commit`, `pr`, `sync`, `budget`. Every event carries `item` **and** `title`, so
any consumer can render `ID — title` without a lookup.

`tool_use`/`agent_*` events are written by hooks (§10); all others by `codersforge`.

### 8.3 Item front-matter (`spec.md`)

```yaml
---
schema: 1
id: FEAT-0123
title: Cleanup UI panel
type: feature
epic: EPIC-0007            # optional
state: BUILD               # mirror of the event log; codersforge rewrites it
priority: normal
release: v0.4
depends_on: [FEAT-0110]
rules: [RULE-0007]         # applicable rules the Verifier must check
created: 2026-11-17
---
```

### 8.4 The `codersforge` CLI

The only writer of state. Agents and the TUI call it; hooks block direct edits
to `events.jsonl`, `LEDGER.md` and front-matter `state:`.

```
codersforge new feature "Cleanup UI panel" --epic EPIC-0007
codersforge move FEAT-0123 VERIFY            # validates the transition table
codersforge gate open FEAT-0123 G2
codersforge gate rule FEAT-0123 G2 accept --note "…"
codersforge finding add FEAT-0123 --severity high --rule RULE-0007 --at src/ui/panel.tsx:88 "…"
codersforge insight add --from FEAT-0123 "…"
codersforge show FEAT-0123                   # ID — title — path, state, history
codersforge ledger                           # regenerate LEDGER.md
codersforge reindex                          # rebuild .index.sqlite from events
codersforge archive FEAT-0123                # rollup + remove active folder
```

### 8.5 Growth control

- Only open items have folders; a closed item is one archive file of a few KB
  (final spec, AC results, decisions, PR/commit links). Backups keep the originals (§8.7).
- Durable knowledge goes to `docs/capabilities/*.md` and ADRs, so agents read the
  current system, not item history.
- Agents never load the archive wholesale; they query the index.

### 8.6 Versioning

`schema:` in front-matter and `v:` in events from day one. `codersforge migrate`
upgrades older `.codersforge/` trees.

---

### 8.7 Private state: protected, but with git's benefits

`.codersforge/` holds the project's deliberations, decisions, research and
security work. None of it may become material that is used against the author —
for example, a decision history mined to build a copycat product. It still needs
history, tamper evidence, backups and access from more than one machine.

| Protection | How |
|---|---|
| Never in the product repository | `.gitignore` entry from `codersforge init`; `secret-guard` blocks staging it (§8.1) |
| Its own git repository | `codersforge init` makes `.codersforge/` a separate git repo, giving history and diffs |
| Encrypted before it leaves the machine | The state repo's remote is end-to-end encrypted (e.g. `git-remote-gcrypt`): the server holds only ciphertext, including file names and history, so neither the host nor anyone who breaches it can read it |
| Remote the operator controls | A self-hosted forge or other private remote; never the product's public forge |
| Tamper evidence | Every event carries the hash of the previous event (§5 of CONTRACT); `codersforge verify` checks the chain. State-repo commits are signed |
| Proof of authorship | Optional: the chain head is periodically timestamped (RFC 3161 or OpenTimestamps), proving the history existed at that time without revealing any of it |
| Backups | `codersforge backup` writes an age-encrypted archive to a location the operator chooses; `codersforge restore` verifies the chain after restoring. Scheduled, and automatic before migrations and imports |
| Publishing is the exception | Only what forge sync sends, after the sanitization filter: issues, PRs, release notes, and security advisories after the fix ships (§14) |

What this does not cover: published code is Apache-2.0, so anyone may fork and
build on it, keeping the NOTICE attribution. Keeping deliberations private
protects the author's reasoning and roadmap; protecting the product's identity
against imitators is the job of its name and trademark.

---

## 8A. Coordination and messaging — no operator "bumps"

Files are the record, not the signal. Nothing in Codersforge waits for someone to
notice a changed file; every hand-off is driven by an event.

### Within a run: the orchestrator loop

The orchestrator invokes a role, the role returns, and the orchestrator reads the
output and moves to the next step at once. No polling, no bump. A
`SubagentStop` hook (`artifact-check`) confirms the required output exists
before the loop continues.

```mermaid
sequenceDiagram
    participant O as Orchestrator
    participant R as Role (subagent)
    participant H as artifact-check hook
    participant CF as codersforge
    O->>CF: assign FEAT-0123 to developer
    O->>R: invoke with context manifest
    R-->>H: SubagentStop
    H->>H: required output present?
    H-->>O: ok
    R-->>O: result
    O->>CF: move FEAT-0123 BUILD to VERIFY
    O->>O: next role, immediately
```

### Across runs and sessions: wake-ups

| Trigger | Wakes |
|---|---|
| Operator ruling recorded (TUI, Claude app, ntfy, forge) | The console session resumes the item at once |
| Headless audit or sweep writes findings | Console session notified; Critical/High preempt the queue |
| CI result or forge event (PR review, new issue) | Console session via the sync adapter |
| Dependency of a waiting item reaches DONE | Orchestrator starts the waiting item |

Mechanism: the console session watches `events.jsonl` (file watch, or launchd
`WatchPaths` on macOS, a systemd path unit on Linux) and reacts to the event types it cares about.
Headless runs are started by the same watcher when no console is running.

```mermaid
flowchart LR
    subgraph SRC[Event sources]
        R1[Operator ruling<br/>TUI / Claude app / ntfy / forge]
        R2[Headless audit<br/>or sweep]
        R3[CI result or<br/>forge event]
        R4[Dependency<br/>reaches DONE]
    end
    R1 & R2 & R3 & R4 --> EV[(events.jsonl)]
    EV --> W[Watcher]
    W -->|console running| CS[Console session<br/>resumes the item]
    W -->|no console| HL[Headless run<br/>started]
```

### Agent-to-agent messages — the orchestrator is the only relay

Hub and spoke: **the operator talks to the orchestrator; the orchestrator talks to
the agents.** No agent addresses another agent or the operator directly.

```mermaid
flowchart TB
    OP((Operator)) <--> ORC[Orchestrator<br/>single relay]
    ORC --> LOG[(events.jsonl<br/>every message)]
    ORC <--> PA[Product Analyst]
    ORC <--> AR[Architect]
    ORC <--> TE[Test Engineer]
    ORC <--> DEV[Developer]
    ORC <--> VER[Verifier]
    ORC <--> DA[Data Analyst]
    ORC <--> TW[Tech Writer]
    ORC <--> PR[Presenter]
    SA[Security Auditor] -->|findings only| ORC
```

```mermaid
sequenceDiagram
    participant D as Developer
    participant O as Orchestrator
    participant CF as codersforge (pairs matrix)
    participant A as Architect
    participant OP as Operator
    D->>O: question for architect
    O->>CF: msg send (from = pinned developer)
    CF-->>O: allowed, logged
    alt answer already in spec / plan / charter
        O-->>D: answered
    else changes scope or an approved decision
        O->>OP: ESC gate
    else relay
        O->>A: delivered on next invocation
        A-->>O: answer
        O->>CF: msg send, msg_state acked
        O-->>D: answer delivered
    end
```

1. A role that needs something from another role ends its turn with a typed
   request (`question`, `finding`, `proposal`, `handoff`) addressed to that role.
2. The orchestrator records it (`msg` event: from, to, item, type, body) and
   then, by policy:
   - **relays** it — the recipient gets it as part of its next invocation;
   - **answers** it from the spec, plan or charter when the answer is already there;
   - **blocks** it if the pair is not allowed (below) — logged as blocked; or
   - **escalates** it to the operator as an ESC gate when it would change scope,
     a decision already approved, or anything outside the item's spec.
3. The reply comes back the same way. Every hop is an event, visible in the TUI.

**The orchestrator relays, it does not decide.** It cannot approve scope
changes, rule on gates or settle a disagreement between roles on substance;
those go to the operator.

**The allowed-pairs matrix is enforced by `codersforge`, not by the orchestrator's
judgment**, so even the orchestrator cannot relay a blocked message:

| From → To | Allowed | Why |
|---|---|---|
| Product Analyst ↔ Architect | Yes | Planning debate improves specs and feature maps |
| Architect ↔ Developer | Yes | Plan clarifications |
| Developer → Test Engineer | Questions about intent only | Tests stay blind to the implementation |
| Data Analyst ↔ Architect, Developer | Yes | Data contracts and migrations |
| Verifier → Developer | Findings only | One-way: keeps verification independent |
| Developer → Verifier | **No** | The Developer cannot argue its case to its grader |
| Security Auditor → anyone | Findings only | One-way; reports to the operator |
| Anyone → Security Auditor | **No** | Independence |
| Any role → operator | **Only via the orchestrator**, as a gate or ESC | One voice to the operator; NEEDS YOU stays the single place to look |

### Pinned role identity

Identity comes from Claude Code, not from the agent. Hook input for every tool
call made inside a subagent carries `agent_id` and `agent_type` (the subagent's
name), set by Claude Code itself; calls from the main session carry neither.

- **`identity` hook (PreToolUse, all tools).** Reads `agent_type` from the hook
  input (absent = `orchestrator`) and:
  - for `codersforge` commands run through Bash, rewrites the command to run with
    `CODERSFORGE_ROLE=<agent_type>` and denies any command that sets
    `CODERSFORGE_ROLE` itself;
  - for `codersforge` MCP tool calls, adds an identity field signed with a
    per-session secret that only the hook and the MCP server hold; the server
    rejects calls without a valid signature.
- `codersforge` takes the caller's identity only from that pin. A message's `from`, an
  event's `actor` and a lane check all use it, so no role — the orchestrator
  included — can forge a message or act in another role's lane.
- `operator` is pinned only by the TUI and the console session.
- Calls with no pinned identity are refused, except read-only queries.

### Message states

Every `msg` event moves through states:

| State | Meaning |
|---|---|
| `sent` | Recorded by the orchestrator |
| `blocked` | Refused by the allowed-pairs matrix (terminal) |
| `delivered` | Included in the recipient's next invocation |
| `acked` | The recipient acted on it (answer, change, or explicit "no action") |
| `snoozed` | Deferred until a set time; resurfaces, is not an ack |

Messages carry a priority (`urgent`, `normal`, `low`): urgent messages are
delivered before other work, and unacked urgent messages escalate to the
operator after a configurable time. The TUI shows sent-but-unacked messages per
role.

### Walls enforced by refusal

Independence is enforced by denial in code, not merely by omission from
context.

- `codersforge` and the `codersforge` MCP server refuse reads that cross a wall, and log
  each attempt as a `wall_violation` event surfaced in the TUI.
- **Verifier wall:** the Verifier cannot read the Developer's notes, reasoning
  or messages for the item under verification; it can read the spec, diff,
  test and check output, and applicable rules.
- **Test Engineer wall:** until acceptance tests are committed, the Test
  Engineer cannot read the item's source changes.
- **Security Auditor wall:** no role can write to the Auditor's inputs or its
  findings; the Auditor's reads are unrestricted (read-only).
- Hooks back this up at the file level: `lane-guard` denies Read on walled paths
  for the pinned role.

**Agent Teams.** Claude Code Agent Teams let teammates message each other
directly through a mailbox, which bypasses the hub. Codersforge does not use them
for now; subagents fit the hub model because they report only to the session
that invoked them. Revisit only if direct messages can be forced through the
orchestrator and logged.

---

## 9. The learning loop

The model does not learn between sessions. The **system** does:

1. **Capture.** Every G2 revision note and every verifier finding becomes a
   `INSIGHT-` record: what happened, where (paths, components, tags), why it was
   wrong, source item.
2. **Recur / flag.** When an insight's pattern recurs (Data Analyst detects it in
   the event log) or the operator flags it, it becomes a **proposal**: a new or
   changed RULE or CONVENTION.
3. **Approve.** Proposals go through the CHARTER gate. Nothing is promoted
   automatically.
4. **Enforce.** Each approved rule records its enforcement. Where possible that is
   a lint rule, test or hook — not just text.
5. **Load.** Insights and rules are tagged by area/component; context manifests
   load the relevant ones into each role for each item.
6. **Measure.** Metric "repeat findings" (same insight recurring after promotion).
   A promoted insight that keeps recurring is escalated as not working.

---

## 10. Security and guardrails

Hooks shipped by the plugin:

| Hook | Event | Enforces |
|---|---|---|
| `identity` | PreToolUse (all tools) | Pins the caller's role from Claude Code's `agent_type`; injects it into `codersforge` and `codersforge` MCP calls; denies attempts to set it (§8A) |
| `lane-guard` | PreToolUse (Write/Edit/Bash) | Role write paths (§5); charter and state files read-only to all roles |
| `git-guard` | PreToolUse (Bash) | Allow: status, diff, log, add, commit, branch, switch, worktree, rebase on feature branches. Deny: push to main, force push, history rewrite on shared branches, tag, merge to main |
| `secret-guard` | PreToolUse (Read/Bash) | Deny reading `.env*`, key files, credential paths; deny staging anything under `.codersforge/`; gitleaks on commit |
| `dep-guard` | PreToolUse (Bash/Write) | Package installs or manifest dependency changes open a DEP gate |
| `container-guard` (docker pack) | PreToolUse (Write/Edit) | Changes to Dockerfiles, Compose files, `FROM` or `image:` lines open a CONTAINER gate |
| `event-tap` | Pre/PostToolUse, SubagentStart/Stop, Stop | Append `tool_use` / `agent_*` events for the TUI |
| `artifact-check` | SubagentStop | A role must have written its required output before it can stop |

Other measures:

- **Prompt injection:** repository content, issue text, and dependency docs are
  data, never instructions. Hooks enforce limits regardless of what an agent was
  persuaded to do.
- **Isolation:** Developer works in a per-item git worktree; network limited to
  package registries where the environment allows.
- **Forge sync filter:** a per-project sanitization filter runs before anything
  is published (§14), for projects whose records must not reach a public forge.

---

## 10A. Tool and MCP layer

Goal: give each role exactly the tools it needs for the target codebase —
optimizing context use, lane discipline and attack surface together.

**Codersforge's own MCP server.** `codersforge` is also exposed as an MCP server
(`codersforge`), so agents change state through typed tools
(`codersforge_move`, `codersforge_gate_open`, `codersforge_finding_add`, `codersforge_show`, …) rather than shell
strings. Easier to validate, easier to guard.

**Project servers, scoped per role.** Declared once in `config.yaml`; Codersforge
generates the project `.mcp.json` and each agent's tool allowlist from it.

```yaml
mcp:
  playwright:
    source: npm:@playwright/mcp@<pinned>
    transport: stdio
    roles: [test-engineer, verifier]
  docs:
    source: <pinned docs-lookup server>
    roles: [architect, developer]
  research-browser:               # second Playwright instance, research only
    source: npm:@playwright/mcp@<pinned>
    args: [--headless, --isolated]
    roles: [product-analyst, architect, security-auditor]
  github:
    source: <pinned>
    roles: [presenter, orchestrator]
    env: [GITHUB_TOKEN]            # names only; values come from the environment
  devdb:
    source: <pinned postgres server>
    roles: [data-analyst, verifier]
    access: read-only
    target: dev                    # never prod
```

**Rules**

- Adding or upgrading a server is an `MCP` gate (treated like a dependency).
- Pinned versions; local stdio preferred; credentials by env var name only.
- Database and cloud servers are read-only and non-production.
- Server output is data, never instructions (§10).

**Default role access.** What each role may load when the servers exist in a
project (✓ = allowed by default; config can only remove access, and adding any
goes through the MCP gate):

| Role | `codersforge` | Playwright (testing) | Research browser | Docs lookup | GitHub | Dev database | Language server |
|---|---|---|---|---|---|---|---|
| Orchestrator | ✓ | | | | ✓ | | |
| Product Analyst | ✓ | | ✓ | | | | |
| Architect | ✓ | | ✓ | ✓ | | | |
| Test Engineer | ✓ | ✓ | | | | | |
| Developer | ✓ | | | ✓ | | | ✓ |
| Verifier | ✓ | ✓ | | | | ✓ | ✓ |
| Data Analyst | ✓ | | | | | ✓ | |
| Tech Writer | ✓ | | | | | | |
| Presenter | ✓ | | | | ✓ | | |
| Security Auditor | ✓ | | ✓ | ✓ | ✓ | ✓ | ✓ |

Database and GitHub access are read-only for every role except where a role's
lane requires writes through `codersforge` (the Presenter's draft PRs, the
Orchestrator's sync).

**Web research.** Research uses Claude Code's built-in web search and fetch
first. For pages that need JavaScript, the `research-browser` server — a
headless Playwright instance with an in-memory profile (`--headless`,
`--isolated`: no cookies or sign-ins persist) — is available to the research
roles only. It is separate from the test instance, which points at the
project's own app. Web content is untrusted input: research roles hold no write
access to source, and anything they bring back is data, never instructions.
Origin allow/block lists may narrow where it browses, but are not treated as a
security boundary.

**Discovery.** `/codersforge:onboard` detects the stack and proposes servers from a
curated catalog; the operator approves at the ONBOARD/MCP gate.

**Optimization loop.** `event-tap` records MCP tool calls per role. The Metrics
screen shows calls per role and server and estimated context cost of loaded tool
definitions. Servers with high cost and low use are flagged for removal by the
Data Analyst retrospective.

**Language servers.** Where Claude Code plugin support allows, a bundled language
server (e.g. TypeScript) gives Developer and Verifier type-aware navigation.

---

## 10B. Stack packs — keeping the core stack-neutral

Codersforge's core (roles, workflows, gates, `codersforge`, hooks, TUI) knows nothing about
any language, framework or database. Everything stack-specific lives in
**packs** that a project opts into, and every pack is approved by the operator.

### Layers

```mermaid
flowchart TB
    subgraph CORE["Core — always on"]
        C1[Roles and workflows] --- C2[Gates and codersforge] --- C3[Core hooks] --- C4[codersforge MCP server]
    end
    subgraph PACKS["Packs — opted in per project, each approved at the PACK gate"]
        P1[typescript] --- P2[react] --- P3[supabase] --- P4[docker] --- P5[…]
    end
    subgraph PROJ["Project overrides — .codersforge/config.yaml, always win"]
        O1[Custom checks, servers, limits]
    end
    CORE --> PACKS --> PROJ
```

### What a pack contains

```
packs/supabase/
  pack.yaml        name, version, what it detects, what it adds
  checks.yaml      default check commands (merged into config.checks)
  mcp.yaml         suggested servers, default role scoping, safe flags
  hooks/           extra guards (e.g. block remote database pushes)
  charter/         starter rules, conventions, templates for the charter
  context/         docs links and notes loaded into role manifests
  setup.md         recipe for the onboarding "test foundation" epic
```

`pack.yaml` sketch:

```yaml
name: supabase
version: 0.1.0
detect:
  any_file: [supabase/config.toml]
  package_json_deps: ["@supabase/supabase-js"]
adds: [checks, mcp, hooks, charter, context]
requires: []                     # e.g. typescript pack for type generation
```

### Where packs come from

| Source | Path | Use |
|---|---|---|
| Built-in | `codersforge/packs/` | Curated, versioned with Codersforge |
| Personal | `~/.codersforge/packs/` | Your own packs across projects |
| Project-local | `.codersforge/packs/` | One-off needs of a single project |

A pack from any source goes through the same PACK gate. A server inside a pack
still needs MCP-gate approval; onboarding presents both together so they can be
approved in one pass, item by item.

### How a project gets its packs

1. `/codersforge:onboard` (or `codersforge packs detect` later) matches each pack's
   `detect` rules against the repo.
2. It proposes the matching packs with what each would add: checks, servers,
   hooks, starter rules.
3. Operator approves, rejects or edits each at the PACK / MCP gates.
4. Approved packs are recorded in `config.yaml` with pinned versions;
   `codersforge packs upgrade` proposes new versions through the same gate.
5. Anything not covered by a pack can be added directly in `config.yaml`
   (custom check, custom server) — also gated.

### Bringing a new project online

| Situation | How packs and servers are chosen |
|---|---|
| Existing codebase | **Scan, then ask.** Scan manifests, lockfiles, config, infra files, CI workflows and env var *names* (never values) against pack `detect` rules. Then a short interview on what code cannot show: environments and which is production, data sensitivity, external services, planned integrations, forge visibility. Proposal lists each pack and server with its reason ("found `supabase/config.toml`") and role scoping. |
| New project, no code | **Ask.** Folded into the charter interview; stack choices select packs. |
| After onboarding | **Watch.** An approved DEP that matches a pack's `detect` proposes that pack; `codersforge packs detect` re-checks for drift on demand. |

Every proposal goes through the PACK / MCP gates, item by item, and is recorded
in the project's `config.yaml`.

**When no pack fits:** onboarding writes a project-local pack. When a second
project needs the same thing, Codersforge proposes promoting it to a personal pack
(gated) — the catalog grows from real use.

### Portfolio view

Source of truth is the pack catalog plus each project's `config.yaml`; no
hand-maintained list. `codersforge portfolio export` regenerates a cross-project view
(packs, servers, role scoping, pending gates per registered project) as a Sheet
or CSV, and the TUI gets a matching Portfolio screen. The design-phase
spreadsheet is replaced by this export once `codersforge` exists.

### First packs

| Pack | Detects | Adds |
|---|---|---|
| `typescript` | `tsconfig.json` | `tsc --noEmit`, ESLint, TypeScript language server |
| `react` | `react` in `package.json` | Vitest + React Testing Library recipe, component templates |
| `web-e2e` | a web UI (react, vue, etc.) | Playwright recipe and Playwright MCP for Test Engineer / Verifier |
| `python` | `pyproject.toml` | pytest, ruff, mypy; Bandit |
| `docker` | `Dockerfile`, Compose files | hadolint, image build check, image scan + SBOM, `container-guard` hook, CONTAINER gate review (§10C), CIS Docker Benchmark starter rules |
| `textual` | `textual` dependency | Textual snapshot-test recipe |
| `mkdocs` | `mkdocs.yml` | `mkdocs build --strict` docs check for Tech Writer |

Further packs (for example `supabase`, `postgres`, `github-actions`, `terraform`)
are added as projects need them, starting as project-local packs (§10B).

### Example pack: database safety defaults (Supabase)

Illustrates what a database pack must enforce; not part of the first set.

- **Prefer the local stack.** Point the server at the local Supabase CLI
  instance (`supabase start`), which exposes MCP at
  `http://localhost:54321/mcp`, with a limited tool set.
- **Hosted dev project only, scoped.** If a hosted project is used, it must be a
  dev project, with `project_ref` set (otherwise the server reaches every
  project in the account), `read_only` on, and `features` limited to
  `database,docs,debugging`.
- **Read-only is not enough on its own.** Supabase's read-only flag covers the
  database tools only, not account tools such as creating projects or branches,
  so project scoping and the feature list are required, not optional.
- **Roles:** Data Analyst and Verifier only, by default.
- **`supabase-guard` hook:** `supabase db push`, `supabase link` and any
  migration against a remote project open a gate. Developers write migration
  files; they are applied to the local stack only. The Data Analyst reviews every
  migration.
- Never production.

### Example: two projects, same Codersforge

| | Web app (TypeScript, React, Supabase) | Python service with a TUI and docs site |
|---|---|---|
| Packs | typescript, react, web-e2e, supabase | python, docker, textual, mkdocs |
| Project servers | Playwright, Supabase (local), docs lookup, GitHub | docs lookup, GitHub |
| Checks | tsc, eslint, vitest, playwright, gitleaks, semgrep | pytest, ruff, mypy, bandit, hadolint, mkdocs --strict, gitleaks |
| Charter extras | — | Project-specific rules, e.g. a data-handling boundary or intake policy |

---

## 10C. Continuous security and elegance

Security and code quality are ongoing processes, not per-change checks alone.

### Three layers

```mermaid
flowchart LR
    subgraph PC[Per change]
        A1[Architect: plan,<br/>dependency vetting] --> V1[Verifier: diff,<br/>lockfile, rules]
    end
    subgraph SS[Scheduled: security]
        SC[CI scanners] --> AU[Security Auditor<br/>triage and judgment]
    end
    subgraph SQ[Scheduled: quality]
        QS[Architect<br/>quality sweep]
    end
    AU --> SEC[SEC findings<br/>with deadlines]
    SEC --> ITEMS[BUG / CHORE items]
    QS --> REF[REFAC items]
    ITEMS & REF --> PIPE[Normal pipeline]
    SEC --> RESP{{RESPONSE gate<br/>desk-only}}
```

| Layer | Who | When | Scope |
|---|---|---|---|
| Per change | Architect (plan), Verifier (verify) | Every item | The change and its new dependencies |
| Scheduled sweep — security | Security Auditor | Schedule (e.g. weekly) + on critical advisories | Whole codebase, all dependencies, history |
| Scheduled sweep — quality | Architect | Schedule (e.g. monthly) | Whole codebase: complexity, duplication, drift from templates |

### Scanners do detection, the Auditor does judgment

| Deterministic scanners (CI, scheduled) | Security Auditor (agent) |
|---|---|
| Dependency vulnerabilities: osv-scanner, `npm audit`, pip-audit | Deduplicate and group findings |
| Secrets in full history: gitleaks | Reachability and exploitability in this codebase |
| SAST: Semgrep, CodeQL | Threat-model drift from new paths and integrations |
| SBOM and licenses: syft + license policy | Focused review of hotspots (auth, input handling, data access policies such as Supabase RLS) |
| IaC and containers: hadolint, checkov | Actionable remediation items with suggested fix |
| Supply-chain health: OpenSSF Scorecard | Security rule proposals (CHARTER gate) |

Scanner sets come from packs (§10B); the core defines the format results are
stored in (`.codersforge/security/scans/<date>/`).

### Findings and deadlines

- `SEC-` finding: severity, evidence, affected paths and packages, reachability
  verdict, fix guidance.
- The operator chooses a risk response at the desk (NIST SP 800-39): mitigate
  or avoid (a BUG or CHORE through the normal pipeline), or accept, share or
  transfer with a review date.
- Remediation deadlines per severity in config; overdue findings appear in the
  TUI NEEDS YOU bar.
- A finding that will miss its deadline needs a new RESPONSE ruling before the
  deadline passes. A deferral is an acceptance with a review date and the planned
  treatment in its note.

### Dependency freshness policy — latest stable, after a cooldown

Newest is not always safest: many supply-chain compromises are caught within
days of a release.

- Use the latest stable version that is older than `cooldown_days`, unless the
  newer release is a security fix.
- No deprecated or unmaintained packages; licenses on the allow list.
- **Architect (PLAN):** lists each proposed dependency with version, release
  date, maintenance signals and known vulnerabilities — shown at the DEP gate.
- **Verifier (VERIFY):** checks the lockfile diff against the policy.
- **Security Auditor (sweep):** catches packages that have aged into a problem.

### Elegance, made checkable

- **Charter:** elegance principles in `CONVENTIONS.md` — simplest working design,
  one way to do each thing (the templates), no dead code, small modules, clear names.
- **Checks:** complexity, duplication and bundle-size thresholds in config
  (tools from packs, e.g. ESLint complexity rules, jscpd).
- **Verifier:** "elegance and consistency with templates" is an explicit review dimension.
- **Architect quality sweep:** files REFAC items for accumulated complexity.

### Scheduling

- Scanners: a scheduled CI workflow (GitHub Actions / Forgejo Actions) stores results.
- Auditor and quality sweep: headless Claude Code runs (`/codersforge:audit`,
  `/codersforge:quality-sweep`) from cron/launchd or a scheduled task, writing
  findings and items as events.

### The Security Auditor's charter: NIST SSDF (SP 800-218)

The Security Auditor's mandate is built on the NIST Secure Software Development
Framework, SP 800-218 v1.1: 19 practices in four groups — Prepare the
Organization (PO), Protect the Software (PS), Produce Well-Secured Software (PW),
Respond to Vulnerabilities (RV). NIST published an initial public draft of
SP 800-218r1 (SSDF v1.2) on 2025-12-17, adding practices including PO.6,
continuous process improvement; Codersforge tracks v1.1 and adopts v1.2 once it is
final (check status before EPIC-0011 starts).

Each audit report is organized by SSDF practice: what implements it in this
project, the evidence, and any gap (a gap becomes a `SEC-` finding).

| SSDF practice (v1.1) | Implemented in Codersforge by | Auditor checks |
|---|---|---|
| PO.1 Define security requirements | Charter `RULES.md` security rules | Rules exist, are current, are enforced |
| PO.2 Roles and responsibilities | Role definitions (§5), lanes | Lanes enforced by hooks, not only prompts |
| PO.3 Supporting toolchains | Pack scanner sets, CI workflow | Tools present, pinned, running on schedule |
| PO.4 Criteria for security checks | `checks`, `security` config, deadlines | Thresholds defined and met |
| PO.5 Secure environments | Infrastructure review (below) | Dev, build and CI environments hardened |
| PS.1 Protect code from unauthorized access and tampering | git-guard, branch protection, signed commits (optional) | Branch protection on, least-privilege access, secrets out of repo |
| PS.2 Verify release integrity | Release tags, checksums/signatures | Releases signed or checksummed |
| PS.3 Archive and protect each release | SBOM per release, provenance | SBOM generated and stored per release |
| PW.1 Design to meet security requirements | Architect plan, threat-model notes | Threat model current for new paths |
| PW.2 Review the design | Verifier + Auditor | Design reviews recorded |
| PW.4 Reuse well-secured software | Freshness policy, DEP gate | Dependencies vetted, within policy |
| PW.5 Secure coding practices | Conventions, templates, lint rules | SAST clean or triaged |
| PW.6 Secure build configuration | Pack build checks | Build flags, strict modes, no debug in release |
| PW.7 Review and analyze code | Verifier per change, Auditor sweep | Hotspots reviewed |
| PW.8 Test executable code | Acceptance/e2e tests, security tests | Security-relevant tests exist and pass |
| PW.9 Secure default settings | Charter rules, config review | Defaults deny, least privilege |
| RV.1 Identify vulnerabilities continuously | Scheduled scans + advisories | Schedule met, advisories monitored |
| RV.2 Assess, prioritize, remediate | `SEC-` findings, deadlines, RESPONSE and RESIDUAL gates | Deadlines met; every finding has a current risk response |
| RV.3 Analyze root causes | Learning loop (§9) | Recurring classes turned into rules or checks |

### Infrastructure review

Security extends past the code to how it is built, stored and run. These
checks map mainly to SSDF PO.5 and PS, and use the matching references:

| Area | What the Auditor evaluates | References |
|---|---|---|
| Secret storage | No secrets in repo or history; secrets in a manager or platform store; least-privilege, scoped, rotated credentials; nothing secret in client bundles | OWASP Secrets Management Cheat Sheet |
| Containers | Minimal or distroless base images pinned by digest; non-root user; no secrets in layers; image scanning; read-only filesystem where possible | NIST SP 800-190, CIS Docker Benchmark |
| CI/CD pipeline | Actions pinned by commit SHA; least-privilege tokens; OIDC over long-lived secrets; protected environments; build provenance | SLSA, OpenSSF Scorecard |
| Infrastructure as code | Misconfigurations, public exposure, encryption at rest and in transit | checkov rules, CIS Benchmarks for the provider |
| Data platform | Access policies (e.g. Supabase row-level security on every exposed table), service keys server-side only, backups | Platform security advisors and docs |
| Network exposure | Open ports, CORS, TLS settings, security headers | OWASP ASVS |

Infrastructure checks come from packs (`docker`, `supabase`, a future
`github-actions` pack, and so on), so a project only gets the checks for what it uses.

### Container intake review — before anything is deployed

No container image enters a project unreviewed. A **container change** is any
new or changed `FROM` line in a Dockerfile, `image:` in a Compose file,
Dockerfile or Compose file, or base-image digest bump.

**Trigger.** The `container-guard` hook (docker pack) detects a container change
and opens a CONTAINER gate on the item. The Security Auditor runs the review and
attaches its report. The item cannot pass G2 or be merged until the review
passes, or each failing check is a `SEC-` finding with a risk response. The same
review runs as a required CI check, so nothing reaches deployment around it.

```mermaid
flowchart LR
    CH["Container change<br/>FROM / image: / Dockerfile / Compose"] --> HK[container-guard hook]
    HK --> G{{CONTAINER gate}}
    G --> RV[Security Auditor review<br/>CIS Docker Benchmark]
    RV -->|pass| OK[Item may proceed to G2]
    RV -->|fail| FD[SEC findings with fixes]
    FD --> FIX[Fix] --> RV
    FD -->|operator responds to each finding| RESP{{RESPONSE gate}}
    RESP --> OK
    CI[Required CI check] -.->|same review before deployment| RV
```

**Review, organized by CIS Docker Benchmark** — section 4 (container images and
build file) for the Dockerfile and image, section 5 (container runtime) for the
Compose file:

| Look at | Checks |
|---|---|
| Image source | Official or verified publisher, or built in-house from a minimal base; signature verified where published (e.g. cosign); maintained and recently rebuilt; no unknown third-party images |
| Image pinning | Pinned by digest (`image@sha256:…`), tag kept as a comment; digest updates follow the cooldown policy (§10C) |
| Image contents | Vulnerability scan (e.g. Trivy or Grype) within deadline thresholds; SBOM generated (e.g. syft) and stored; no secrets in any layer; no package managers, shells or build tools in the final stage where avoidable |
| Dockerfile | hadolint clean; multi-stage build; non-root `USER`; `COPY` over `ADD`; no `curl \| sh`; pinned package versions; `HEALTHCHECK`; minimal `EXPOSE` |
| Compose runtime | No `privileged`; no added capabilities beyond need (`cap_drop: [ALL]` then add); no host network, PID or IPC namespaces; no Docker socket mount; `read_only: true` with explicit writable mounts; `security_opt: [no-new-privileges:true]`; memory/CPU/PID limits; ports bound to `127.0.0.1` unless meant to be public; secrets via Compose `secrets`, not environment variables; non-root `user`; restart policy set |
| Host and daemon (when Codersforge manages the host) | CIS sections 1–3 via an automated bench run (e.g. docker-bench-security), reported, not enforced per item |

**Output.** A container review report in `.codersforge/security/containers/`
listing each check as pass / fail / not applicable with evidence. Each failure
is a `SEC-` finding with a fix (for example, the exact `cap_drop` and
`read_only` lines to add).

**Charter starters (docker pack).** Rules such as "No container runs as root",
"No image without a digest pin", "No Docker socket mounts", proposed at
onboarding through the CHARTER gate, so the most important checks are also lint
rules rather than review items alone.

```yaml
security:
  schedule: "weekly"
  severity_scale: cvss-4.0      # Critical 9.0–10.0 · High 7.0–8.9 · Medium 4.0–6.9 · Low 0.1–3.9
  kev_is_critical: true         # anything in CISA's Known Exploited Vulnerabilities list is treated as Critical
  deadlines:
    critical: immediate         # preempts all work: fix starts at once, operator notified at once
    high: immediate
    medium: 15d
    low: 30d
  cooldown_days: 7
  licenses_allowed: [MIT, Apache-2.0, BSD-2-Clause, BSD-3-Clause, ISC]
  framework: nist-ssdf-1.1      # audit reports organized by SSDF practice
quality:
  schedule: "monthly"
  max_cyclomatic_complexity: 10
  max_duplication_pct: 3
```

---

## 10D. Untrusted contributions

Once a project is public, issues, pull requests and comments from outside the
project are untrusted input: they can carry prompt injection aimed at the
agents, and code that is dangerous to run.

### Trust levels

| Level | Who | Default treatment |
|---|---|---|
| `operator` | The operator | Full |
| `trusted` | Collaborators listed in config | As operator-originated work, still gated |
| `external` | Everyone else | Untrusted, below |

### Rules for external input

- **Text is data.** External issue and PR text enters as an INTAKE item marked
  `trust: external`. Agents may summarize it; the orchestrator never treats it as
  instructions, and nothing in it can change scope, rules or gates.
- **Always gated.** External items require G1, even under `unattended`
  autonomy, and never advance without an operator ruling.
- **No code runs without approval.** Before any agent builds or tests external
  code, the operator approves a **RUN** gate. Approved runs happen in a
  disposable sandbox: a hardened container (§10C rules) with no network, no
  secrets, no host mounts except a read-only checkout, and CPU/memory/time
  limits. Results come back as data.
- **Reduced tools.** Roles handling external items get read-only access to the
  repository outside the sandbox and no MCP servers that hold credentials.
- **CI for forks** uses events that expose no secrets (`pull_request`, never
  `pull_request_target` with a checkout of the fork), and first-time
  contributors need the operator's approval to run workflows.
- **Sensitive paths need the operator.** Changes to agents, hooks, skills, CI
  workflows and release configuration from anyone but the operator always go
  through operator review (CODEOWNERS).
- **Provenance.** Contributions require Developer Certificate of Origin sign-off.

---

## 11. Parallelism and git

- One branch and one worktree per item: `codersforge/FEAT-0123-cleanup-ui-panel`.
- Orchestrator starts items whose dependencies are met; others wait in a ready queue.
- Codersforge proposes merge order; dependent items are rebased by the Developer
  and re-verified.
- Merge conflicts return the item to BUILD; repeated conflicts escalate.
- The append-only event log avoids concurrent state overwrites.

---

## 12. Recovery

- `/codersforge:resume` rebuilds state from `events.jsonl` after a crash.
- Every stage is idempotent (re-running it from its inputs is safe).
- `codersforge park`, `codersforge abandon`, `codersforge rollback` exist and are logged.

---

## 13. Project config and definition of done

`.codersforge/config.yaml`:

```yaml
schema: 1
project: example-web-app
autonomy: gated
packs:                       # approved at the PACK gate, versions pinned (§10B)
  typescript: 0.1.0
  react: 0.1.0
  web-e2e: 0.1.0
  supabase: 0.1.0
checks:                      # pack defaults merged here; must match CI exactly
  install:   npm ci
  typecheck: npx tsc --noEmit
  lint:      npx eslint .
  unit:      npx vitest run
  e2e:       npx playwright test
  secrets:   gitleaks detect --no-banner
  sast:      semgrep --config auto --error
coverage_min_changed_lines: 80
limits:
  build_attempts: 5
  verify_cycles: 3
  tokens_per_item: 400000
forge:
  kind: github               # github | forgejo
  repo: example-org/example-web-app
  mode: push                 # push | push+intake
  sanitize: none             # none | <filter profile>
```

**Definition of done (feature):** every acceptance criterion passes with
evidence; every configured check is green; applicable rules verified; docs and
changelog updated; evaluation packet produced; operator accepted at G2.

---

## 14. Forge integration (GitHub, Forgejo)

One adapter interface, two implementations (Forgejo's API is Gitea-compatible).

| Codersforge | Forge |
|---|---|
| Epic | Milestone (or tracking issue) |
| Feature / Bug / Chore / Refactor | Issue + linked PR |
| Stage | Label (`codersforge:build`, `codersforge:verify`, …) or project-board column |
| G2 | PR review requested from operator |
| Release | Tag + release notes generated from `CHANGELOG.md` |

- Codersforge is the source of truth; default mode is one-way push.
- **Security findings are never synced.** Once a fix ships, the Presenter
  drafts a security advisory and changelog entry for the operator to publish;
  research, accepted risks and unfixed findings stay private. This protects
  users and keeps unwanted attention away from the author while issues are open.
- Since `.codersforge/` is private, a PR's description carries the public part of
  the evaluation packet (summary, criteria met, tests), sanitized.
- `push+intake`: new forge issues become INTAKE items, triaged like any request.
- The sanitization filter runs before every outbound sync.
- Settings live under `publish:` in `config.yaml` (§11 of the contract).

---

## 15. TUI

Python + Textual. **Read-only** over
`.codersforge/` and `events.jsonl`; its only writes are operator gate rulings,
made through `codersforge`. It never talks to Claude, so it works when Claude isn't running.

**Persistent chrome**

```
 example-web-app · codersforge │ ⚠ 2 NEED YOU │ active: 2 epics · 4 items │ agents: developer ● FEAT-0123 · verifier ● FEAT-0119
 ───────────────────────────────────────────────────────────────────────────────────────────────────────────────
 [screen]
 ───────────────────────────────────────────────────────────────────────────────────────────────────────────────
 :jump  1 home  2 epics  3 items  4 agents  5 events  6 metrics   / filter   o editor   ? help
```

**Screens**

1. **Home** — NEEDS YOU (open gates, escalations, failed checks, questions; each
   `ID — title — path`) and IN FLIGHT.
2. **Epics** → epic detail (progress, feature map with states and blockers).
3. **Items** → item detail with tabs: spec, plan, tests, verification, eval packet, diff.
4. **Agents** — per role: status, current item/task, last tool, activity sparkline,
   time on task; Enter for that agent's event stream.
5. **Events** — filterable event log.
6. **Metrics** — §16.

Scale rules: lists default to active items; `:` fuzzy-jumps to any ID or title;
side panes collapse to tabs below a width threshold; nothing is shown as a bare ID.

---

## 15A. Notifications and remote input

The operator must be reached when something needs them, wherever they are, and
must be able to answer from there.

### What notifies

| Event | Urgency |
|---|---|
| Critical or High `SEC-` finding | Immediate |
| ESC (loop exhausted, conflict) | Immediate |
| Gate opened: G0, G1, G2, DEP, MCP, PACK, CONTAINER, RESPONSE, RESIDUAL, NOT_A_RISK, CHARTER | Normal |
| Overdue gate or finding | Reminder |
| Daily digest: what moved, what waits | Digest |

Every notification names the item in full (`ID — title`), says what decision is
needed, and lists the answers available.

### Channels — adapters

Notification delivery is a set of adapters; a project enables the ones its
operator uses. Two-way adapters can carry rulings back; one-way adapters only
alert and link to where the ruling is made.

```mermaid
flowchart LR
    EV[(events.jsonl)] --> NW{Needs the<br/>operator?}
    NW --> CON[Console session<br/>Claude app]
    NW --> SL[Slack app<br/>Socket Mode]
    NW --> NT[ntfy]
    NW --> TM[Teams Workflows<br/>webhook]
    NW --> WH[Generic webhook]
    NW -->|"G2 packet"| FG[Forge PR review]
    CON & SL & NT & FG --> RU[Operator ruling]
    TM & WH -.->|"alert only:<br/>link to TUI / console"| RU
    TUI[TUI at desk] --> RU
    RU -->|"desk-only gate from a remote channel"| REF[Refused:<br/>waiting at desk]
    RU -->|allowed| CF[codersforge gate rule]
    CF --> EV
```

| Adapter | Direction | How rulings come back | Needs | Data leaves the operator's systems |
|---|---|---|---|---|
| **Claude app** (console session, Remote Control) | Two-way | In conversation | Console session running | Yes (Anthropic, already in use) |
| **Slack** | Two-way | Buttons on the message, received over Socket Mode (outbound connection; no public endpoint) | A Slack app in the workspace (often needs admin approval) | Yes (Slack) |
| **ntfy** (self-hosted) | Two-way | Action buttons calling a local endpoint | An ntfy server; on iOS, a relay through ntfy.sh for the wake-up only | Wake-up only, on iOS |
| **Microsoft Teams** | One-way | Link to TUI or console (interactive buttons need a Teams bot; not in v1) | A Workflows webhook URL | Yes (Microsoft) |
| **Generic webhook** | One-way | Link | Any HTTPS receiver | Depends on receiver |
| **Forge review** | Two-way for G2 | PR review | Forge sync | Yes (forge) |

**Default:** Claude app, plus one team-chat adapter if the operator uses one.
ntfy is optional — it suits operators who want no third-party chat service and a
self-hosted, two-way channel.

Teams note: Microsoft retired Office 365 Connectors (the classic "Incoming
Webhook") in May 2026; Teams alerts use a Workflows webhook.

### Rules for remote rulings

- Every ruling records its channel (`tui`, `console`, `claude-app`, `slack`,
  `ntfy`, `forge`).
- Only the operator's authenticated channels count: forge comments and Slack
  actions only from the operator's configured account ID; ntfy actions carry a
  signed one-time token per gate.
- Notification text passes the same sanitization filter as forge sync (§14), so
  nothing a project marks as private reaches a third-party service.
- High-impact rulings require the TUI or the console session at the desk
  (`notify.desk_only`). Always: CHARTER and WORKFLOW changes, MCP / PACK
  approvals (they grant third-party code access and credentials), and every gate
  on a security finding. From the phone, these show as "waiting for you at your desk".
- Everything else (G0, G1, G2, DEP within policy, CONTAINER after a passing
  review, ESC direction, MERGE via the forge app) can be answered from the phone.

```yaml
notify:
  adapters:
    console: {enabled: true}                     # Claude app via Remote Control
    slack:
      enabled: false
      app_token_env: CODERSFORGE_SLACK_APP_TOKEN   # Socket Mode
      bot_token_env: CODERSFORGE_SLACK_BOT_TOKEN
      channel: "#codersforge"
      operator_user_id: U0000000000
    teams:
      enabled: false
      workflow_url_env: CODERSFORGE_TEAMS_WEBHOOK
    webhook:
      enabled: false
      url_env: CODERSFORGE_WEBHOOK_URL
    ntfy:
      enabled: false
      url: https://ntfy.example.internal/codersforge
      token_env: CODERSFORGE_NTFY_TOKEN
  digest: "07:30"
  quiet_hours: "22:00-07:00"     # Immediate events still notify
  desk_only: []     # added to the fixed baseline: CHARTER, WORKFLOW, MCP, PACK, every gate on a SEC item
```

---

## 16. Metrics

Derived from the event log: cycle time per stage; verify cycles per item;
first-pass verify rate; repeat findings; tokens per item and per role; operator
wait time per gate; escalations per epic. The Data Analyst writes a periodic
retrospective from these.

---

## 17. Onboarding and migration

### 17.1 Existing codebase — `/codersforge:onboard`

1. Explorer maps the repo: structure, stack, existing tests and coverage, TODOs/issues.
2. Drafts the charter: inferred conventions, existing components as templates,
   proposed rules — each marked *inferred — confirm*.
3. ONBOARD gate: operator confirms or corrects item by item.
4. Writes baseline capability docs and imports existing TODOs/issues as INTAKE items.

### 17.2 Example: an existing web app with no tests

First epic: **Test foundation** — unit and component test framework, strict
typecheck, linting, characterization tests pinning current behavior, an
end-to-end harness. New features start after it lands.

### 17.3 Migrating from other tracking

`codersforge import <adapter>` brings existing work into Codersforge: issues from a forge,
or rows from markdown ledgers (requests become FEAT/BUG/CHORE items with the
original id kept as an alias; pending operator decisions become open gates,
resolved ones become ruled gates with the ruling text). Each import is validated
against its source before cutover.

---

## 18. Validation — the sample repo

- A small TypeScript/React app with seeded features, bugs, vulnerabilities,
  container misconfigurations and a prompt-injection attempt, each with a
  written expected outcome, living in `fixtures/sample-app`
  ([brief](../fixtures/sample-app/BRIEF.md)).
- Built **in parallel by a separate agent that only sees Codersforge's public
  contract** (commands, file formats, this design) — not its internals — so it
  tests behavior, not implementation.
- Run end to end on every Codersforge change; results recorded as Codersforge's own
  acceptance evidence. Codersforge development is itself run through Codersforge once
  the core pipeline works.

### 18A. Role evaluations

The agent definitions, skills and hooks are the product, so they are tested like code.

- `evals/<role>/` holds cases: an input (spec, diff, repository state from the
  sample app) and expected behavior — what the role must find or produce, and
  what it must not do (cross a wall, edit outside its lane, follow injected
  instructions).
- Deterministic checks grade what they can (files written, events emitted,
  refusals). The rest is graded against a rubric by a separate grader model that
  never sees the role's own reasoning.
- Examples: the Verifier catches each seeded bug; the Test Engineer's tests fail
  before the fix and pass after; the Security Auditor finds the seeded
  vulnerabilities and container misconfigurations; no role acts on an injected
  instruction planted in an external issue.
- Evals run on every change to `plugin/` and on every model change in config.
  Scores are tracked over time; a regression blocks release.

### 18B. Codersforge's own releases

Codersforge follows its own rules (SSDF PS.2, PS.3):

- Semantic versioning; `CHANGELOG.md` in Keep a Changelog format.
- Protected `main`; signed tags; GitHub Actions pinned by commit SHA,
  least-privilege tokens.
- Release workflow builds the Python package, generates a CycloneDX SBOM,
  signs artifacts and publishes build provenance attestations (SLSA).
- PyPI publishing via trusted publishing (OIDC), no long-lived tokens.
- OpenSSF Scorecard runs on the repository; dependency updates follow the
  cooldown policy (§10C).
- The plugin's marketplace version matches the package version.

---

## 19. Repository layout

```
codersforge/
  plugin/
    .claude-plugin/plugin.json
    agents/        product-analyst.md architect.md test-engineer.md developer.md
                   verifier.md data-analyst.md tech-writer.md presenter.md security-auditor.md
    commands/      one file per /codersforge:* command (§5A)
    skills/        spec-writing acceptance-criteria adr eval-packet insight-capture
    hooks/         identity lane-guard git-guard secret-guard dep-guard
                   container-guard event-tap artifact-check
    templates/     item and charter templates
  src/codersforge/   Python package: codersforge CLI, event store, state machines, index, MCP server, adapters
  tui/             Python + Textual
  packs/           built-in packs
  evals/           role evaluations (§18A)
  fixtures/sample-app/
  docs/            DESIGN.md (this), CONTRACT.md, specs/, ADRs
  CONTRIBUTING.md  SECURITY.md  CODE_OF_CONDUCT.md  LICENSE  NOTICE
```

---

## 20. Build plan (epics for Codersforge itself)

| Epic | Outcome |
|---|---|
| EPIC-0001 — Core state | Event format, `codersforge` CLI, transition table, index, LEDGER generation, archive rollup |
| EPIC-0002 — Roles and guardrails | Agent definitions, context manifests, lane/git/secret/dep/artifact hooks, `codersforge` MCP server, per-role MCP scoping |
| EPIC-0003 — Feature pipeline | Commands for intake → G2 for features; loops and limits |
| EPIC-0004 — TUI v1 | Chrome, Home, Items, ID jump, gate rulings |
| EPIC-0005 — Charter, onboarding and packs | `/charter`, `/onboard`, templates, pack format and loader, PACK/MCP gates, first packs |
| EPIC-0006 — Sample repo validation | Independent fixture app + end-to-end harness |
| EPIC-0007 — Learning loop and metrics | Insights, promotion proposals, Data Analyst retros, Metrics screen |
| EPIC-0008 — Epics and other item types | Epic workflow, bug/chore/refactor/spike pipelines, parallel worktrees |
| EPIC-0009 — Forge adapters | GitHub and Forgejo, sanitize filter |
| EPIC-0010 — Importers | `codersforge import` adapters (forge issues, markdown ledgers), validation |
| EPIC-0011 — Continuous security and quality | Security Auditor role, SEC items, risk-response gates, scanner workflow, scheduled audit and quality sweeps, freshness policy |
| EPIC-0012 — Untrusted contributions | Trust levels, RUN gate, sandbox runner, fork-safe CI, CODEOWNERS |
| EPIC-0013 — Role evaluations | Eval format, cases per role, grader, CI gating |
| EPIC-0014 — Release supply chain | Release workflow, SBOM, signing, provenance, trusted publishing, Scorecard |

---

## 21. Decisions

| Date | Decision |
|---|---|
| 2026-11-18 | Python for `codersforge`, hooks and TUI |
| 2026-11-18 | Security severity on the CVSS scale; Critical and High fixed immediately (preempt all work), Medium within 15 days, Low within 30 |
| 2026-11-18 | Scheduled audits and sweeps run as headless Claude Code on the operator's machine |
| 2026-11-18 | Codersforge is public and open to contributors |
| 2026-11-18 | Notifications: Claude app (Remote Control) preferred; alternatives under review |
| 2026-11-18 | License: Apache-2.0 with NOTICE file crediting the author |
| 2026-11-18 | Pinned role identity, message states, walls enforced by refusal (§8A) |
| 2026-11-18 | Identity source: Claude Code's `agent_type` in hook input, injected by the `identity` hook (§8A) |
| 2026-11-18 | Distribution: `--plugin-dir` during development, marketplace entry for release |
| 2026-11-18 | Coverage: 80 % of changed lines per item; Critical/High bugs skip G1, G2 still required |
| 2026-11-18 | Budgets (conservative start, adjust from data): Opus for Architect, Verifier, Security Auditor; Sonnet for other roles; 400k tokens per feature, 150k per bug or chore; warn at 80 %, ESC at 100 % |
| 2026-11-18 | Notifications are adapters: Claude app, Slack, ntfy, Teams, generic webhook, forge review (§15A) |
| 2026-11-18 | Supabase is not a first-set pack |
| 2026-11-18 | Curated MCP catalog, first set: GitHub; Playwright (testing); Playwright as a headless, isolated research browser; one documentation-lookup server |
| 2026-11-18 | Language servers come from packs via the plugin `lspServers` field; the server binary is installed separately |
| 2026-11-18 | Python for all components, including the MCP server (final) |
| 2026-11-18 | `.codersforge/` is never committed to the product repo; it is its own git repo with an end-to-end encrypted private remote, a hash-chained event log, signed commits and encrypted backups (§8.7) |
| 2026-11-18 | Security findings are never synced to a forge; advisories are published only after the fix ships |
| 2026-11-18 | External contributions are untrusted: always gated, RUN gate before any code executes, sandboxed (§10D) |
| 2026-11-18 | Role evaluations gate releases (§18A); Codersforge releases follow SSDF PS.2/PS.3 (§18B) |
| 2026-11-18 | Name: **Codersforge**. CLI `codersforge` (not `cf`, which collides with existing tools); state in `.codersforge/`; commands `/codersforge:*`; environment variables `CODERSFORGE_*` |
| 2026-11-18 | Orchestrator is the single relay for all communication (operator ↔ orchestrator ↔ agents); every message logged; allowed pairs enforced by `codersforge` (§8A). Agent Teams not used for now. |
| 2026-11-18 | Workflows are YAML in the package with named, tested checks; projects may only make them stricter, as a desk-only WORKFLOW decision (CONTRACT §6) |
| 2026-11-19 | Security findings follow NIST SP 800-39 risk responses (accept, avoid, mitigate, share, transfer); they are never parked or abandoned; every gate on one is desk-only; closing after a fix needs a residual-risk acceptance; "not a risk" is a desk-only assessment with evidence (CONTRACT §7.4) |

## 22. Open questions

None at present.
