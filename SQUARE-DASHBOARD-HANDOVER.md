# SQUARE — Echo glass dashboard and Groq chat

Branch: `feature/echo-dashboard-ai`, based on `feature/echo-web-access` (PR #23). Master and stacked Brain, Eyes, Vault branches remain unchanged.

## What changed
- Echo's full world opens directly to a translucent, collapsible left rail. Home still opens the seasonal greeting and themes. The rail contains Chat, Eyes, Workspace, Account, role, worlds, submood, and expression controls. On desktop-width layouts, chat occupies the area beside the rail without blocking navigation. The float and pause buttons are no longer shown; native companion pin/dock/dismiss and reduced-motion support remain.
- Eyes is directly accessible. Desktop uses the existing native, consented camera sample, face-presence check and live-expression diagnostic. Web Eyes uses the locked local MediaPipe model for a short camera-only expression sample. Cues only select approximate Chill, Caring or Playful presentation; manual and clock remain available. Camera sample ends and releases tracks; no image or audio is stored or sent to Groq.
- Main Chat with Echo is Groq-only, fixed model `openai/gpt-oss-120b`; no built-in reply fallback. Consent is required before the first message. The transcript is session-memory only and is cleared at close, account change, cancel, or exit. Failed requests preserve the typed message; no synthetic answer is shown.
- The original Gemini PDF Teacher and legacy Workspace/terminal tools remain separate, unchanged. Existing historic chat records are not deleted or sent to Groq. The legacy canned engine is retained solely for compatibility/repository history and is no longer loaded by Echo's main chat.
- Web endpoint `echo/api/chat.js` verifies a Supabase access token server-side and restricts Groq calls to approved user IDs. No Supabase service-role key is required. No guest API access, no automatic paid fallback.

## Setup
1. Create a Groq free-tier API key at https://console.groq.com/keys. Do not share or commit the secret.
2. Desktop: put `GROQ_API_KEY=...` in the private repository-root `.env` (not `echo/.env`), or set the private process environment. Install the repository Python requirements, run the updated Echo, and connect the latest repository root in Workspace if necessary. The native Chat provider is Groq regardless of the separate legacy Gemini config.
3. Vercel: project root `echo`; install `npm ci --omit=dev`, build `node scripts/build-web.cjs`, output `dist`. Set secret `GROQ_API_KEY`; set `SQUARE_AI_ALLOWED_USER_IDS` to the exact Supabase Authentication user UUID(s), comma-separated. Redeploy the preview. Sign in using the approved account.
4. Keep the Groq account on its free plan; quota and provider terms can change. No payment or fallback provider is configured.
5. Install locked npm dependencies for the local web Eyes WASM files. The existing tracked face_landmarker.task is included in the build. Native live ONNX is never shipped in the browser.

## Verify
Run `cd echo && npm ci && npm test && node scripts/build-web.cjs`. Verify camera access, short sampling, cancel, native live expression, and reselecting manual mood with actual hardware. Verify a signed-in live Groq reply after the owner configures the key; mock tests do not establish live provider access. Guest chat is intentionally locked on web. Desktop guest can use the locally configured key.

Local checks: 80 Node tests passed, one Windows-only check skipped; the web build passed. Local browser visual verification could not run because the Chromium binary is unavailable in the executor. Live Groq and actual camera/Windows QA remain pending.
