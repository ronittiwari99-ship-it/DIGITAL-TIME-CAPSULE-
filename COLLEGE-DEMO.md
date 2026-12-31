# SnapTask AI — College Micro Project
**Digital Time Capsule | Ronit Tiwari**

## Problem
We often save photos, goals and important memories, but they are available immediately. A time capsule lets someone choose the future date when they want to revisit a memory.

## How to demonstrate
1. Open https://snaptask-ai-capsule.vercel.app for the live demo or extract and start `run-demo-windows.bat` for the local demo. Create a test account.
2. Seal a message or synthetic photo using the short demo preset. Show its title, date and countdown but not the private contents.
3. Sign in separately using another account. The first account's capsule must not appear.
4. Return to the first account. When the countdown reaches zero, open the memory, generate the local summary and check Notifications.
5. Open an unlocked capsule, choose Re-lock capsule, and select another future date. Show that its contents become unavailable again in the app. The digital card timer displays days, hours, minutes and seconds.

## Architecture
Browser (HTML/CSS/JS) → Python API → SQLite (local) or separate Neon PostgreSQL (live hosting). The API checks the signed-in user and the server’s UTC clock before returning body/photo/summary. The reminder worker queues due capsules; optional SMTP sends a generic notification only to a verified address. The local summary extracts key sentences without sending data elsewhere; optional external AI requires a configured key and explicit consent.

## Explain honestly in viva
- The countdown displays time remaining, but the backend enforces the lock.
- Session tokens and passwords are hashed in the database. All queries use parameters.
- The vault is account-private; server/database operators can still access stored contents. It is not an end-to-end encrypted storage product.
- Real SMTP and external AI are optional provider integrations; the default demonstration uses in-app reminders and local text summaries. The app must be running for local background checks; hosted scheduling requires configuration.
- A separate account and two sessions were tested. Use synthetic content in the demo.
