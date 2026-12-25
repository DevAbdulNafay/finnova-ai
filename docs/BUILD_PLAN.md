# BUILD PLAN

Goal: a deployed, public, honest demo by **Saturday December 5**, submitted on **Sunday December 6**, with **Monday December 7** as buffer. The Devpost deadline is December 7, 2026, 5:00 pm EST, which is **December 8, 3:00 am Pakistan time**. Treat December 6 as the real deadline.

Rules of engagement for agents: one milestone per session, tests first for core logic, commit when acceptance checks pass, never break an invariant in `AGENTS.md`.

## Schedule

| Date | Milestones | Human tasks (agents cannot do these) |
|---|---|---|
| Sat Nov 28 | M0 scaffold, contracts, API and web skeletons; start M1 | Create GitHub repo; get an Anthropic API key; create free accounts for the web host, the API host and a Postgres database; read the official hackathon rules and compare with `SUBMISSION.md` |
| Sun Nov 29 | Finish M1 synthetic data, M2 ingest | Line up 1 to 2 accountants for feedback (just ask now; meet later) |
| Mon Nov 30 | M3 metrics | Skim the metric outputs for sense |
| Tue Dec 1 | M4 findings and plan | Read generated findings for each business; **deploy the M0 skeleton (web, API, database) now** so hosting problems (streaming, CORS, cold starts) show up early |
| Wed Dec 2 | M5a verifier, then M5b narration | Review first real memos with your own eyes |
| Thu Dec 3 | M6a API and persistence; start M6b | Open the API's `/docs` page and inspect the database contents yourself |
| Fri Dec 4 | Finish M6b web Setup and Review; start M7 | Click through the deployed app at phone width |
| Sat Dec 5 | Finish M7 (client page, chat, verifier lab, how it works); M8 evaluation and deployment fixes | Accountant feedback session; screenshots; record video |
| Sun Dec 6 | Finish M8 leftovers; M9 submission | Submit on Devpost; test every link in an incognito window |
| Mon Dec 7 | Buffer only | Fix broken links if any |

This plan is about a day tighter than the single-framework version: M6 is split in two and M7 and M8 grew. If M6b is not done by the end of Fri Dec 4, start cutting from the list below immediately instead of hoping to catch up.

If you fall behind, cut in this order and never cut past the "never cut" line:
1. PDF export. 2. Second language. 3. Charts inside the memo (keep client-page charts). 4. `NUMBER_MODE=placeholder`. 5. Replay fallback. 6. Excel input (keep CSV). 7. The Playwright end-to-end test (keep API and component tests) and the scheduled purge script (keep the delete button and lazy expiry).
**Never cut:** verifier with fault injection, accountant approval gate enforced in the API, the evaluation, the "How it works" page, the test proving raw uploads are not stored.

## M0. Scaffold, contracts, API and web skeletons (4 to 5 hours)

**Do:** create the repo skeleton from `AGENTS.md`; `pyproject.toml` with `uv`; `schema.py` with every model in `SPEC.md` section 4; config stubs in `config/` (`taxonomy.yaml`, `thresholds.yaml`, `actions.yaml`, `copy_en.yaml`, `forbidden_terms.yaml`, `structural_literals.yaml`, `chat_rules.yaml`); `LLMClient` protocol and `FakeClient`; `pytest.ini` with the `llm` marker; ruff config; `.env.example`; `.gitignore`. Also: a FastAPI app with `GET /api/health` and CORS from `WEB_ORIGIN`; SQLAlchemy models for the five tables in `SPEC.md` section 5A and the initial Alembic migration (SQLite default); `scripts/export_openapi.py`; a Next.js app (TypeScript, Tailwind) with one page that calls `/api/health` and shows the result; the `gen:api` script; GitHub Actions with a Python job and a web job.

**Accept:** `uv sync` works; `uv run pytest -q` passes (schema round-trip tests, a health endpoint test, migration up and down on SQLite); `uv run uvicorn api.main:app` and `npm run dev` both run and the web page shows the API's status; `npm test`, `npm run lint`, `npm run typecheck` pass; CI is green.

