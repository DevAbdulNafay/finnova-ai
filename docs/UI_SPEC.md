# UI SPEC

Next.js app in `web/` (App Router, TypeScript). The UI is thin: it calls the FastAPI backend and renders what it returns. No business logic, number formatting, or verification in `web/`; every figure shown is an API `display` string, and every product text comes from `GET /api/copy`.

## 1. Principles

1. **Trust is the product.** Every figure is traceable (chip), every memo shows its verification state, and nothing reaches the client unapproved.
2. **The accountant is in control.** Edit, re-verify, approve. The tool proposes; the human decides.
3. **Plain language.** No finance jargon in the client view. Accountant view may show metric keys.
4. **Honest labeling.** Synthetic data ribbon on demo data. Replays are labeled. Projections are labeled "simple trend estimate".
5. **Fast to demo.** One click loads a demo business. Everything works with the API running in `FIXTURE_MODE` without an Anthropic key.

## 2. Navigation (left sidebar on desktop, top bar with a menu on phones; Next.js routes)

| Page | Audience | Purpose |
|---|---|---|
| 1. Setup | Accountant | Choose demo or upload, set context, validate, generate |
| 2. Review memo | Accountant | Inspect, edit, re-verify, approve |
| 3. Client view | Client | Approved memo, charts, restricted chat, export |
| 4. Verifier lab | Demo and judges | Inject faults, see rejection, see verification report, browse metric catalog |
| 5. How it works | Everyone | Pipeline, what AI does and does not do, limitations, data, dependencies |

Sidebar also shows: current business name, pipeline status (4 steps with check marks), and a "Delete this workspace" button that calls the delete endpoint and removes everything stored for it, with a "Start over" link.

Page 3 lives at its own client link. The accountant sees it in the sidebar as locked until approval. A client who opens the link before approval sees a lock icon and "This memo is waiting for your accountant's approval." (from the public status endpoint); the API refuses all client data requests until approval.

## 3. Routes, tokens, and client state

| Route | Page | Who opens it |
|---|---|---|
| `/` | Setup | Accountant |
| `/w/[id]/review` | Review memo | Accountant (token required) |
| `/w/[id]/lab` | Verifier lab | Accountant (token required) |
| `/c/[id]` | Client view | Client (client token required, exists only after approval) |
| `/how-it-works` | How it works | Everyone |

Tokens live in the URL fragment (`#t=...`), which browsers do not send to the server. The web app reads the fragment on load, keeps the token in memory and `sessionStorage` for the tab, and sends it in the `X-Accountant-Token` or `X-Client-Token` header. A missing or wrong token shows "This link is not valid or has expired." (the API returns 404 for both). After generation the accountant's link is shown once with a "Copy link" button and the note "Anyone with this link can open this workspace. Keep it private."

Workspace data (memo, report, approval, chat) is fetched from the API. Nothing but the tokens is kept in browser storage, and no financial data is ever stored in the browser beyond the page's in-memory state.

## 4. Page 1: Setup

- Two-option selector: **Try a demo business** (three cards: grocery, boutique, contractor, each with a one-line description and a "Synthetic data" tag) or **Upload files**.
- Upload: one `.xlsx` (sheets `P&L` and `Balance Sheet`) or two `.csv` files. Link: "Download the template".
- Context form: business name (text), currency (select: USD, EUR, GBP, PKR, other with symbol field), memo language (English; second language if P1), segment (Retail, Generic).
- **Validation panel:** errors in red block generation, warnings in amber are dismissible. Each message names the row and column. Show a compact preview of the parsed table (first 6 months) so the accountant sees what was understood.
- Button **Generate memo** (disabled while errors exist). On click, show a progress panel fed by the API's event stream with five steps: Reading files, Computing numbers, Finding issues, Writing the memo, Verifying every number. Each step ticks as it completes; the verify step shows "attempt 1 of 3" when retries happen.
- On success, auto-navigate to Review.

States: empty (nothing chosen), validating, errors, ready, generating, failed (clear message plus Retry). Retry after a failed LLM step calls the regenerate endpoint; the accountant does not re-upload, because the uploaded file was never stored. Validation calls `POST /api/validate`, which stores nothing.

## 5. Page 2: Review memo

Two columns on desktop (memo 60%, evidence 40%); stacked on narrow screens.

### Left: the memo (a React `Memo` component draws the claims and spans returned by the API; the server-side HTML export uses `render/templates/memo.html`)

- Title "What this means for {business}" and period line ("Based on reports through Oct 2026").
- Sections in order: headline, **Where money is leaking**, **Cash over the next 3 months**, **Two things to do**, **What is going well** (omitted if none).
- Each numeric figure renders as a **source chip**: a styled `<span class="fig" tabindex="0">` with a CSS tooltip showing the metric label, period, and key (for example "Rent as a share of sales, last 3 months, M32"). Hover and keyboard focus both open it, using CSS only (no tooltip library). Chips come from the match spans returned by `verify_text`.
- Each claim has an **Edit** button. Editing opens a text area; on leaving the field the text is sent to the verify endpoint and re-rendered from the response (the web app never decides whether a number is valid). A violation shows inline: the offending token highlighted with the message ("9.5% doesn't match any figure cited for this sentence").
- Footer: approval label, "How we calculated this" link (opens assumptions), "Simple trend estimate, not a forecast."

