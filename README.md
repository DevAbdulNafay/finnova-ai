# Finnova — Numbers-Locked Financial Intelligence

**Financial reports clients understand — with zero hallucinated numbers.**

[![Live App](https://img.shields.io/badge/Live%20Demo-finnova--client--translator.vercel.app-1C1D22?style=flat-square)](https://finnova-client-translator.vercel.app)
[![AI Engine](https://img.shields.io/badge/AI-Adaption%20Labs%20Responses%20API-245C3E?style=flat-square)](https://adaptionlabs.ai)
[![Tests](https://img.shields.io/badge/Automated%20Tests-637%20Passing-34547A?style=flat-square)](#verification--qa)

Finnova turns raw Profit & Loss (P&L) and Balance Sheet spreadsheets into accountant-approved plain-English memos and a grounded **Adaption Labs** RAG financial advisor where **every single digit is deterministically verified** before any client sees it.

---

## Core Architecture

```
Upload (.xlsx / CSVs) ──► Deterministic Python Engine ──► Adaption Labs Responses API ──► Post-LLM Verifier & Approval
   (RAM-only, zero           (KPIs, Findings, Trends,        (Stateless Memo Narration +     (Digit & Unit Lock, Retry,
    raw file storage)         What-If Cash Levers,            Agentic Memory RAG Chat)        Verifier Lab, Client Portal)
                              {{BUSINESS}} Masking)
```

### Why Finnova Is Different
1. **Software Computes Every Number:** The LLM never performs arithmetic, rounding, or estimation. All ratios, cash runway projections, findings, and **what-if cash recovery levers** are computed deterministically in Python (`src/client_translator/metrics/` & `findings/`).
2. **Native Adaption Labs Integration (`src/client_translator/llm/adaption_client.py`):**
   - Calls `POST https://api.prod.adaptionlabs.ai/api/v1/responses` (`gemma-4-31b-it` by default, zero extra runtime dependencies).
   - **Stateless Memo Narration (`agentic_memory: false`):** Enforces strict multi-tenant isolation across different accounting clients.
   - **Finnova AI Studio (`agentic_memory: true` + Financial RAG):** Ranks relevant findings, verified metrics, monthly trajectory, and computed `what-if` recovery levers per user question.
3. **Deterministic Post-LLM Number Verifier & Fault Lab:**
   - Extracts every numeric token (`$`, `%`, `pp`, `days`, `weeks`, `months`, ratios) from every generated claim and chat reply and verifies exact magnitude and unit against cited metric IDs.
   - Automatic self-correction retry on violations; safe claim dropping if retries exhaust.
   - Interactive **Verifier Lab** (`/w/{id}/lab`) lets reviewers inject 8 real fault types (`digit_swap`, `magnitude_shift`, `unit_swap`, `advice_injection`, etc.) and watch the verifier catch them live.
4. **Privacy & Accountant-in-the-Loop Governance:**
   - Uploaded spreadsheets are parsed strictly in RAM and immediately discarded.
   - Business names are masked as `{{BUSINESS}}` before leaving the server.
   - Client portals, HTML exports, and AI Chat remain cryptographically locked (`HTTP 404`) until an accountant explicitly approves the memo.

---

## Tech Stack

| Layer | Technology |
|---|---|
| **AI Engine** | Adaption Labs Responses API (`POST /api/v1/responses`, `agentic_memory`) |
| **Backend** | FastAPI (Python 3.12), Pandas, OpenPyXL, Pydantic v2, SQLAlchemy 2, Alembic |
| **Database** | Neon Serverless PostgreSQL (`sin1`, SQLite for local dev) |
| **Frontend** | Next.js 16 (Turbopack), React 19, TypeScript, Tailwind CSS v4, Recharts |
| **Auth & Index** | Firebase Auth & Cloud Firestore (`finnova-pro`) |
| **Hosting** | Vercel Services (unified HTTPS domain for Next.js + FastAPI) |

---

## Quickstart (Local Development)

### 1. Backend (FastAPI)
```bash
uv sync --locked
cp .env.example .env
# Option A — Run with Adaption Labs (recommended):
#   Set FIXTURE_MODE=0, LLM_PROVIDER=adaption, ADAPTION_API_KEY=pt_live_...
# Option B — Run offline without any API key:
#   Set FIXTURE_MODE=1
uv run alembic upgrade head
uv run uvicorn api.main:app --reload --port 8000 --no-access-log
```

### 2. Frontend (Next.js)
```bash
cd web
cp .env.example .env.local
npm ci
npm run dev
# Open http://localhost:3000
```

---

## Verification & QA

```bash
# Backend lint + 604 unit/API tests
uv run ruff check .
uv run pytest -q

# Frontend typecheck + lint + 33 Vitest tests + production build
cd web && npm run typecheck && npm run lint && npm test && npm run build
```

- **604** Python tests passing (ingest, metrics, findings, verifier, `AdaptionClient`, API lifecycle, adversarial chat gates)
- **33** Frontend tests passing (`ChatBox`, `SourceChip`, `ClaimEditor`, approval unlock, logout isolation)
- **21/21** Live route & security header checks (`X-Frame-Options: DENY`, `nosniff`, `private, no-store`)
- **19/19** Live production edge-case & adversarial QA checks (corrupt uploads, prompt injection, safety gate, multi-turn RAG, instant link revocation)

---

## Repository Structure

```text
api/                        FastAPI routers, SQLAlchemy models, Alembic migrations, SSE pipeline
deploy/                     Vercel Python ASGI entrypoint (fail-closed storage guard) & migrate script
src/client_translator/
  ingest/                   RAM-only CSV & Excel loader + structural/balance validator
  metrics/                  Deterministic financial ratios, cash projections & what-if levers
  findings/                 Rule-based issue detector & memo planner
  llm/                      AdaptionClient (Responses API + agentic_memory), RAG retriever, prompts
  verify/                   Numeric token parser, unit/magnitude verifier, fault-injection lab
  privacy/                  Business-name masking boundary
web/                        Next.js 16 frontend (Overview, Memo Studio, AI Insights, Finnova AI Studio)
tests/                      604 Python unit & API tests
config/                     YAML taxonomy, thresholds, actions, safety rules & product copy
```