**Prompt:**
```
Read AGENTS.md, docs/SPEC.md (sections 4 and 5A) and docs/LLM_CONTRACT.md section 1. Do Milestone 0 from docs/BUILD_PLAN.md only.
Create the repo skeleton, pyproject with uv, all pydantic models from SPEC.md section 4 in src/client_translator/schema.py, the config YAML stubs (fill taxonomy.yaml fully from SPEC.md section 2 and thresholds.yaml fully from FINDINGS.md section 4), the LLMClient protocol and FakeClient, pytest/ruff config, and CI. Add the FastAPI app with GET /api/health, the five SQLAlchemy tables from SPEC.md section 5A with the initial Alembic migration on SQLite, scripts/export_openapi.py, and a Next.js (TypeScript, Tailwind) page that shows the health response using generated API types. Write schema round-trip tests, a health test, and a migration test. Do not implement any pipeline logic yet. Stop when the acceptance checks pass and summarize.
```

## M1. Synthetic data (3 to 4 hours)

**Do:** `scripts/generate_synthetic.py` per `DATA_AND_EVAL.md` section 1; three businesses, ground-truth files, Excel versions, the template, and the invalid files. Cash is the balancing item so books balance. Write the **assertions** from each business as tests.

**Accept:** generator is deterministic (same seed gives byte-identical CSVs); all balance sheets balance; assertion tests pass **once M3 exists** (until then, test only what the generator can check by itself such as balance and the planted day-targets).

**Prompt:**
```
Read AGENTS.md and docs/DATA_AND_EVAL.md. Do Milestone 1 only. Implement scripts/generate_synthetic.py with the three businesses, parameters and assertions in section 1. Cash must be the balancing item so the balance sheet balances. Generate CSVs, xlsx, ground_truth.json, the template workbook and data/invalid files. Add tests for determinism, balance, and the planted working-capital day targets. Parameters are starting points: tune them until the stated assertions can hold, and note any parameter you changed in docs/DECISIONS.md.
```

## M2. Ingest and validation (3 hours)

**Do:** `ingest/` loaders for two CSVs or one workbook (tolerant sheet names), taxonomy mapping, wide-to-dict conversion, all validation codes in `SPEC.md` section 2, plain-language messages naming row and column.

**Accept:** every file in `data/invalid/` yields exactly its code; the three synthetic businesses load with no errors and no warnings; unit tests cover each code.

**Prompt:**
```
Read AGENTS.md and docs/SPEC.md sections 2, 3 and 4. Do Milestone 2 only: src/client_translator/ingest/ with load(), validate(), and plain-language messages that name the row and column. Cover every validation code E101-E108 and W201-W206 with a test using the files in data/invalid. Tests first.
```

## M3. Metrics engine (4 to 5 hours)

**Do:** `metrics/catalog.py` (ordered, stable IDs), `compute.py`, `projection.py`, `formatting.py`. Implement every metric in `METRICS.md`, including availability rules, what-if metrics, and assumption strings. Write `tests/golden/metric_ids.json`.

**Accept:** the worked example in `METRICS.md` section 5 is a passing test; availability tests for N = 6, 9, 12, 24; division-by-zero tests; determinism test; golden outputs for the three businesses; and the metric assertions from `DATA_AND_EVAL.md` section 1 now pass.

**Prompt:**
```
Read AGENTS.md and docs/METRICS.md fully. Do Milestone 3 only. Use plan mode first: list the modules, the catalog ordering and how not_available is represented. Then implement tests first (the worked example in section 5 is test one), then the code. Formatting must follow section 4 exactly and be the only place numbers are formatted. Never produce NaN or infinity. When done, run the synthetic-data assertion tests from docs/DATA_AND_EVAL.md and report which pass.
```

## M4. Findings and memo plan (3 to 4 hours)

**Do:** `findings/rules.py`, `plan.py`, `actions.yaml` complete, threshold loader with segment overrides.

**Accept:** boundary tests for every rule; dedupe and ordering tests; plan selection tests for no-issue, one-issue, many-issue; ground-truth recall is 100% of `required` on all three businesses, with at most 1 unplanted high-severity finding each; findings golden files.

**Prompt:**
```
Read AGENTS.md and docs/FINDINGS.md fully. Do Milestone 4 only. Plan mode first. Implement rules exactly as in the tables, the plan selection in section 5, and tests for boundaries (below, at, above each threshold). Then run the ground-truth tests from docs/DATA_AND_EVAL.md. If a synthetic business does not trigger a required finding, report it and tell me whether to tune the data or the threshold; do not silently change either.
```

