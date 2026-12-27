# PayParakh — 2-Minute Demo Script

1. **0:00 — Landing page (`/`)**
   - Show the headline: *"Find where your payments break before your customers do"*.
   - Toggle **Apply fix** on the interactive hero demo timeline: watch **1 payment → 5 orders** switch immediately to **1 order created**.
   - Scroll briefly past the 3-step How it works, the 5 failure scenarios, Free/Pro pricing, and FAQ.

2. **0:25 — Sign up & Dashboard (`/signup` → `/app`)**
   - Create a fresh account. Point out Argon2id password hashing, `HttpOnly` `SameSite=Lax` session cookies, CSRF protection, and that a pre-verified **Demo shop** project is created automatically.
   - Click **Start demo run** right from the empty Dashboard.

3. **0:45 — Live failing run (`/app/runs/:id`, buggy mode)**
   - Watch the live **SSE event timeline** update in real time.
   - Point out duplicate deliveries turning **red immediately** (`Duplicate order` badge).
   - Click a delivery to inspect exact headers, JSON payload, HTTP status, and response in `IBM Plex Mono`.
   - Show the **0/100** score and rule-based suggested fix code below each scenario.

4. **1:15 — Switch to fixed mode & re-run (`/app/demo-shop`)**
   - Switch the built-in Demo shop from **Buggy mode** to **Fixed mode** (raw-body HMAC + 300s tolerance + DB `UNIQUE` event ID constraint + terminal refunds).
   - Click **Run 5 scenarios** and watch it score **100/100** (`5/5 passed`).

5. **1:35 — Compare runs & Share link (`/app/runs/compare` & `/share/:token`)**
   - Select both runs in **Runs** and click **Compare selected (2)** to show **0/100 → 100/100 (+100 pts)**.
   - Enable the **Share** link, open it in an incognito tab to prove secrets and signatures are redacted, then turn it off to show it immediately returns 404.

6. **1:50 — Assistant & Billing**
   - Click **Ask assistant** on the report page (shows the **"Why did this fail?"** quick prompt and streaming safe-markdown panel) and visit `/app/billing` showing Free/Pro quotas where demo runs never count.
