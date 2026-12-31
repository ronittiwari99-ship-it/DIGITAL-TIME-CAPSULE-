# SnapTask AI — Digital Time Capsule

**A micro project by Ronit Tiwari**

A private classroom web app for saving a message, photo, or goal for your future self. Choose a future date; the capsule card shows its title and countdown, and the server refuses to return the private contents before that date. Separate accounts cannot read one another's capsules.

## Current version (December 30, 2026)

Live demo: https://snaptask-ai-capsule.vercel.app. The hosted app uses a separate Neon PostgreSQL database. This source includes Google account linking, frosted-glass UI, animated clock, per-capsule digital countdown and re-lock. Local Windows use remains dependency-free with SQLite; Google OAuth is disabled locally. Real email delivery and external AI are not configured on the live demo. No production credentials or data are included.

## Run on Windows
1. Extract the whole ZIP (right click → Extract All).
2. You need Python 3.10+ installed. Double-click `run-demo-windows.bat`.
3. Open http://127.0.0.1:8001 if the browser does not open automatically.
4. Create a demo account with a unique password. Create a capsule and choose **In ~1 minute (demo)**. The date picker uses your local time; the server stores the absolute UTC release date. Open the capsule when the countdown finishes.
5. Keep the server window open while using the app. Closing it stops the local app and background reminder checks, but saved data remains in the separate `data/capsule.sqlite` file. On the next launch, due reminders are recovered. The date picker rounds up to a whole minute; the countdown shows the actual release time.

Alternatively run `python server.py` (or `py -3 server.py`) in the extracted project folder. No `pip install` is required. This local demo is not the Team Sync website or database.

## Working features
- Private account-based vault; password stored as salted scrypt hash and random session tokens stored hashed.
- Messages, goals and one PNG/JPEG/WebP photo per photo capsule (1 MB maximum); visible title, type, countdown and sealed status.
- The server authorizes the signed-in owner **and checks the actual release time** before returning any body or photo bytes, including direct API calls. A frontend clock change cannot unlock a capsule.
- Capsule content is preserved; after release, an owner can re-lock the same capsule with a new future date. The server enforces the new lock. Previously saved copies outside the app cannot be recalled. Users may permanently delete their own capsule after confirmation. No hidden thumbnails or preview bytes while locked.
- Extractive local memory summary after unlock. This is a rule-based demo, not a trained AI model; it sends nothing to an external service. Optional real AI text summarization is available only when a key is configured and the user explicitly opts in. No photo is sent to the AI.
- When a capsule unlocks, an in-app reminder is queued if chosen at creation. No real email is sent in the default local demo. A local background worker checks due reminders every 30 seconds, even when the vault tab is closed; no real email is sent unless enabled and configured. A mail worker supports verified addresses when configured.

## Email notifications (optional — not configured by default)
For a local test, launch **run-configured-windows.bat**. Choose email setup, enter an authorized SMTP sender, server and app-specific password privately in the terminal (hidden). The setup does not save credentials to a file, and enables the worker for that running session. Do not enter your normal Google password or share any key. Use a mail provider you control; configuration depends on the provider. An app-specific password, when supported by the provider, may require MFA. As an alternative, supply TLS SMTP credentials directly through environment variables. The regular demo launcher clears email/AI settings and uses only SQLite. Confirm the registered email in Settings using the one-time code before receiving notifications. Only verified addresses can receive real email. Do not put mail credentials in source code or GitHub. No memory text, title or photo is included in an unlock notification. Enable the notification checkbox when creating the capsule.

Environment variables: `CAPSULE_SMTP_HOST`, `CAPSULE_SMTP_PORT` (default 587), `CAPSULE_SMTP_FROM`, `CAPSULE_SMTP_USER`, `CAPSULE_SMTP_PASSWORD`.

