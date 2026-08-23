# AppForge — Autonomous App-Builder Agent
### System Design Document (LLD)

---

## 1. Motive

A user describes an application in plain English. A team of coordinated AI agents
plans it, writes the code, tests it, fixes its own bugs, and deploys it — returning
a live, working URL with no human touching the code in between.

This document scopes the project honestly (an MVP, not "builds anything"), and
defines the architecture, data model, state machine, and sandboxing strategy
needed to build it for real.

---

## 2. Scope (MVP)

**In scope — v1 can reliably build:**
- Single-page or few-page CRUD web apps (todo list, expense tracker, note app,
  recipe finder, simple dashboard)
- A form + list + basic filtering/sorting UI
- Simple auth (email/password, session-based)
- A small relational schema (1–4 tables)
- REST API backend + a frontend that consumes it

**Explicitly out of scope for v1** (call this out in your README/demo — it reads
as maturity, not limitation):
- Multi-service/microservice apps
- Real-time features (websockets, chat)
- Payment integration
- Complex third-party API integrations

**Stretch roadmap (v2+):** template library the Planner can pick from to widen
supported app types; multi-file parallel coding; user-in-the-loop editing after
generation.

Scoping it like this is a *feature* to say out loud in interviews: it shows you
know the difference between "demo magic" and "production honesty."

---

## 3. High-Level Architecture

```
┌─────────────┐     ┌──────────────┐     ┌───────────────┐
│   Frontend   │────▶│   FastAPI    │────▶│  Job Queue     │
│ (build UI,   │◀────│   Gateway    │◀────│ (Celery+Redis) │
│ live logs)   │     └──────────────┘     └───────┬────────┏
└─────────────┘                                    ▼
                                          ┌──────────────────┐
                                          │  Orchestrator     │
                                          │  (LangGraph)       │
                                          └────────┬───────────┘
                     ┌─────────────┬────────────────┼───────────────┬─────────────┐
                     ▼             ▼                ▼               ▼             ▼
               ┌──────────┐ ┌────────────┐   ┌────────────┐  ┌───────────┐ ┌───────────┐
               │ Planner  │ │ Architect  │   │  Coder(s)  │  │  Tester   │ │ Deployer  │
               └──────────┘ └────────────┘   └────────────┘  └─────┬─────┘ └───────────┘
                                                                     │
                                                              ┌──────▼──────┐
                                                              │   Fixer     │
                                                              │ (loops back │
                                                              │ to Tester)  │
                                                              └─────────────┘

                                          ┌──────────────────┐
                                          │ Sandbox Runner     │
                                          │ (Docker-in-Docker) │
                                          └──────────────────┘
```

---

## 4. Agent Responsibilities

| Agent | Input | Output | Notes |
|---|---|---|---|
| **Planner** | User prompt | Structured spec (JSON): pages, entities, features | First LLM call — forces the vague prompt into something machine-usable |
| **Architect** | Spec | File tree, DB schema, chosen stack | Decides tech decisions once, so Coder agents don't disagree with each other |
| **Coder(s)** | File tree + schema | Actual source files | Can run in parallel per-file/module for speed |
| **Tester** | Generated code | Pass/fail + structured error output | Runs inside the sandbox, never on the host |
| **Fixer** | Failing test output + code | Patched code | Loops back to Tester; capped at N retries (e.g. 3) |
| **Deployer** | Passing codebase | Live URL | Builds container, pushes to hosting target |

All agents communicate through a **shared build context object**, not free-form
chat — this keeps state explicit and debuggable (important for LLD credibility).

---

## 5. State Machine

```
QUEUED → PLANNING → SCAFFOLDING → CODING → TESTING ─┬─▶ FIXING ─▶ TESTING (loop)
                                                       │
                                                       └─▶ DEPLOYING → LIVE

Any state → FAILED  (max retries exceeded, timeout, or unrecoverable error)
```

Each transition is written to the DB (`ReviewRun`-style row per build) so the
frontend can poll/stream progress and a failed build can be inspected later —
this is what makes the "live progress" UI possible.

---

## 6. Data Model (Postgres)

```
Build
 ├─ id (PK)
 ├─ user_prompt (text)
 ├─ spec (jsonb)              -- Planner output
 ├─ status (enum)             -- see state machine
 ├─ retry_count (int)
 ├─ deployed_url (text, null)
 ├─ created_at / updated_at

BuildStep
 ├─ id (PK)
 ├─ build_id (FK → Build)
 ├─ agent_name (text)         -- planner/architect/coder/tester/fixer/deployer
 ├─ status (enum)             -- started/succeeded/failed
 ├─ input_snapshot (jsonb)
 ├─ output_snapshot (jsonb)
 ├─ error (text, null)
 ├─ timestamp

GeneratedFile
 ├─ id (PK)
 ├─ build_id (FK → Build)
 ├─ path (text)
 ├─ content (text)
 ├─ version (int)             -- bumps each time Fixer edits it
```