## M5. Verifier, then narration (two sessions, 6 to 8 hours total)

**M5a Verifier (no LLM):** `verify/numbers.py`, `check.py`, `report.py`, `faults.py`, config for structural literals and forbidden terms.
**Accept:** extraction table tests for every row of `LLM_CONTRACT.md` 6.1; each violation code reproducible; all 8 faults detected 100% on all three businesses; zero false rejects on templated clean memos; property test passes.

**M5b Narration:** `privacy/` masking and input builder, prompts as files, Anthropic client with forced tool use, retry-drop-fallback loop, memo assembly.
**Accept:** with `FakeClient`: good memo passes; each bad fixture follows the right path (retry success, exhaustion then drop, fallback text); with a real key (`-m llm`): a memo for each synthetic business validates and reports first-try figure traceability.

**Prompts:**
```
(M5a) Read AGENTS.md and docs/LLM_CONTRACT.md section 6. Do Milestone 5a only: the verifier, with no LLM involved. Plan mode first. Write the extraction table tests before the regex. Implement claim-scoped matching, all violation codes, structural literals, forbidden terms, and all 8 fault injectors. Prove every fault is detected on all three synthetic businesses using memos built by templating display strings. Never weaken a test to pass.

(M5b) Read AGENTS.md and docs/LLM_CONTRACT.md fully. Do Milestone 5b only. Implement privacy masking and build_narration_input (no raw rows, no business name), the prompt files exactly as written, the Anthropic client using forced tool use behind the LLMClient interface (check current Anthropic docs for model names and supported parameters, keep names in env vars), and the retry/drop/fallback loop from section 6.5. Test everything with FakeClient first. Then add live tests marked llm.
```

## M6a. API and persistence (5 to 6 hours)

**Do:** the routers and repository from `SPEC.md` section 5A except chat, lab, and export: `POST /api/validate`, `POST /api/workspaces` (SSE stream, `FIXTURE_MODE` first), regenerate, `GET /api/workspaces/{id}`, claim verify and edit, approve, delete, public status, copy, demos, template, metrics catalog; token creation, hashing and checks; expiry and `scripts/purge_expired.py`; the in-process rate limiter; OpenAPI export and generated web types.

**Accept:** API tests on SQLite (`TestClient`): missing or wrong token gives 404 on every protected route; edit to a wrong value returns 422 with violations; an override needs a note; approve returns a client token and refuses while violations exist; editing after approval invalidates the client token; delete cascades; expired workspaces are purged; creating a workspace persists computed results and **a database dump contains no account label and no per-category monthly series for any of the three businesses**; the SSE stream emits the five steps and a heartbeat; OpenAPI types are up to date in CI.

**Prompt:**
```
Read AGENTS.md and docs/SPEC.md sections 5A, 9 and 11. Do Milestone 6a only. Plan mode first: list the routers, the repository functions, how tokens are hashed and checked, and how the SSE stream is produced. Tests first for the access rules (404 on bad tokens, client refused before approval, delete cascade) and the test that scans the database for raw labels. Routers contain no business logic; they call the core package. Run everything with FIXTURE_MODE=1 and SQLite. Re-export OpenAPI and regenerate the web types. Tell me what to check by eye in /docs.
```

## M6b. Web: Setup and Review (8 to 10 hours)

**Do:** Setup page (demo cards, upload, context form, validation panel, progress panel fed by the SSE stream, link-with-token handling), Review page with source chips drawn from API spans (CSS tooltips, no tooltip library), edit with re-verification through the verify endpoint, verification badge, evidence panel, approval with stamp and "Copy client link". All product text from `GET /api/copy`. Build against the API in `FIXTURE_MODE`.

**Accept:** `UI_SPEC.md` section 11 checks 1 to 3 and 8; Vitest tests for chip focus and violation display; the web app contains no number formatting or verification logic (grep check).

**Prompt:**
```
Read AGENTS.md and docs/UI_SPEC.md sections 1 to 5 and 9 to 11. Do Milestone 6b only. Plan mode first. Build the Setup and Review pages in web/ against the API running with FIXTURE_MODE=1. The web app must not format numbers, verify text, or decide approval: it renders API responses. Source chips come from the spans in the API response, with CSS-only tooltips that also open on keyboard focus. Token handling follows UI_SPEC.md section 3. All strings come from /api/copy. Write Vitest tests. Tell me what to check by eye at 390 px and desktop width.
```

