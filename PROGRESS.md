# AppForge — Build Progress / Handoff Notes

Use this file to catch up a new Claude session (or yourself) on exactly
what exists, what doesn't, and what's next. Update it at the end of every
session — don't let it go stale.

---

## Reference doc
`docs/design.md` — full LLD (architecture, data model, state machine,
sandbox strategy, folder structure). Treat it as the source of truth for
*what to build*. This file tracks *what's actually been built so far*.

---

## Status: Session 2 complete (Planner agent working, no queue yet)

### What exists and works
- **Infra**: `docker-compose.yml` runs Postgres + Redis + FastAPI app.
  `Dockerfile` builds the app image.
- **Config**: `app/config.py` — central settings, reads from `.env`.
  `LLM_PROVIDER=ollama` by default (free, local, no API key needed).
- **Health check**: `GET /health` — confirms app is up.
- **DB models**: `app/db/models.py` — `Build` and `BuildStep` tables only.
  (`GeneratedFile` not yet added — planned for Session 3.)
- **DB session + CRUD**: `app/db/database.py`, `app/db/crud.py`.
- **LLM client**: `app/llm/client.py` — thin wrapper, currently only
  `ollama` provider implemented. `anthropic`/`openai` branches are
  stubbed (raise `NotImplementedError`) for whenever paid API use is
  wanted.
- **Planner agent**: `app/agents/planner.py` +
  `app/agents/prompts/planner_prompt.py` — takes a raw user prompt,
  returns a structured JSON spec (app_name, pages, entities, features).
- **API**: `POST /builds` — creates a `Build` row, runs Planner
  **synchronously** (no queue yet — intentional, see below), saves the
  spec, returns it. `GET /builds/{id}` — fetch a build by id.

### Explicitly NOT done yet (do not assume these exist)
- No Celery/Redis queue wired up — `POST /builds` blocks on the LLM call
  directly. This is fine for Session 2 scope; queue is Session 3+ work,
  needed once more than one agent step exists per build.
- No Architect or Coder agents.
- No sandbox (`app/sandbox/`) — folder doesn't exist yet.
- No Tester, Fixer, or Deployer agents.
- No `state_machine/build_state.py` — `BuildStatus` enum lives directly
  in `app/db/models.py` for now; may get extracted later if transition
  logic gets non-trivial.
- No Alembic migrations generated yet — `alembic` is in
  `requirements.txt` but not initialized. Tables are currently created
  however the developer chose (e.g. `Base.metadata.create_all` or manual
  migration) — **confirm this before assuming the DB schema is live**.
- No frontend/dashboard.
- No GitHub App / webhook integration.

### Known constraints to respect
- **Cost-sensitive**: developer is on a tight budget. Keep using
  `LLM_PROVIDER=ollama` (local, free) for all development and testing.
  Only switch to a paid API for a small number of final polished demo
  runs, and only if/when the developer explicitly asks.
- **New to backend/infra work**: explain setup steps plainly (where to
  run a command, what file to open) rather than assuming familiarity.
  Keep instructions short and sequential.
- **Local hardware**: RTX 3050 Ti (4GB VRAM) — local Ollama model choice
  (`llama3.1:8b`, quantized) is sized for this. Don't suggest larger
  local models without flagging the VRAM constraint.

### Suggested next step (Session 3)
Add the queue (Celery + Redis, already provisioned in docker-compose but
commented out) and the Architect + Coder agents, scoped to exactly one
hardcoded app type (a todo list) before generalizing. See `docs/design.md`
§10 for the target folder structure once those are added.

---

## Session log
- **Session 1**: Infra scaffold (`docker-compose.yml`, `Dockerfile`,
  `main.py`, `config.py`, `.env.example`). `/health` endpoint only.
- **Session 2**: DB models + CRUD, LLM client wrapper (Ollama), Planner
  agent, `POST /builds` (synchronous, no queue yet).