### Top of page: verification badge

| State | Text | Style |
|---|---|---|
| Clean | "Every number checked against your computed figures (N of N)." | green check |
| Retried | "Checked after M retries. N of N figures verified." | green check, small note |
| Removed | "K sentences were removed because they could not be verified." | amber |
| Replay | "Replayed from a saved run (API unavailable)." | grey, always shown |
| Edited | "Edited by accountant. All figures verified." or "Override on K figures." | blue / amber |

Click "Show verification log" to open the attempt-by-attempt report.

### Right: evidence panel

- **Findings:** a list ordered as in the memo: rule name in plain words, severity pill (text plus icon, not color alone), and its evidence metrics as a mini table (label, value, period).
- **What we assumed:** the assumption strings, always visible for the cash section.
- **Data quality:** the validation warnings.
- **Metrics:** collapsed full table with ID, label, value, formula key (searchable).

### Approve panel (sticky at the bottom of the memo column)

Accountant name (required), checkbox "I have reviewed the figures and the wording", button **Approve and release to client**. Disabled while any violation is unresolved, unless "I confirm this figure is correct" plus a note is provided for each (recorded as an override). After approval the memo shows the stamp from `copy_en.yaml`: "Prepared with AI, reviewed by your accountant, {name}, on {date}." After approval, a "Copy client link" button appears. Editing after approval clears the approval, locks the client link again, and re-approving issues a new client link.

## 6. Page 3: Client view

Single column, phone-friendly. Route `/c/[id]`.

- Approved memo (read-only, same template, chips visible and tappable-by-focus).
- **Charts** (Recharts): (1) monthly revenue and gross margin, (2) cash by month with the 3-month projection dashed and a shaded band below the cash floor, labeled "Simple trend estimate". Charts use the stored monthly totals only, never ledger rows. Each has a one-sentence plain caption written by code (templated, not LLM).
- **Ask a question:** a chat input box, placeholder "Ask about your numbers". Each answer shows metric chips under it. Suggested questions (static): "Why does cash feel tight?", "What should I do first?", "How much would that save me?". Refusals and out-of-scope answers use fixed text and a distinct neutral style.
- Footer disclaimer: "This memo explains your reports. It is not tax, legal, or investment advice."
- **Export:** "Download memo (HTML)" always; "Download memo (PDF)" if P1 is done. Exports include the approval stamp and assumptions.
- Chat limits shown quietly: "N questions left in this workspace."

## 7. Page 4: Verifier lab

Purpose: make the guarantee visible in the demo video.

1. Show the verified memo.
2. Dropdown **Inject a fault** (the 8 faults from `LLM_CONTRACT.md` 6.6), button **Inject**. A banner states: "Test mode: this error was injected by us to show the verifier. It was not produced by the model."
3. The corrupted claim is shown with the verifier's rejection, violation code, and highlighted token. Button **Run recovery** shows the real recovery path (regenerate with violation list, or drop and fall back) and the final clean memo.
4. **Report table:** figures verified before and after the verifier for the last real run, and total retries.
5. **Metric catalog:** searchable table of metric IDs, keys, units, formulas.

## 8. Page 5: How it works

Short, honest, one scrollable page: the pipeline diagram (inline SVG), "What AI does" and "What AI deliberately does not do" (copied from the project description), models and services used (exact names returned by the API health endpoint), limitations, data statement ("All demo data is synthetic"), privacy statement (matches `SPEC.md` section 9 exactly), and links to the repository and the evaluation report.

## 9. Visual design

- Calm, professional: off-white background, deep navy text, one teal accent, green for verified, amber for caution, red for errors. Meet WCAG AA contrast. Never use color alone: pair with icon and text.
- Typography: system font stack, 16 px body, memo headline 24 px. Max memo width 720 px for readability.
- Set via Tailwind theme tokens plus `web/app/globals.css`.
- Memo print CSS: `@media print` fits A4 and Letter on one page, hides edit buttons and the sidebar.

## 10. Copy (all strings in `config/copy_en.yaml`)

Keys: `approval_stamp`, `headline_fallback`, `refusal_advice`, `out_of_scope`, `cannot_confirm`, `fault_banner`, `replay_notice`, `projection_label`, `disclaimer`, `locked_message`, `section_titles`, `error_generic`. UI code references keys, never inline strings, so a second language is a new file. The web app loads the strings from `GET /api/copy`.

## 11. Acceptance checks for the UI

1. Fresh visit to demo memo and approval in under 60 seconds in `FIXTURE_MODE`.
2. Every numeric figure in the memo is a chip with a tooltip; keyboard focus opens it.
3. Editing a figure to a wrong value shows a violation and disables Approve.
4. Client page is unreachable before approval and reachable after.
5. Verifier lab shows a rejection for all 8 faults.
6. Layout is usable at 390 px width.
7. Vitest and React Testing Library cover the source chip (hover and focus), the violation display, and the locked client page. One Playwright test (API in `FIXTURE_MODE` on SQLite) covers demo load, generate, edit-to-wrong-value blocked, approve, client page unlocks, and chat refusal.
8. Reloading the page or opening the saved accountant link restores the workspace. After "Delete this workspace", both links show the not-found message.
9. Opening the client link before approval shows the locked message, and a direct API call for client data returns 404.
