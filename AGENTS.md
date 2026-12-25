# AGENTS.md

You are building **Client Translator** for a hackathon with a hard deadline. Read this file fully before every session. The specs in `docs/` are the source of truth. If code and spec disagree, change the code, or propose a spec change in `docs/DECISIONS.md` and ask the human.

## What the product does (one paragraph)

An accountant uploads a P&L and balance sheet (CSV/Excel, 12+ months). Code computes metrics, rules produce findings, an LLM writes a one-page plain-language memo from the findings only, a verifier checks every number in the memo, the accountant approves, and the client gets the memo plus a chat restricted to their own computed numbers. The system is a Python core package, a FastAPI backend with a database, and a Next.js web app.

## Non-negotiable invariants

These are the point of the project. Never trade them for speed.

1. **The LLM never does arithmetic and never computes a metric.** All numbers come from `src/client_translator/metrics/` and `findings/`.
2. **The LLM only sees aggregated metrics and findings, never raw ledger rows or account labels.** Business names are replaced by a placeholder before any API call.
3. **Every number in any LLM-generated text must pass the verifier** (`src/client_translator/verify/`) before a human sees it. This applies to memo text, regenerated text, and chat answers.
4. **Never silently fix a number.** If verification fails: retry with the violation list (max 2 retries), then drop the offending claim. Never edit a figure in generated text.
5. **Nothing reaches the client without accountant approval.** This is enforced by the **API** (client endpoints refuse until approval), not only by the UI. The web app never decides whether a number is valid or a memo is approved; it displays what the API says.
6. **No tax, legal, or investment advice.** Refusal is enforced by code before and after the LLM, not only by prompt.
7. **No invented claims in docs or UI.** No fake benchmarks, no unmeasured time-saving claims, no "industry average" numbers. Thresholds are called "alert thresholds".
8. **Core logic has no web, UI, or database imports.** `src/client_translator/` must never import `fastapi`, `starlette`, `sqlalchemy`, or any UI package. The API and database live in `api/`; the UI lives in `web/`.
9. **Raw uploads are never persisted.** Uploaded files are parsed in memory during one API request and discarded. The database stores only computed results: metrics, findings, the plan, monthly aggregate totals used for charts, memos, verification reports, approvals, and chat messages. Never store file bytes, the parsed `Financials`, account labels, or per-category monthly values. A test must scan the database after a run to prove it.
10. **Access is by unguessable tokens, and a wrong token looks like "not found".** Never put a token in a log line, and never return 403 where 404 would stop id probing.

## Stack

**Backend and core:** Python 3.12, `uv`, pandas, pydantic v2, PyYAML, openpyxl, FastAPI with uvicorn, SQLAlchemy 2 with Alembic, `anthropic` SDK behind `llm/client.py` (provider interface), pytest, httpx (API tests), ruff.
**Database:** SQLite for local development and tests, Postgres (via `psycopg`) when deployed. Same code for both: use portable JSON columns and no Postgres-only features.
**Frontend:** Next.js (App Router) with TypeScript, Tailwind CSS, Recharts for charts, Vitest and React Testing Library for component tests, Playwright for one end-to-end test, ESLint.
**Shared types:** the API's OpenAPI schema is exported and turned into TypeScript types, so the web app never hand-writes API shapes.

## Commands

```bash
# backend and core
uv sync                                       # install
uv run alembic upgrade head                   # create or migrate the local SQLite database
uv run pytest -q                              # all Python tests (must pass with no API key)
uv run pytest -q -m llm                       # tests that call the real LLM API (need key)
uv run ruff check . && uv run ruff format .
uv run uvicorn api.main:app --reload --port 8000
uv run python scripts/export_openapi.py       # writes api/openapi.json
uv run python scripts/generate_synthetic.py   # regenerate demo data (seeded)
uv run python scripts/run_eval.py             # evaluation report
uv run python scripts/purge_expired.py        # delete expired workspaces

# web
cd web && npm install
cd web && npm run dev                         # http://localhost:3000
cd web && npm run gen:api                     # regenerate TypeScript types from api/openapi.json
cd web && npm test                            # Vitest component tests
cd web && npm run lint && npm run typecheck
cd web && npm run e2e                         # Playwright, API in FIXTURE_MODE on SQLite
```

