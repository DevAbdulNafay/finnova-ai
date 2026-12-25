# PRODUCTIZATION: from hackathon demo to a product accountants can use

The hackathon build proves the idea on synthetic data. This file describes what must change to ship a real product. Nothing here is claimed as built. The hackathon build already uses FastAPI, Next.js, and a SQL database that stores computed results only, so the steps below extend it rather than re-platform it. In the submission it appears only as roadmap.

## 1. Stages and exit criteria

| Stage | Goal | Exit criteria |
|---|---|---|
| S0. Hackathon demo | Prove the design on synthetic data | Deployed demo, public repo, evaluation numbers, video |
| S1. Pilot-ready | Work on real exports for a few friendly practices, run by you | 3 to 5 accountants have each approved memos for real clients with consent; zero unverified numbers shown; you know their top 5 complaints |
| S2. Beta product | Accountants log in and use it themselves | Accounts and tenant isolation (computed-result persistence and token links already exist), audit log, billing-ready, 10+ practices using it weekly |
| S3. Growth | Integrations and segments | Integration with at least one accounting package or common export; second segment playbook |

## 2. S1: pilot-ready (first 2 to 4 weeks after the hackathon)

Learn before you build.
- Interview 8 to 10 practices. Questions: which clients get the most explanation time, what format the reports arrive in (QuickBooks, Xero, Zoho Books, Excel, PDF), what they would never let an AI say, what they currently charge or would charge for this.
- Run the pilot **concierge-style**: you upload on their behalf under a written data-handling agreement, they review and approve. Measure approval rate, how many edits they make, and what they change.
- Harden ingestion on real exports: column-mapping UI for unknown accounts, handling reclassifications, multi-currency refusal, negative balances, mid-year starts.
- Extend the existing persistence layer (computed results, memos, approvals, chat) with an audit trail, encryption at rest, backups, and deletion on request per client. The demo already has per-workspace delete and expiry. Decide deliberately if real files ever need to be retained; the demo never retains them.
- Keep the invariants: code computes, the verifier checks, the accountant approves.

## 3. S2: production architecture

| Concern | Direction |
|---|---|
| Frontend | Grow the Next.js app into an accountant dashboard and client portal |
| Backend | Extend the FastAPI app; the `client_translator` core package stays free of web and database imports |
| Data | Postgres with tenant isolation per practice; object storage with short retention and encryption only if raw files must be kept (the demo never keeps them) |
| Auth | Email plus SSO for practices; magic links for clients (the demo's token links are the starting point); roles: practice admin, accountant, client |
| Jobs | Move memo generation from the in-request event stream to a queue with retries and idempotency; status endpoints |
| Audit | Immutable log of every generation, edit, override, approval, and chat question, with prompt and model versions |
| Branding | Memos carry the accountant's firm name and logo, so the accountant owns the client relationship |
| Privacy | Sign a data-processing agreement with the LLM provider; confirm zero or limited retention; consider regional endpoints or data residency if clients require it; keep sending only aggregated metrics |
| Observability | Dashboards for verifier first-try pass rate, retries, dropped claims, latency, cost per memo, refusal rate; alerts on spikes |
| Quality | Regression suite in CI: synthetic ground truth plus consented, anonymized real memos; versioned prompts; evaluation run before every prompt or model change |
| Delivery | Memo as PDF and shareable link; consider messaging apps where owners actually read (for example WhatsApp) once consent and compliance are handled |

## 4. S3: growth

- Accounting software integrations (QuickBooks Online, Xero, Zoho Books, and local formats) replacing file upload.
- PDF and scanned-report ingestion with a human check on extraction.
- Segment playbooks (trades, services, restaurants) with thresholds validated against real accountant-reviewed data. Only then consider true benchmarks, and only from data you have the right to use.
- Additional languages with per-language forbidden-terms lists and a native-speaker review of memos.
- Direction-word verification and placeholder number mode as defense in depth.

## 5. Business model hypotheses (test, do not assume)

- The buyer is the accountant, not the business owner. The accountant's pain is unbilled explanation time and client retention.
- Candidate pricing: per approved memo, or per client per month, or a flat practice plan. Decide only after pilot interviews.
- Value metrics to track: approved memos per accountant per month, edit rate, time from upload to approval, client chat questions per memo, accountant retention.
- Do not publish price or savings figures until measured.

## 6. Risks and how to handle them

| Risk | Handling |
|---|---|
| A wrong number reaches a client | Verifier, approval gate, audit log; treat any escape as a severity-1 incident with a postmortem |
| Garbage in (the inputs are wrong) | State clearly that inputs are not audited; add data-quality warnings and consistency checks |
| Accountant liability and professional standards | Memo labeled as prepared with AI and reviewed by the accountant; terms of service; ask a lawyer familiar with your market before launch |
| Tax, legal, or investment advice creeping in | Code-level gates, forbidden-terms checks, red-team tests in CI |
| Data protection (GDPR or local law) | Data map, DPA with provider, retention limits, deletion on request, minimal data to the model |
| Provider dependency or price change | Provider interface, evaluation to compare models, budget alerts |
| Projection misunderstood as a forecast | Keep the simple-trend label everywhere; consider showing a range |
| Accountants fear being replaced | Accountant-branded output, approval required, positioning as an assistant |
| Low trust in AI | Source chips, verification badge, visible audit trail |

## 7. What not to claim, now or later, until it is true

- Time or money saved (until measured with real users).
- Accuracy on real client data (until tested on it).
- Industry benchmarks or averages (until you have licensed, representative data).
- Compliance certifications.
- That the AI "understands" the business. It writes from verified findings.

## 8. Next 5 actions after submission

1. Send the demo and video to 10 accountants and ask for 20-minute calls.
2. Pick 3 pilot practices and agree on a data-handling document.
3. Collect 5 real export formats and extend ingestion.
4. Add persistence, audit log, and deletion.
5. Re-run the evaluation on consented real data and publish what you find, including failures.