- `python notify.py` — dry run; queues due reminders but sends nothing.
- `CAPSULE_EMAIL_AUTOSEND=1` enables automatic SMTP delivery in the local server process.
- `python notify.py --send --watch` — real delivery worker, checks every minute while running. Run only after SMTP and verification are configured. A definite failure stays pending; a connection failure during SMTP delivery may be ambiguous and is kept in `sending` state for operator review rather than automatically sending a duplicate. No actual SMTP account or credentials are provided with this ZIP. A permanent hosted app needs its own reliable scheduled process to guarantee checks while the laptop is off.

## Optional AI provider
Choose the optional AI setup in the configured Windows launcher, or set `CAPSULE_OPENAI_API_KEY` and optionally `CAPSULE_AI_MODEL` locally or in the host's secret settings. Keep these out of source control. The external summary button only appears when configured, and asks for explicit consent before sending unlocked message text. The default local summary requires no API key or charges.

## Cross-device hosting (live demo and your own deployment)

The same API now has a WSGI gateway and Flask entry point. Create a **separate** Vercel project using Flask and a **separate** PostgreSQL database, then set its connection string as the secret `CAPSULE_DATABASE_URL`. Do not copy Team Sync credentials or attach its existing database. The hosted app refuses to use ephemeral SQLite; sessions are Secure over HTTPS. Verify /api/health returns storage postgres before use. The Vercel production health endpoint has been verified with PostgreSQL. The owner tested the one-minute lock/unlock on the live website. Google OAuth on the hosted deployment uses separate server-side configuration (`GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, and optional `GOOGLE_REDIRECT_URI`). Never share the values. For a new deployment, configure an OAuth client and its own matching callback URL. No paid plan is required by the source; check the provider plan before enabling resources.

For email while your computer is off, configure the SMTP variables, set `CAPSULE_EMAIL_AUTOSEND=1` and a strong random `CRON_SECRET` in the hosting account, then use an authorized scheduled job to request `/api/jobs/notifications` with Authorization: Bearer <CRON_SECRET>. Choose a frequency allowed by your hosting plan; reminder delivery can be later than unlock while a scheduler is idle. Unlock itself is always checked on every content request and is not dependent on the email schedule. No scheduled job or external email is enabled in this package.

## Technical architecture / viva
- Frontend: HTML, CSS, JavaScript; responsive vault, date picker, countdown, preview and summary.
- Backend: Python 3 standard-library HTTP server locally, Flask/WSGI on Vercel; REST-style JSON endpoints, same-origin session cookie, SQLite locally and Neon PostgreSQL on production. No shared Team Sync records.
- `users`, `sessions`, `capsules`, `verification`, `outbox` tables, foreign keys and parameterized queries.
- The key security gate is separate from the countdown: on every content/photo/summary route, the server checks ownership and refuses requests before the UTC release instant. Other account access returns not found.
- Visibility stays at the metadata level while locked. This classroom MVP is not an end-to-end encrypted vault: a server/database operator can access stored plaintext. Use synthetic examples, not sensitive photos. It cannot erase copies from other devices or caches already saved outside this app. Local HTTP is loopback-only by default. For a public cross-device release, use HTTPS, separately provision a hosted database, and configure operational security and reliable email scheduling.

## Tests
`python -m unittest discover -s tests -v`

The tests use temporary SQLite databases and a controlled clock. They check two sessions of one account, a different account, anonymous access, exact time boundary, locked body/photo/summary, valid unlocked photo, input validation, owner-only delete, notification deduplication, and mocked email delivery only for a verified address. The additional gateway tests check owner-only access, mocked email verification codes, delivery deduplication, background queue creation without a page, and uncertain-send handling. Run `node tests/test_ui.js` for the UI logic check. No actual email or external AI calls occur during tests. The owner tested the Windows demo and a single-device live unlock; a physical two-device rehearsal, real SMTP delivery and external AI remain unverified. Additional JavaScript tests: `node tests/test_navigation.js` and `node tests/test_timer.js`. The re-lock and Google account-linking flows also have automated tests.

Screenshot to Action is not included in this first capsule build; it is a separate concept unless the project scope is confirmed.
