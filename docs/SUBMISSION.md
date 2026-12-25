# SUBMISSION PACK (SLAY HACKS 2026)

Deadline: **December 7, 2026, 5:00 pm EST = December 8, 2026, 3:00 am Pakistan time.** Plan to submit on **December 6**.

I could not confirm the official rules page when preparing this pack, so this file follows the checklist in your project description (title and description, problem statement, AI implementation with exact models, working demo and 2 to 4 minute video including the verifier rejecting a wrong number, screenshots, public repo with setup instructions, accurate team info, links tested in incognito). Before submitting, open the official rules on Devpost and check every requirement against this list. If the rules require a specific tool, track, or video format, tell the agent and update this file.

## 1. Fields and drafts

Replace every `[bracket]` with a real, measured value. Delete any sentence you cannot back up.

**Title:** Client Translator

**Tagline (one line):** Numbers-locked financial memos: code does the math, AI does the words, a verifier checks every number, and your accountant signs off.

**Problem (short):**
Small business owners get financial reports they cannot act on, and accountants spend unbilled time explaining the same things again. Generic AI summaries are unsafe here because one wrong number destroys trust, which is why accountants do not use them.

**What it does:**
An accountant uploads a client's profit and loss statement and balance sheet. Client Translator produces a one-page memo in plain language: where money is leaking, what cash looks like over the next three months, and two things to do. The client sees it only after the accountant approves it, and can then ask questions in a chat restricted to their own verified numbers.

**How we built it (technical):**
- Metrics engine and findings engine are plain Python (pandas) with unit tests: [N] metrics and [N] rules, no AI.
- The language model receives only computed findings and metrics, never raw rows or the business name. It returns a JSON memo where every claim cites finding and metric IDs.
- A verifier extracts every number from the generated text and checks it against the cited metrics. On a mismatch it asks the model to retry with the exact violations, then removes the claim. It never edits a number.
- The accountant sees a source chip beside each figure, can edit (edits are re-verified), and approves.
- The client chat uses a keyword gate for tax, legal, and investment questions, structured output, and the same verifier on every answer.
- A Next.js web app talking to a FastAPI backend with a Postgres database, deployed on [web host] and [API host]. Uploaded files are parsed in memory and discarded; only computed results, memos, approvals and chat messages are stored, expire after [N] days, and can be deleted.

