# MEMO — start here (fresh-session catch-up)

Read this first. It tells you what this project is, where we are, and what to do
next, so you don't have to re-read everything. For full detail: `AGENTS.md`,
`CLAUDE.md`, and the specs in `docs/`. If this file disagrees with those specs,
the specs win — and update this file.

Last updated: 2026-12-03 (after Milestone 6b — web Setup + Review, pushed & CI-green).

## What this project is

**Client Translator** — a hackathon project (deadline Sat Dec 6 2026, submit Dec 7).
An accountant uploads a P&L and balance sheet (CSV/Excel, 12+ months). The system:
1. computes financial **metrics** (pure Python, no AI),
2. applies rules to produce **findings** (problems/good news),
3. an **LLM writes a one-page plain-language memo** from the findings only,
4. a **verifier** checks every number in that memo against the computed values,
5. the accountant approves, then the client gets the memo + a chat limited to their
   own numbers.

**The whole point / golden rules (never break these):**
- The LLM never does math and never invents numbers. All numbers come from the
  `metrics/` and `findings/` code.
- The LLM only sees aggregated metrics/findings — never raw rows or the business
  name (name is replaced with `{{BUSINESS}}`).
- Every number in any LLM text must pass the verifier before a human sees it.
- Never silently fix a number: retry (max 2), then drop the claim.
- Nothing reaches the client without accountant approval (enforced in the API, not
  just the UI).
- No tax/legal/investment advice (enforced by code before AND after the LLM).
- Core code (`src/client_translator/`) never imports web/DB/UI packages.
- Raw uploads are never stored — only computed results (a DB-scan test proves it).
- Access is by unguessable tokens; a wrong token returns **404** (never 403), and
  tokens are never logged.
(Full list: `AGENTS.md` "Non-negotiable invariants".)

## Stack & layout (short)

- **Core (Python 3.12, `uv`):** `src/client_translator/` — `schema.py` (shared
  pydantic models = the contracts), `ingest/`, `metrics/`, `findings/`, `verify/`,
  `llm/`, `privacy/`, and `render/` (only `__init__.py` so far — HTML export is M7).
- **API:** `api/` (FastAPI + SQLAlchemy/Alembic, SQLite local). Thin — calls core.
  Routers so far: `health`, `meta` (copy/demos/template/catalog/public-status),
  `validate`, `workspaces` (SSE create+regenerate, get, claim verify/edit, approve,
  delete). **No client/chat/lab/export routers yet** — those are M7.
- **Web:** `web/` (Next.js 16, App Router, Tailwind). **Pages built: Setup (`/`) and
  Review (`/w/[id]/review`).** Thin — renders what the API returns; formats no number,
  verifies nothing, decides no approval; all product text from `GET /api/copy`.
- **Config lives in `config/`** (thresholds, taxonomy, copy, forbidden terms,
  `chat_rules.yaml`, etc.), not in code.
- **Tests:** `tests/unit/`, `tests/golden/`, `tests/api/` (Python); `web/tests/` (Vitest),
  `web/e2e/` (Playwright, M7).
- **Plan of record:** `docs/BUILD_PLAN.md` (milestones). Decisions log:
  `docs/DECISIONS.md` (append a line when you choose something the spec left open).

## Important current facts (read these — they bite)

- **No Anthropic key.** The user can't afford one, so the live LLM is **Groq**
  (free). `llm/build_live_client` picks the provider from `LLM_PROVIDER` (default
  Groq, model `qwen/qwen3.8-27b`, OpenAI-compatible JSON mode in `llm/groq_client.py`).
  The 3 `-m llm` tests look for `ANTHROPIC_API_KEY`, so they **always skip** here —
  that's expected, not a failure. Narration was verified live on Groq.
- **Build the web app against the API in `FIXTURE_MODE=1`** (set it when running
  uvicorn) so nothing blocks on the LLM. Web component tests use fixtures, not a live API.
- **CI (`.github/workflows/ci.yml`) runs MORE than lint/typecheck/test.** It also runs
  **`npm run build`** (Next production build) and **`ruff format --check`**. Run the
  WHOLE gate locally or CI goes red even when the others pass. (M6b's first commit went
  red because `next build` couldn't prerender a route that read `params` outside
  `<Suspense>` — fixed in `352ef03`.)

