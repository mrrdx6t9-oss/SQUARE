# SQUARE — Part 4: Skills

## 4.1 — Plug-in foundation

Each developer-approved plug-in exports one `SKILL` (a name, description, usage,
and callable). Register its module in `skills/__init__.py`. The registry isolates
module-load and handler failures; Ctrl+C remains interruptible. The CLI preserves
argument case, bypasses Gemini, and does not write skill inputs/results into chat
memory.

## 4.2 — Weather and news

Use SQUARE's existing Python environment. No new dependencies are needed:
`python-dotenv` is already in `requirements.txt`. Weather and news need Internet
access and their own API credentials. Obtain keys from:

- OpenWeather: https://home.openweathermap.org/api_keys — use the Current Weather
  and Geocoding APIs; no One Call subscription is required for this integration.
  Newly generated keys may need time to activate.
- GNews: https://gnews.io/ — verify your email and use a key from your dashboard.
  The free plan is for non-commercial projects, has limits and delayed articles.
  Check https://gnews.io/pricing for the current plan.

Append these two lines to the **existing private root `.env`** (replace the
placeholders, do not remove GEMINI_API_KEY or other previous configuration):

```dotenv
OPENWEATHER_API_KEY=YOUR_OPENWEATHER_KEY
GNEWS_API_KEY=YOUR_GNEWS_KEY
```

Never share or commit the real keys. The root `.env` is in `.gitignore`.
Environment variables override values from that file.

### Quick test — independent of Gemini and Vault

From the repository root:

```powershell
python -m skills
python -m skills weather Kolkata,IN
python -m skills news
python -m skills news technology
python -m skills news "artificial intelligence"
python -m unittest discover -s tests -v
```

Offline tests use fake API responses/keys; the live quick-test commands above
require your own working keys and network access.

### Inside SQUARE

```powershell
python brain/chat.py
```

| Command | What it does |
|---|---|
| `/skills` | List registered skills and their usage |
| `/skill time utc` | Read the UTC clock |
| `/skill weather Kolkata,IN` | Current weather in metric units |
| `/skill weather New Delhi,IN` | Weather by manually entered city |
| `/skill news` | Up to five English-language India headlines |
| `/skill news technology` | India technology headlines |
| `/skill news world` | World-category headlines for India |
| `/skill news artificial intelligence` | English-language topic search across countries |
| `/skill news "C++"` | Search a quoted term with punctuation |

Weather accepts a city and optional ISO country code, or a US city, state and
country code. The provider's first geocoding match is used; the resolved location
is printed so you can check it. Weather shows the data time when supplied. Avoid
refreshing the same location more often than every ten minutes.

For news, exact category names are general, world, nation, business, technology,
entertainment, sports, science and health; other queries use GNews search syntax.
The output includes only headlines, publishers, dates and links. No articles
are opened automatically. GNews free-tier publication delay is noted in the
output, including when there are no matches.

The manually entered city/topic and necessary API parameters/credentials are
sent only to the matching provider, not the conversation, profile, GPS location
or Vault memory. No raw provider
errors, credentials or response bodies are logged. Requests use HTTPS,
an eight-second socket timeout per request, bounded response size and no
automatic redirects or retries. Missing keys, bad inputs, rate limits and
network errors produce friendly responses rather than crashing SQUARE.

## 4.3 — Google Calendar and Gmail

Private skills require the existing SQUARE Google login, a finished Vault
profile with **passkey protection ON**, and an unlocked terminal. No new Python
dependencies, API keys or saved skill tokens are required. Keep your existing
`vault/client_secret.json` (Desktop OAuth client) and your existing Drive login.
Never commit the client file or tokens.

### One-time Google Cloud configuration

In the same Cloud project you used in Part 3:

