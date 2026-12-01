# codersforge

A Claude Code plugin that runs a gated, multi-agent product team — Product
Analyst, Architect, Test Engineer, Developer, Verifier, Data Analyst, Tech
Writer, Presenter and Security Auditor — plus a TUI that shows the work and the agents live.

Status: pre-alpha. This release is the core state layer: the `codersforge`
command line that the agents and hooks use to record work. The agents, packs
and TUI come in later releases.

```bash
pipx install codersforge
codersforge init                     # creates the private .codersforge/ folder
export CODERSFORGE_ROLE=operator     # you; agents get their role from hooks
codersforge new feature "Sign-in form"
codersforge list
codersforge verify                   # checks the event log's hash chain
```

Everything lives in `.codersforge/`, which is never committed to your
repository:

- an append-only, hash-chained event log of every change, decision and message;
- items (epics, features, bugs, chores, refactors, spikes, security findings),
  each moving through a workflow whose transitions can require a gate;
- gates you rule on, findings, insights, and messages between roles;
- walls that limit what each role may read and write, enforced by a Claude Code hook;
- a generated `LEDGER.md`, archives of closed items, schema migrations, and
  age-encrypted backups with verified restores.

Security findings follow NIST SP 800-39 risk responses: they are never parked or
abandoned, and every gate on them is decided at your desk.

- [Design](https://github.com/jknyght9/codersforge/blob/main/docs/DESIGN.md)
- [Public contract](https://github.com/jknyght9/codersforge/blob/main/docs/CONTRACT.md)
- [EPIC-0001 — Core state](https://github.com/jknyght9/codersforge/blob/main/docs/specs/EPIC-0001-core-state.md)
- [Changelog](https://github.com/jknyght9/codersforge/blob/main/CHANGELOG.md)
- [Contributing](https://github.com/jknyght9/codersforge/blob/main/CONTRIBUTING.md) ·
  [Security](https://github.com/jknyght9/codersforge/blob/main/SECURITY.md) ·
  [Code of Conduct](https://github.com/jknyght9/codersforge/blob/main/CODE_OF_CONDUCT.md)

Licensed under the Apache License, Version 2.0. See
[LICENSE](https://github.com/jknyght9/codersforge/blob/main/LICENSE) and
[NOTICE](https://github.com/jknyght9/codersforge/blob/main/NOTICE).