## How to work (project rules)

- **One milestone per session.** Do the current milestone only; don't start the next.
- **Tests first** for core logic and API access rules. Never weaken a test to pass.
- Use **plan mode** for the thinking-heavy milestones (M7 included).
- Never call the real LLM in unit tests — use `FakeClient` (tests not marked `llm`).
- Commit at the end of a milestone, message like `M7: client view, chat, lab`.
- **Pushing:** the user reviews first. Run the full gate, then WAIT for the user to
  say "push it". Don't push on your own.
- End commit messages with: `Co-Authored-By: Claude Opus 4.8 <noreply@anthropic.com>`
- Any API response change ⇒ re-export OpenAPI AND regenerate web types (see commands).

## Commands (the ones you'll actually use)

```bash
# --- Python core + API ---
uv sync                                 # install
uv run pytest -q                        # all Python tests (must pass with NO key; 3 llm skip)
uv run ruff check . && uv run ruff format --check .   # CI runs BOTH
uv run alembic upgrade head             # build/migrate local SQLite db
FIXTURE_MODE=1 uv run uvicorn api.main:app --reload --port 8000   # run API without the LLM
uv run python scripts/export_openapi.py # after ANY API response change

# --- Web (web/) ---
cd web && npm install
cd web && npm run gen:api                # regenerate web types from api/openapi.json
cd web && npm run dev                    # http://localhost:3000
cd web && npm run lint && npm run typecheck && npm test && npm run build   # FULL web gate (CI runs build too)
cd web && npm run e2e                    # Playwright (M7)
```

Windows machine; shell is PowerShell (a Bash tool is also available). Use `uv run ...`;
the plain system `python` is NOT the project env. In PowerShell set env vars like
`$env:FIXTURE_MODE=1` before uvicorn.

## Git / repo

- Active repo: `https://github.com/Muhammadzainattiq/hack2.git` (remote `origin`),
  owned by a teammate; the user (Mustafa) pushes as a collaborator.
- Branch: `main`. Every milestone (M0–M6b) was committed straight to `main`.
- Latest commit: `352ef03  M6b: fix review route prerender` (pushed, CI green).

## WHERE WE ARE

**Done & pushed (all on `main`):** M0 (scaffold/contracts/skeletons), M1 (synthetic
data), M2 (ingest+validation), M3 (metrics), M4 (findings+memo plan), M5a (verifier),
M5b (narration), **M6a (API + persistence) + the free Groq provider** (`4d208fb`), and
**M6b (web Setup + Review)** (`6423357`, prerender fix `352ef03`).

**M6b — what the web app has now:**
- **Setup page `/`**: demo cards / upload, context form, validation panel, SSE progress
  (5 steps + verify retries), one-time private link with copy button.
- **Review page `/w/[id]/review`**: memo with **source chips** (CSS-only tooltips, open on
  hover AND keyboard focus), per-claim **Edit** → re-verify via the API (422 shows the
  violation inline; confirm-with-note records an override), **verification badge** + log,
  **evidence panel** (findings/assumptions/data-quality/metrics catalog, searchable), and a
  sticky **Approve** panel (blocked while a figure is unresolved) → stamp + copy client link.
- Helpers: `web/lib/{api,memo,token,copy,stream,date,badge}.ts(x)`,
  `web/components/{app-shell,setup/*,review/*}`. Copy added to `config/copy_en.yaml`
  (`ui.*`, `rule_labels`, `ui.review.violations`, `section_titles`, `approval_stamp`, …).
- Status at push: web lint/typecheck/**build**/18 Vitest tests green; Python ruff +
  470 pass / 3 llm-skip green.
- **Still TODO (human):** eyeball the app at 390px and desktop per `docs/UI_SPEC.md` §11.

**Not deployed anywhere live yet** (deployment is M8). A skeleton deploy was meant for
~Dec 1 and has NOT been done — it's the main schedule risk (SSE/CORS/cold-starts only
surface on a real host). Consider standing up a thin deploy in parallel with M7.