1. Enable [Google Calendar API](https://console.cloud.google.com/apis/library/calendar-json.googleapis.com)
   and [Gmail API](https://console.cloud.google.com/apis/library/gmail.googleapis.com).
2. In **Google Auth platform → Audience**, if the app is External and in Testing,
   make sure your own Google account is in Test users.
3. In **Data Access**, add these scopes alongside the existing Part 3 scopes:
   - `https://www.googleapis.com/auth/calendar.events.owned`
   - `https://www.googleapis.com/auth/gmail.readonly`
   - `https://www.googleapis.com/auth/gmail.send`
4. Keep the existing Desktop app client JSON at `vault/client_secret.json`.
   If Google requires an updated OAuth setup, use the official configuration
   and verification process. Do not weaken account security or change the Vault
   scopes just to make these skills work.

For personal testing, use your own enrolled test account. Gmail read access is
a restricted OAuth scope; distribution to other users can require additional
verification and compliance with Google's policies. See
https://developers.google.com/workspace/guides/configure-oauth-consent and
https://developers.google.com/workspace/gmail/api/auth/scopes.

### Run and connect

```powershell
python brain/chat.py
```

If not signed in, use `/login`, then finish `/setup` with protection ON. Unlock
the Vault if prompted. The following are SQUARE commands, not PowerShell
commands. Each connect opens a browser consent flow; select the exact same
Google account that is signed into your Vault.

```text
/skill calendar connect
/skill calendar list 7
/skill gmail connect read
/skill gmail inbox
/skill gmail search is:unread
/skill gmail preview MESSAGE_ID
```

Copy the message ID from the inbox listing for preview. The inbox and search
show up to five messages, headers only; preview shows a bounded text snippet
and message headers, not the full body or attachments. Search accepts Gmail's
usual query syntax. Calendar lists up to ten primary-calendar events in the
next 1–30 days (default seven), including all-day dates. All-day end dates
are exclusive.

### Test a real write (only if you want it)

Create a personal event without guests. Replace the example time/date with
a future slot suited to your timezone. The two timestamps must have explicit
UTC offsets, for example +05:30 for IST, or Z for UTC.

```text
/skill calendar add 2026-12-23T10:00+05:30 | 2026-12-23T11:00+05:30 | SQUARE test
```

Review the preview and type exactly `CREATE` to make the event; anything else
cancels. For Gmail sending, grant send permission separately:

```text
/skill gmail connect send
/skill gmail send YOUR_EMAIL@example.com | SQUARE test | Hello from SQUARE
```

Replace YOUR_EMAIL@example.com with **your own** address to test safely.
Review the exact account, recipient, subject and body and type exactly `SEND`
to send. Only one recipient and plain text are supported. No CC/BCC,
attachments, deleting emails, editing/deleting events or guest invitations.
If Google does not confirm a write, check the Calendar or Sent mail before
retrying; SQUARE never automatically retries a write.

```text
/skill calendar status
/skill gmail status
/skill calendar disconnect
/skill gmail disconnect read
/skill gmail disconnect send
```

Disconnect discards the in-memory grant, not Google's server-side consent.
Remove consent from https://myaccount.google.com/connections if desired (this
may also revoke the existing Part 3 login because the same OAuth client is used).
All private skill grants are cleared on /lock (including auto-lock), /logout,
account/profile changes and program exit; after unlocking or restarting,
reconnect the skills you want. Expired/revoked tokens require reconnecting.
Writes require a fresh explicit confirmation within 60 seconds; a stale
confirmation is cancelled when input returns. The existing terminal auto-lock
is input-driven, not a background screen lock. Private content stays out of
Gemini and encrypted chat memory; however, it is printed locally, so keep the
terminal private and clear it before sharing your screen.

For offline verification:
```powershell
python -m unittest discover -s tests -v
```
Private skills intentionally refuse standalone `python -m skills` execution
because that runner has no unlocked Vault. The offline tests mock OAuth and
API responses, including confirmation, lock and logout. A live check requires
your configured Google project and consent.

Spotify, file finding and banking are not implemented in Step 4.3.
Banking will remain sandbox-only.
