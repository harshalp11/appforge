# AppForge — Autonomous App-Builder Agent

A user describes an application in plain English. A team of coordinated AI
agents plans it, writes the code, tests it, fixes its own bugs, and deploys
it — returning a live, working URL with no human touching the code in
between.

Full architecture, data model, state machine, and sandboxing strategy:
see [`docs/design.md`](docs/design.md).

## Status

🚧 Session 1 — infra scaffold. `/health` endpoint only. Agents, queue, and
sandbox come in later sessions (see `docs/design.md` §10 for the full
folder structure and build order).

## Scope (v1 MVP)

Builds single/few-page CRUD web apps (todo list, expense tracker, note app,
simple dashboard) with basic auth and a small relational schema. Explicitly
does **not** attempt microservices, realtime features, payments, or complex
third-party integrations in v1 — see `docs/design.md` §2 for why that's a
deliberate choice, not a limitation.

## Running locally

1. Copy the env template and fill in values:
   ```bash
   cp .env.example .env
   ```
   Leave `LLM_PROVIDER=ollama` to run entirely free/local — no API key
   needed. Install [Ollama](https://ollama.com) separately and pull a
   model:
   ```bash
   ollama pull llama3.1:8b
   ```

2. Start the stack:
   ```bash
   docker-compose up --build
   ```

3. Confirm it's alive:
   ```bash
   curl http://localhost:8000/health
   ```

## Tech stack

FastAPI · PostgreSQL · Redis + Celery · LangGraph · Docker (sandbox
isolation) · Ollama (local LLM) or Claude/OpenAI API (optional, paid)

See `docs/design.md` §9 for the full stack rationale.