## Repo map

```
api/                  FastAPI app only (thin; validates input, calls the core package and the db layer)
  main.py, deps.py, routers/   HTTP endpoints, token checks, rate limits
  db/                          SQLAlchemy models, session, repository functions
  migrations/                  Alembic
web/                  Next.js UI only (thin; calls the API, renders what it returns)
  app/                         routes (/, /w/[id]/review, /w/[id]/lab, /c/[id], /how-it-works)
  components/, lib/api.ts, tests/, e2e/
src/client_translator/
  schema.py           pydantic models shared by everything (the contracts)
  ingest/             loaders, taxonomy mapping, validation
  metrics/            catalog (IDs), compute, projection, formatting
  findings/           rules, actions, ranking
  llm/                provider client, narrate, chat, prompts/*.md, JSON schemas
  verify/             number extraction, normalization, checking, fault injection
  render/             memo HTML (used for the HTML export and optional PDF)
  privacy/            masking
config/               thresholds.yaml, taxonomy.yaml, actions.yaml, copy_en.yaml
data/synthetic/       generated demo businesses + ground_truth.json
scripts/              generate_synthetic.py, run_eval.py, export_openapi.py, purge_expired.py
tests/                unit/, golden/, api/, fixtures/
docs/                 specs (read-only unless a decision changes)
```

## How to work

- Do **one milestone per session** from `docs/BUILD_PLAN.md`. Do not start the next milestone.
- **Tests first** for ingest, metrics, findings, verifier, and the API's access rules. Those must have tests before UI work depends on them.
- Build the web app against **the API running in `FIXTURE_MODE=1`** so it never blocks on the LLM. Component tests use fixtures in `web/tests/fixtures/` copied from real API responses.
- Keep functions small and pure. Prefer explicit pydantic models over dicts at module boundaries. Routers contain no business logic.
- Type hints everywhere in Python; TypeScript `strict` on. Run `ruff`, `npm run lint` and `npm run typecheck` before finishing.
- All thresholds, taxonomy, copy, and action text live in `config/`, not in code. The web app fetches copy from the API; it has no inline strings for product text.
- Money is `Decimal` or `float` rounded only at display time via `metrics/formatting.py`. The web app never formats, rounds, or computes a figure; it shows the API's `display` strings.
- Every schema change in `api/` means: update migrations, re-export OpenAPI, regenerate web types.
- Commit at the end of each milestone: `git commit -m "M4: findings engine"`.
- If a spec detail is missing or ambiguous, choose the simplest option, write one line in `docs/DECISIONS.md` under "Agent decisions", and continue. Ask the human only if it changes scope or an invariant.

## Definition of done for any task

- Acceptance checks in `docs/BUILD_PLAN.md` for the milestone pass.
- `uv run pytest -q` is green, `ruff` is clean, and (once `web/` has code) `npm test`, `npm run lint`, `npm run typecheck` pass.
- Migrations are up to date and `uv run alembic upgrade head` works on a fresh SQLite file.
- No secrets committed. `.env` and `web/.env.local` are git-ignored.
- README quickstart still works.
- You listed what you changed and what is still unfinished.

## Things not to do

- Do not add accounts, passwords, OAuth, Docker, a background worker or queue, or a second frontend framework in v1.
- Do not store uploaded files, parsed financial rows, or account labels anywhere (database, disk, logs).
- Do not put business logic, number formatting, or verification in `web/` or in routers.
- Do not let the LLM pick, rank, or compute findings or actions. It phrases what code selected.
- Do not call the LLM in unit tests that are not marked `llm`.
- Do not use Postgres-only features; tests run on SQLite.
- Do not add dependencies without a one-line reason in `docs/DECISIONS.md`.
- Do not weaken a verifier test to make it pass.
