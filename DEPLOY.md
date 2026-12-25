# Deploying Client Translator

## Vercel Services with managed PostgreSQL

The Vercel project `finnova-client-translator` uses [Services](https://vercel.com/docs/services).
One domain serves Next.js and FastAPI. The first rewrite preserves the entire
`/api/` path for FastAPI. The web build sets `NEXT_PUBLIC_API_URL=/`, so API
requests go to that same domain. Firebase handles email sign-in and the
Firestore index. PostgreSQL stores the workspaces, memos and chat history.

1. Run the release checks below. Connect the GitHub repository to the Vercel
   project with the repository root as the project directory. The root
   `vercel.json` declares both services. Keep automatic promotion off while
   provisioning storage. For a manual CLI build, run `node scripts/stage-vercel.mjs`
   at the repository root and link the generated `logs/vercel` directory to the project.
2. In the Vercel production environment, set the six public Firebase settings
   from `web/.env.example`, `LLM_PROVIDER=groq`, and `GROQ_API_KEY` as a secret.
   Leave fixture mode off. Keep Google login disabled until configured in Firebase.
3. Connect a production PostgreSQL database to this project. Use a pooled
   `DATABASE_URL` for requests and `DATABASE_URL_UNPOOLED` for migrations if available.
   Use separate databases for previews. Apply migrations once per release from
   the repository root after verifying the target project and database.

```sh
vercel env run --project finnova-client-translator -e production -- uv run --locked python deploy/migrate.py
```

4. Push to `main` for a Git deployment or run `vercel deploy --prod --skip-domain`
   from `logs/vercel` for a manual deployment. Run
   `vercel curl /api/ready --deployment <deployment-url>` and require HTTP 200
   with status `ready`. Test a synthetic upload, approval, chat and revocation
   before promoting the deployment. Authorize the final domain in Firebase Auth.
   Then run `vercel promote <deployment-url>` and retest.

[Vercel Function limits](https://vercel.com/docs/functions/limitations) apply
to the whole multipart upload. The default limit is 4.5 MB including form data.
The Python service allows 300 seconds for a request. Review the release checks
below before using real financial data.

For private repositories, check the [Hobby team author requirements](https://vercel.com/docs/deployments/troubleshoot-project-collaboration#team-configuration)
before deploying.

## Firebase Hosting with a separate API

The web app belongs to Firebase project `finnova-pro`. Email and password sign-in
and per-user Firestore indexes work independently of the financial API. The
Firebase web configuration belongs in `web/.env.local`. Keep backend credentials
in the API service's secret settings. Never put a Firebase CLI token, database
password or AI key in a frontend environment variable.

For an isolated account preview, run these commands from the repository root.
The preview uses the real Auth and Firestore services. It does not accept reports.

```sh
node scripts/firebase-build.mjs --account-preview
firebase hosting:channel:deploy accounts --config logs/firebase-web/firebase.json --project finnova-pro --expires 7d
```

To test the full static site before deploying, install the Firebase CLI and
Playwright Chromium and run these commands from the repository root (PowerShell).
The suite uses the Firebase Hosting emulator and a local API with synthetic
data. The test build lives outside the Firebase deployment directory.

```powershell
node scripts/firebase-build.mjs --emulator
$env:PLAYWRIGHT_FIREBASE_HOSTING = "1"
try { npm --prefix web run e2e } finally { Remove-Item Env:PLAYWRIGHT_FIREBASE_HOSTING }
```

Before the full release, deploy the FastAPI service and provision PostgreSQL
using the API and database section below. Add `https://finnova-pro.web.app` and
`https://finnova-pro.firebaseapp.com` to the API's comma-separated `WEB_ORIGIN`.
If enabling Google login, configure the provider and support email in Firebase
Authentication, then set `NEXT_PUBLIC_FIREBASE_GOOGLE_SIGN_IN=1` for the build.

For a full release set `FIREBASE_API_ORIGIN` to the HTTPS API origin in the
build environment. Build without the preview flag. The build checks readiness
and the production CORS response before exporting. Publish only after this build
succeeds. Never promote the account preview as the full app.

```sh
node scripts/firebase-build.mjs && firebase deploy --only hosting --project finnova-pro
```

The production build in `logs/firebase-release` leaves the local Next.js server
intact. The default Hosting config only publishes that directory.
Firebase rewrites private links to static route shells. Test opening a fresh
review URL and a client URL in separate browser sessions, including direct
refreshes. Test a revoked link, a failed provider request and cross-account
Firestore access. For this hosting option skip the Vercel setup below.

## Release checks

Run from a clean checkout with Python 3.12, uv, and Node 24.15 or later in the 24.x series.

```sh
uv sync --locked
uv run ruff check .
uv run ruff format --check .
uv run pytest -q
uv run python scripts/export_openapi.py
cd web
npm ci
npm run gen:api
npm run typecheck
npm run lint
npm test
npm audit
npm run build
npx playwright install chromium --only-shell
npm run e2e
```

Stop any Next.js dev process in this checkout before running Playwright. It starts its own servers on loopback ports 3011 and 8011 and uses synthetic data with a separate SQLite database. Check for unexpected changes in the generated API contracts.

Before allowing customer uploads, verify these items in the target environment.

- Use a durable PostgreSQL plan with backups and restore testing. Treat the free blueprint as a demo configuration. Set a retention policy and schedule `uv run python -m scripts.purge_expired` against the intended database. The sweep deletes expired workspaces permanently. Account indexes and browser caches have their own lifecycle.
- Verify the HTTPS origin, streaming support, request size limits, and rate limiting at the gateway. The app's per-IP limiter is per process. Workspace creation is public. Restrict it at the gateway if access should be limited to members.
- Treat accountant and client links as credentials. Firestore and signed-in browser storage contain tokens and financial summaries. Test the published Firestore rules with two separate accounts, including denied cross-account access, sign-out, refresh, and deletion. Guest records use tab storage when Firebase is configured.
- Check `/api/ready` for HTTP 200. This checks database access and the presence of provider settings. It does not authenticate with the AI provider. Use a synthetic business to test the actual configured provider, approval, client chat and export. Check provider quotas under anticipated load. The client retries one short Groq throttle automatically. Longer outages show a retry notice and preserve the question.
- Exercise the smoke test below before admitting real reports. Deploy API and web from the same revision. Preserve the previous working build and database backup for rollback.


## Alternative deployment with Vercel and Render

```
   Browser
     |                                  Firebase (project: finnova-pro)
     |  loads the site                   - Auth (sign-in)
     v                                   - Firestore: per-user report index
  Vercel  ---- NEXT_PUBLIC_API_URL --->  Render
  (Next.js web app)                      (FastAPI API) ---- DATABASE_URL ---> Render Postgres
```

- **Vercel** hosts the Next.js frontend (`web/`).
- **Render** hosts the FastAPI backend (`api/` + `src/client_translator/`) and a managed Postgres database in this alternative setup.
- **Firebase** (already configured, project `finnova-pro`) provides sign-in and a small per-user index of reports. It stores only report *pointers and summaries*, never the financial content, which lives in the API/Postgres and is reached by unguessable tokens.

> Free tiers: the Render web service sleeps after ~15 min idle, so the first request after idle is slow (cold start, ~30–50 s). The free Postgres instance expires ~30 days after creation. Fine for a demo; note it to anyone testing.

---

## 0. Before you start

1. Review and push the intended revision to the connected repository.
2. Create free accounts: **Vercel**, **Render**. Firebase (`finnova-pro`) already exists.
3. Have a **Groq API key** ready (free, from https://console.groq.com) — or plan to run the API in `FIXTURE_MODE=1` with no key.

---

## 1. Firebase (one-time)

The frontend needs Firestore rules published and the production domain authorised.

1. **Publish Firestore rules.** Firebase Console → Firestore Database → **Rules** → paste the contents of [`firestore.rules`](firestore.rules) → **Publish**.
   (Or, with the Firebase CLI: `firebase deploy --only firestore:rules`.)
   Without this, signed-in users see "Firestore permission denied" and reports won't sync across browsers.
2. **Authorise the web domain.** Firebase Console → Authentication → Settings → **Authorized domains** → add your Vercel domain (e.g. `client-translator.vercel.app`) once you have it (step 3).

---

## 2. API + database on Render

1. Render Dashboard → **New → Blueprint** → connect this GitHub repo. Render reads [`render.yaml`](render.yaml) and proposes a web service **client-translator-api** and a Postgres **client-translator-db**. Approve.
2. The build runs `pip install -e .` then `alembic upgrade head` (creates the Postgres schema). The start command serves `api.main:app`.
3. After the first deploy, open the service → **Environment** and set the values marked *sync: false*:
   - `GROQ_API_KEY` = your Groq key (skip if you set `FIXTURE_MODE=1` instead).
   - `WEB_ORIGIN` = your Vercel URL — fill this in **after** step 3. You can comma-separate, e.g. `https://client-translator.vercel.app,http://localhost:3000`.
4. Note the API URL, e.g. `https://client-translator-api.onrender.com`.
5. Smoke test: open `https://<your-api>.onrender.com/api/health` → should return `{"status":"ok",...}`.

---

## 3. Web app on Vercel

1. Vercel → **Add New → Project** → import this GitHub repo.
2. **Root Directory: `web`** (important — this is a monorepo; the Next.js app is in `web/`). Framework preset: Next.js (auto-detected). Build command and output dir: defaults.
3. **Environment Variables** (Project Settings → Environment Variables):
   - `NEXT_PUBLIC_API_URL` = your Render API URL from step 2 (no trailing slash).
   - `NEXT_PUBLIC_FIREBASE_API_KEY`
   - `NEXT_PUBLIC_FIREBASE_AUTH_DOMAIN`
   - `NEXT_PUBLIC_FIREBASE_PROJECT_ID`
   - `NEXT_PUBLIC_FIREBASE_STORAGE_BUCKET`
   - `NEXT_PUBLIC_FIREBASE_MESSAGING_SENDER_ID`
   - `NEXT_PUBLIC_FIREBASE_APP_ID`
     (copy the Firebase values from `web/.env.local` / Firebase Console.)
4. Deploy. Note the URL, e.g. `https://client-translator.vercel.app`.

---

## 4. Wire the two together

1. Back in **Render** → set `WEB_ORIGIN` to the Vercel URL (step 3). Save → the service redeploys. (CORS will reject the browser otherwise.)
2. In **Firebase** → add the Vercel domain to Authorized domains (step 1.2) if not done.
3. In **Vercel** → confirm `NEXT_PUBLIC_API_URL` points at Render.

---

## 5. Verify the live app (clean incognito window)

Run the full flow, per the build plan's M8 acceptance:

1. Open the Vercel URL, sign in.
2. Pick a demo business → **Generate** → watch the streaming progress complete.
3. Edit a claim, **Approve**.
4. Open the client link → view the memo → ask a chat question (restricted to the computed numbers).
5. Delete the workspace.

If generation stalls, check readiness, streaming and provider rate limits before retrying.

---

## Updating after launch

Both hosts auto-deploy on `git push` to the connected branch. A change to an API response means re-exporting OpenAPI and regenerating web types before pushing:

```bash
uv run python scripts/export_openapi.py
cd web && npm run gen:api
```

> Not verified against live Render/Vercel docs this session (Context7 was unavailable). The `render.yaml` field names (`runtime`, `plan: free`, `fromDatabase`, `databases:`) match the current Blueprint spec as of writing; if Render flags a field on first sync, adjust it in the dashboard.