## WHAT'S NEXT → Milestone 7 (client view, chat, verifier lab, how-it-works)

This is a big one. **Read `AGENTS.md`, `docs/UI_SPEC.md` §6–8, `docs/SPEC.md` §5A, and
`docs/LLM_CONTRACT.md` §8 (chat) & §10 (chat tests). Use plan mode.** Order of work:
**API first (tests first) → then web pages → Playwright e2e last.** Build web against the
API in `FIXTURE_MODE=1`.

**API (in `api/`, routers stay thin; logic in core; tests first):**
- **Client endpoints** (`X-Client-Token`, exist only after approval): return the approved
  memo, chart series, copy, and chat. **404 before approval and on any wrong token** (never
  403). Drive the web client page off `GET /api/public/{id}/status` (already exists).
- **Chat** (`src/client_translator/llm/chat.py`, new): a **pre-LLM gate** (refuse
  tax/legal/investment + out-of-scope using `config/chat_rules.yaml` and LLM_CONTRACT §8),
  then the LLM answers from the workspace's metrics/findings only, then **post-LLM
  verification** (reuse `verify/`), then fixed refusal/out-of-scope/cannot-confirm copy
  (already in `config/copy_en.yaml` under `chat:`). **20-question cap counted from the DB**
  so it survives a server restart. Answers carry source chips like the memo.
- **HTML export** (`src/client_translator/render/` + `render/templates/memo.html`): the
  approved memo as standalone HTML, including the approval stamp and assumptions. (PDF is P1 —
  cut first if short on time.)
- **Verifier lab** endpoints: inject one of the **8 faults** (`docs/LLM_CONTRACT.md` 6.6 /
  `verify/faults.py`) and run the real recovery (regenerate-with-violations, or drop+fallback).
- Reuse: `verify_text_detailed` (source spans), the `narrate` retry/drop/fallback pattern,
  `FakeClient`/`fixtures.py` for tests. After new responses: export OpenAPI + `gen:api`.

**Web (in `web/`, thin; all text from `GET /api/copy`):**
- **Client view `/c/[id]`**: locked before approval (shows `locked_message`); after approval,
  read-only memo (same chips), **Recharts charts** — (1) monthly revenue + gross margin,
  (2) cash by month with the 3-month projection dashed + shaded band below the floor, both
  with **code-templated captions** (NOT LLM) — using stored monthly totals only. Chat box
  with suggested questions, source chips under answers, distinct neutral style for refusals,
  "N questions left". Footer disclaimer. "Download memo (HTML)". **Add `recharts` to
  `web/package.json`** and note it in `docs/DECISIONS.md`.
- **Verifier lab `/w/[id]/lab`**: fault dropdown + Inject (banner: "Test mode: injected by
  us, not the model"), show the rejection + violation code + highlighted token, Run recovery,
  before/after figure counts, searchable metric catalog.
- **How it works `/how-it-works`**: inline-SVG pipeline, "What AI does / does NOT do", exact
  model/service names from the health endpoint, limitations, "All demo data is synthetic",
  the privacy statement matching `docs/SPEC.md` §9 verbatim, links to repo + eval report.
- Routes already map in `docs/UI_SPEC.md` §3. Reuse `app-shell`, `source-chip`, `memo`,
  `lib/{api,token,copy}`.

**Also:** create `eval/chat_prompts.yaml` with the 40 prompts from `docs/DATA_AND_EVAL.md`
E5. The **one Playwright test** goes in last: demo load → generate → edit-to-wrong-value
blocked → approve → client page unlocks → chat refusal.

**Acceptance (do not skip):** `docs/UI_SPEC.md` §11 checks 4–7 and 9; chat tests from
`docs/LLM_CONTRACT.md` §10 with `FakeClient`; all 8 faults rejected through the lab
endpoints; the 20-question cap holds after a server restart. Then run the **full** gate
(Python + web incl. `npm run build`), summarize, and WAIT for "push it".

After M7: **M8** (eval report + deploy web/API/Postgres + hardening), **M9** (submission:
fill `docs/SUBMISSION.md` with real numbers, video showing the verifier rejecting a number,
screenshots, test links in incognito, submit on Devpost).