## M7. Client view, chat, verifier lab, how it works (8 to 10 hours)

**Do:** API: client endpoints, chat with the pre-LLM gate and post-LLM verification, HTML export, lab inject and recover. Web: locked client page driven by the public status endpoint, Recharts charts with templated captions, chat with source chips, Verifier lab with labeled fault injection and real recovery, How it works page.

**Accept:** `UI_SPEC.md` checks 4 to 7 and 9; chat tests from `LLM_CONTRACT.md` section 10 with `FakeClient`; all 8 faults rejected through the lab endpoints; the 40-prompt file `eval/chat_prompts.yaml` exists; the 20-question cap holds after a server restart (it is counted from the database).

**Prompt:**
```
Read AGENTS.md, docs/UI_SPEC.md sections 6 to 8, docs/SPEC.md section 5A, and docs/LLM_CONTRACT.md section 8. Do Milestone 7 only. API first, with tests: client endpoints (404 before approval), chat with the pre-LLM gate and post-LLM verification, HTML export, lab inject and recover. Then the web pages: client view, Recharts charts with templated captions, chat, Verifier lab with labeled fault injection, How it works. Create eval/chat_prompts.yaml with the 40 prompts in docs/DATA_AND_EVAL.md E5. Tests with FakeClient first. The one Playwright test goes in last.
```

## M8. Evaluation, deployment, hardening (6 to 8 hours)

**Do:** `scripts/run_eval.py` and `docs/EVAL_REPORT.md`; replay cache (P1); deploy the web app, the API, and Postgres; run the API tests once against Postgres; `alembic upgrade head` as part of deploy; set `WEB_ORIGIN`, `NEXT_PUBLIC_API_URL`, secrets, and `RETENTION_DAYS` on the hosts; README polish (real retention value, database provider and region, cold-start note); error states; `requirements.txt` exported with `uv export --no-hashes` if the API host needs it.

**Accept:** eval runs end to end (live and fake); report tables filled with real numbers; the deployed app completes the full flow (demo, generate, edit, approve, client link, chat, delete) in a clean incognito window; the streaming generation works on the real host; API failure shows the labeled replay or a clear error; no secrets in git history; the deployed database contains no raw labels after a run.

**Prompt:**
```
Read AGENTS.md and docs/DATA_AND_EVAL.md section 2. Do Milestone 8 only: scripts/run_eval.py implementing E1 to E6 as specified, writing eval/results/<timestamp>.json and filling docs/EVAL_REPORT.md. Add the labeled replay cache, deployment files and environment documentation for the web host, the API host and Postgres, run the API tests against Postgres, and README polish. Do not invent any number: the report must come from the script's output.
```

## M9. Submission (human-led, agents help with text)

Use `docs/SUBMISSION.md`. Update the original project description doc with real model names, real stack, real evaluation numbers, real team information, and working links. Record the video, take screenshots, test every link in an incognito window, submit a day early.

## How to get the best results from vibe-coding agents

1. **Start every session by naming the milestone** and telling the agent to read `AGENTS.md` first. Do not paste the whole spec; point to sections.
2. **Use plan mode** (Claude Code) or ask for a plan before code for M3, M4, M5, M6.
3. **Tests are the guardrail.** Ask the agent to write the tests from the spec first, then make them pass. If a test is wrong, fix the spec, not the test, unless the spec is clearly mistaken; then record it in `DECISIONS.md`.
4. **Review the diff** of anything in `verify/` and `findings/` yourself. These are the heart of the product.
5. **Keep sessions small.** If a session runs past a few hours or the agent starts repeating itself, commit and start a fresh session with the milestone prompt.
6. **For UI,** agents cannot see the page. Run it yourself and describe problems in words, or paste screenshots if your tool supports images.
7. **Parallel work** is safe only after `schema.py` is merged: for example one worktree for M2 and M3, another building the web app against the API in `FIXTURE_MODE` (after the OpenAPI types are generated).
8. **Ask for a short end-of-session summary:** what changed, what is untested, what is next.
9. **For anything that stores data,** ask the agent to add a test that dumps the database and searches it for raw account labels. Do not accept "it only stores computed values" without that test.