`BuildStep` is what makes this defensible in an interview: you can point to a
row and say "here's exactly what each agent saw and produced."

---

## 7. Sandbox Isolation Strategy

Generated code is **untrusted by definition** — it must never run on the host.

- Each build gets a fresh, disposable Docker container (Docker-in-Docker or a
  sibling-container pattern via the host's Docker socket, restricted).
- Container has: no network access except a controlled package registry proxy,
  a CPU/memory/time limit, no access to the host filesystem beyond a mounted
  scratch dir for that build only.
- Tester and Fixer never execute code directly — they only ever get back
  *structured results* (stdout/stderr, exit code, parsed pass/fail) from the
  sandbox runner, never raw shell access.
- Container is destroyed immediately after each test run, win or lose.

This section is worth memorizing for interviews — "how do you safely execute
LLM-generated code" is one of the most common follow-up questions this project
will get.

---

## 8. Self-Healing Loop (the centerpiece)

1. Tester runs generated code in sandbox → gets structured failure (e.g. stack
   trace, failing assertion, missing import).
2. Fixer receives: the failing file(s), the exact error, and the original spec
   — not the whole codebase, to keep context tight and cheap.
3. Fixer proposes a patch (diff-style, not a full rewrite) → applied →
   `GeneratedFile.version` increments.
4. Tester re-runs. Loop continues until tests pass or `retry_count` hits the
   cap (e.g. 3), at which point the build fails gracefully and reports exactly
   where it got stuck.

Capping retries and failing gracefully (rather than looping forever) is a
deliberate design choice worth stating explicitly in your README — it shows
you thought about cost and failure modes, not just the happy path.

---

## 9. Tech Stack

| Layer | Choice | Why |
|---|---|---|
| API | FastAPI | Async, fast to build, good for streaming build status |
| Orchestration | LangGraph | Explicit state graph over agents, not implicit chat loops |
| Queue | Celery + Redis | Builds take minutes — must be async/background |
| DB | Postgres + SQLAlchemy + Alembic | Structured build history, migrations |
| Sandbox | Docker (DinD or sibling containers) | Isolation for untrusted generated code |
| Frontend | React (or simple HTML+SSE) | Live build logs via Server-Sent Events or WebSocket |
| Deployment target | Container registry + lightweight host (e.g. self-managed Docker host or a PaaS) | Generated apps need somewhere real to go live |
| LLM | Claude/GPT via API | Swappable behind a thin client wrapper |

---

## 10. Folder Structure

```
appforge/
├── app/
│   ├── main.py
│   ├── config.py
│   ├── api/
│   │   ├── builds.py            # POST /builds, GET /builds/{id}, SSE stream
│   │   └── schemas.py
│   ├── queue/
│   │   ├── celery_app.py
│   │   └── tasks.py              # run_build_pipeline(build_id)
│   ├── agents/
│   │   ├── planner.py
│   │   ├── architect.py
│   │   ├── coder.py
│   │   ├── tester.py
│   │   ├── fixer.py
│   │   ├── deployer.py
│   │   ├── graph.py               # LangGraph wiring + retry logic
│   │   └── prompts/
│   ├── sandbox/
│   │   ├── runner.py
│   │   ├── docker/Dockerfile.sandbox
│   │   └── result_parser.py
│   ├── deploy/
│   │   └── deployer_client.py     # pushes container to hosting target
│   ├── db/
│   │   ├── models.py
│   │   ├── database.py
│   │   └── crud.py
│   ├── state_machine/
│   │   └── build_state.py
│   └── frontend/                  # or separate repo
├── tests/
├── docker-compose.yml
├── Dockerfile
├── alembic/
├── README.md
└── docs/
    └── design.md                  # this file
```

---

## 11. Risks & Trade-offs (say these out loud in interviews)

- **Cost**: multiple LLM calls per build, plus retries — needs token budgeting
  and a hard retry cap.
- **Non-determinism**: same prompt won't always produce identical output —
  document this as a known limitation, not hidden.
- **Security**: sandbox escape is the top risk — resource limits + no host
  access + short-lived containers are non-negotiable.
- **Scope creep**: the temptation to support "any app" — resist it; a narrow,
  reliable MVP beats a broad, flaky one.

---

## 12. Demo Script (for interviews)

1. Type a one-line prompt live.
2. Show the live build log streaming (Planning → Coding → Testing).
3. **Deliberately point out** when Tester fails and Fixer kicks in — this is
   the moment to narrate out loud.
4. End on the live URL opening in a browser, working.

This script is designed so the self-healing loop is *seen*, not just claimed.