**Models and services (be exact):**
`[NARRATION_MODEL value from your .env]` writes the memo from structured findings. `[CHAT_MODEL value]` answers client questions inside the restricted context. All calculations, issue detection, projections, and action selection are done by code. External dependency: [provider] API. [One sentence on the provider's data retention setting, after you have checked it.]

**Data:** Three synthetic small businesses (a grocery shop, a boutique, and a small contractor) with 12 months of P&L and balance sheet data each and deliberately planted problems. No real client data. Synthetic data is cleaner than real exports, so real-world results may differ.

**Evaluation (only measured numbers; copy from `docs/EVAL_REPORT.md`):**
- Planted issues detected: [x of y]; unplanted high-severity findings: [n].
- Verifier: detected [x]% of [n] injected faults; [x]% false rejects on clean memos.
- Model output traceability before the verifier: [x]% of figures matched on the first try (mean over [n] runs); after the verifier, every shown figure is traceable by construction.
- Chat: correct handling on [x] of 40 test prompts, including [n] prompt-injection attempts.
- Latency [x] seconds median per memo. [Cost per memo, if measured.]
- Accountant feedback: [one or two quotes, with permission, including criticism].

**Challenges:** [Write from real experience: e.g., number-format edge cases in the verifier, making synthetic data hit planted issues, keeping the LLM from rounding.]

**Accomplishments:** The verifier-first design; the clean split between computation, detection, and language; a live demo where a wrong number is rejected.

**What we learned:** [Your real learnings.]

**What's next:** PDF and scanned-report ingestion, accounting-software exports, more languages, segment playbooks, and a pilot with accountants (see roadmap in the project description).

**Responsible AI statement:** use section 8 of your project description, after correcting privacy wording per `DECISIONS.md`.

**Built with:** Python, pandas, pydantic, FastAPI, SQLAlchemy, Postgres, Next.js, TypeScript, [LLM provider]. Code written with AI coding agents ([Claude Code / opencode]) from a written specification; all outputs reviewed and tested by the team. (Disclosure is recommended for honesty and in case the rules ask.)

## 2. Demo video script (target 3:15, limit 4:00)

Record at 1080p, voice over, no copyrighted music, publicly viewable link.

| Time | Screen | Say |
|---|---|---|
| 0:00 to 0:20 | Title card, then a dense P&L spreadsheet | "Business owners get reports like this. Their accountant explains them again and again. AI could help, but one wrong number ruins trust." |
| 0:20 to 0:40 | Setup page, pick Greenleaf Grocer | "Client Translator takes a P&L and balance sheet. This is synthetic demo data." |
| 0:40 to 1:05 | Pipeline status ticking | "Code computes every number and detects every issue. The AI sees only findings, never raw rows. Then a verifier checks the writing." |
| 1:05 to 1:50 | Review page: memo, chips, evidence panel | "Here is the memo. Every figure has a source chip. Hover: this rent share is metric M32, computed by code. The verifier checked all [N] figures. Sales are up, but cash is down: the memo explains stock piling up and rent stepping up." |
| 1:50 to 2:25 | Verifier lab: inject a fault | "Now the key moment. I'm injecting a wrong number, labeled as a test. The verifier rejects it: 9.5 percent does not match the cited figure of 9.4. On a real run it would retry, then remove the sentence. It never fixes numbers itself." |
| 2:25 to 2:40 | Edit a figure to a wrong value, Approve disabled; fix; approve | "If the accountant edits a number, it's re-verified. Approval stamps the memo." |
| 2:40 to 3:10 | Client view, chart, chat questions: a normal one, then "should I take a loan?" | "The client chat only knows their verified numbers. For tax, legal, or investment questions it refuses and points to the accountant." |
| 3:10 to 3:15 | Results card | "Measured on synthetic data: [x]% issues detected, [x]% injected faults caught. Code does math, AI does words, accountant signs off." |

Say plainly that the injected error is ours. Do not imply the model made it.

## 3. Screenshots (6)

1. Setup page with demo cards and validation panel. 2. Review page with verification badge and chips. 3. Evidence panel with a finding and its metrics. 4. Verifier lab rejecting an injected fault. 5. Client view with chart and a chat refusal. 6. How it works page.

## 4. Claims audit (do this the day before)

For each sentence in the Devpost text and the project description, tie it to code or a result:

| Claim | Evidence |
|---|---|
| "The AI never does arithmetic" | `metrics/` and `findings/` contain all calculations; `llm/` has none |
| "The AI sees only findings and metrics" | `privacy/build_narration_input` test asserting no raw rows or business name |
| "Every number is verified" | Verifier tests and `VerificationReport` in the UI |
| "Nothing reaches the client without approval" | App test for the locked client page |
| "Uploads are not stored" | API test that dumps the database after a run and finds no account labels or per-category series; grep the code for any write of upload content |
| "Only computed results are stored, and expire after N days" | Table list in `SPEC.md` 5A, the real `RETENTION_DAYS`, the purge script and delete endpoint tests |
| "Nothing reaches the client without approval" (extended) | API test: client endpoints return 404 before approval, not only a locked page |
| Any percentage or count | `eval/results/*.json` |
| Any accountant quote | Written permission |

Remove or soften anything without evidence. Do not claim time savings, accuracy on real data, or industry benchmarks.

## 5. Final checklist

- [ ] Devpost project has title, tagline, description, problem, AI implementation with exact model names
- [ ] Demo link works with no login, tested in an incognito window and on a phone
- [ ] Demo video is 2 to 4 minutes, public, includes the verifier rejection moment
- [ ] 6 screenshots uploaded
- [ ] Public GitHub repo: README with setup steps, `.env.example`, LICENSE, synthetic data, no secrets (search history for keys)
- [ ] Repo quickstart tested from a fresh clone
- [ ] Team members and roles are accurate on Devpost
- [ ] Project description doc updated per `DECISIONS.md` corrections and has no remaining `[brackets]`
- [ ] All links tested in an incognito window (broken links can disqualify)
- [ ] API key has a spending limit, and the deployed app has chat and generation limits to protect it
- [ ] Web app, API and database are all up; the API health URL works; the API was warmed up shortly before judging (cold starts)
- [ ] Full flow tested on the deployed URLs in incognito, including "Delete this workspace"
- [ ] README states the real retention period and database provider, and says access is by private link with no accounts
- [ ] Submitted by December 6; December 7 is buffer
