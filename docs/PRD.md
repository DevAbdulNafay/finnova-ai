# PRD: Client Translator

## 1. Problem

Small business owners (shopkeepers, tradespeople, boutique owners) receive financial reports full of ratios and categories. They are not finance people, so the report does not change what they do on Monday. Accountants then explain the same things repeatedly: why margin slipped, why cash feels tight while sales are up, which cost is growing too fast. That work is repetitive, often unbilled, and the first thing skipped near a deadline.

Generic AI summaries are not safe for this: a model can misread a column, do arithmetic wrongly, or invent a figure, and one wrong number destroys the client's trust in the whole report. That is why accountants do not use AI summaries today.

## 2. Product in one sentence

A tool where the **accountant** uploads two reports and gets back a **verified**, one-page, plain-language "what this means for you" memo, which the client receives only after the accountant approves it.

## 3. Users

| Persona | Needs | What they do in the tool |
|---|---|---|
| **Accountant / bookkeeper** (primary buyer and operator) at a small practice with 20 to 200 SME clients | Save explanation time without risking their reputation; stay in control | Uploads files, reviews the memo and its source figures, edits, approves |
| **Business owner** (end reader), non-finance, reads on a phone | Know where money leaks, what cash looks like for 3 months, and 2 things to do | Reads the approved memo, asks follow-up questions in a restricted chat |

Starting segment: independent retail shops. The engine also supports a generic profile (used for the synthetic contractor demo).

## 4. Core user journey

1. Accountant opens the app, picks a demo business or uploads a P&L and balance sheet, sets business name, currency, memo language.
2. App validates files and shows a short data-quality report.
3. App computes metrics, detects findings, and writes the memo.
4. App shows the memo with a verification badge and source chips on every figure.
5. Accountant edits if needed (edits are re-verified) and approves.
6. Memo is stamped "Prepared with AI, reviewed by your accountant".
7. The accountant sends the client link. The client view opens: read-only memo, simple charts, restricted chat, export to PDF/HTML.

## 5. Scope

### P0 (must ship for the hackathon)
- CSV and Excel ingestion with the canonical format in `SPEC.md`, validation, clear errors.
- Metrics engine and findings engine per `METRICS.md` and `FINDINGS.md`, fully unit-tested.
- 3-month cash projection with visible assumptions.
- LLM narration with structured output and JSON citations.
- Verifier with claim-level checks, retry, drop, and a report.
- Accountant review screen with source chips, edit, approve.
- Client view with restricted chat and refusal rules.
- Three synthetic businesses with planted problems and ground truth.
- Evaluation script and report (faithfulness, detection, chat safety).
- Persistence of computed results, approvals, and chat messages in a database (raw uploads never stored), with token-based access links, expiry, and a delete button.
- Public deployment (Next.js web app, FastAPI API, managed Postgres), public repo, demo video.
- "Verifier lab" that visibly shows a wrong number being rejected (using labeled fault injection).

### P1 (ship if time allows)
- PDF export of the memo.
- A second memo language (suggest Urdu or Spanish; see `DECISIONS.md` open question).
- Charts in the memo (revenue/margin trend, cash projection).
- Cached "replay" fallback so the demo survives an API outage (must be visibly labeled as a replay).

### P2 (document only, do not build)
- `NUMBER_MODE=placeholder` (model writes `{M07}` placeholders, code fills values).
- Direction-word check (a claim saying "improved" about a metric that worsened).
- Column mapping UI for unknown accounts.

### Explicitly out of scope
- Real client data, user accounts and passwords, billing, multi-user collaboration. Raw uploaded rows are never stored.
- PDF or scanned report ingestion, accounting-software integrations.
- Tax, legal, investment advice. Audit or verification of the input numbers.
- Forecasting beyond the simple 3-month trend projection.

## 6. Functional requirements (testable)

| ID | Requirement |
|---|---|
| FR-1 | The system accepts a P&L and balance sheet with 6 to 36 monthly columns and rejects files that break the canonical format with a message naming the row or column. |
| FR-2 | Every metric has a stable key, a display ID, a unit, a period label, and a formula documented in `METRICS.md`. |
| FR-3 | Every finding references the metric IDs it is based on, has a severity, and has code-computed impact figures. |
| FR-4 | The LLM receives only findings, metrics, and formatting context. It never receives raw rows or account labels. |
| FR-5 | The memo is returned as structured JSON; each claim lists finding IDs and metric IDs. |
| FR-6 | The verifier checks every numeric token in every claim; unverified claims never reach the screen. |
| FR-7 | The memo has exactly: a headline, up to 3 leak items, a cash outlook item, exactly 2 actions, optionally 1 "going well" item. |
| FR-8 | Accountant edits are re-verified; a figure not traceable to computed metrics blocks approval unless the accountant explicitly overrides, and an override is recorded in the memo footer. |
| FR-9 | Client view is inaccessible until approval. The API refuses client requests before approval; the UI lock is only a display of that state. |
| FR-10 | Chat answers cite metric IDs, pass the verifier, and refuse out-of-scope or advice questions with fixed wording. |
| FR-11 | The app works without an API key in "fixture mode" for development and tests. |
| FR-12 | Uploaded file contents and account labels are never persisted. Only computed metrics, findings, monthly aggregate totals, memos, approvals, and chat messages are stored. The accountant can delete a workspace (removing all of it), and workspaces expire after `RETENTION_DAYS`. |

## 7. Non-functional requirements

- Memo generation under 30 seconds end to end on a 12-month file (target 15 s).
- Cost per memo under about 10 US cents (measured in eval; report the real number).
- Works on a phone-width screen for the client view.
- Deterministic core: same input produces identical metrics and findings (tested by golden files).
- Accessible color contrast, no information conveyed by color alone.

## 8. Success metrics (hackathon)

Report measured values only.

| Metric | Target | How measured |
|---|---|---|
| Number faithfulness after verifier | 100% of figures traceable | `scripts/run_eval.py` |
| Number faithfulness before verifier | reported honestly, whatever it is | same |
| Planted-issue recall | at least 90% | ground truth file |
| Unplanted high-severity findings | at most 1 per business | ground truth file |
| Chat refusal accuracy on out-of-scope set | at least 95% | eval prompts |
| Time to first memo | under 30 s | stopwatch in eval |
| Accountant feedback | 1 to 2 real accountants, with permission | `DATA_AND_EVAL.md` protocol |

## 9. Risks and mitigations

| Risk | Mitigation |
|---|---|
| Model emits a wrong or unsupported number | Verifier, retry, drop; fault-injection tests |
| API outage during judging | Labeled replay fallback (P1), retries, timeouts |
| Judges cannot open the demo | Public deployment, tested in incognito, README with local run steps |
| Scope creep in 9 days | P0/P1/P2 split; one milestone per session; no accounts or passwords; database limited to five tables |
| Overclaiming | Honesty rules in `AGENTS.md`; claims in `SUBMISSION.md` tied to measured results |
| Synthetic data looks too tidy | Add noise and seasonality; state the limitation openly |
| Three deployables fail to connect on demo day | Deploy a skeleton by Dec 1; health endpoint; test CORS and streaming early; test in incognito |
| Free-tier cold starts make the demo look broken | Check host behavior early; warm the API before judging; say so in the README |
| A stored link is shared or guessed | Long random tokens, hashed at rest, 404 on bad tokens, expiry, delete button; state the limitation |
