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

## 4.4 — Spotify and names-only file finder

All private skills require a signed-in, passkey-protected, unlocked Vault.
No new Python packages are needed. These skills are explicit commands, never
AI-triggered actions, and their results stay out of Gemini and chat memory.

### Spotify setup (optional)

Spotify's personal Development Mode requires a Premium account and supports
only a small number of authorized test users. Player controls require Premium.
See https://developer.spotify.com/blog/2026-02-06-update-on-developer-access-and-platform-security.
Use this as a non-commercial personal project, not a commercial streaming app.
If you do not have Premium, you can still use the file finder independently.

1. In the [Spotify Developer Dashboard](https://developer.spotify.com/dashboard),
   create/select your app for personal use. Add your own Spotify account to
   authorized users if required by the dashboard.
2. Add exactly this redirect URI in app settings:
   `http://127.0.0.1:8765/callback`
3. Copy its Client ID into the **existing private root .env**:

```dotenv
SPOTIFY_CLIENT_ID=YOUR_SPOTIFY_CLIENT_ID
```

Do not add or share a client secret. SQUARE uses Spotify's official Authorization
Code with PKCE flow, a loopback-only callback, and a random state check. Requested
scopes are `user-read-playback-state` and `user-modify-playback-state`. The user
chooses their own Spotify account in the browser; the session grant is bound
to the unlocked Vault account, even if the Spotify login is different.

Start Spotify on your computer or phone and manually start playback on the
intended active device. Then in the SQUARE terminal:

```text
/skill spotify connect
/skill spotify search Arijit Singh
/skill spotify now
/skill spotify play
/skill spotify pause
/skill spotify next
/skill spotify previous
/skill spotify status
/skill spotify disconnect
```

To play a particular track, copy its complete `spotify:track:...` URI from the
search result and run `/skill spotify play <track URI>`. Search shows at most
five tracks with artist, track URI and Spotify link. The play command without
a URI resumes the current player. Controls are direct, user-issued commands
affecting the active Spotify device; nothing is scheduled in the background.
SQUARE doesn't stream, download, alter or synchronize Spotify audio, and
never passes Spotify metadata to AI models. Reconnect if the session access
token expires; no Spotify refresh token is stored. A 403 may indicate a Premium,
app/user approval or permission limitation; a 404 may indicate no active device.
There are no automatic network retries.

### Local names-only finder (no API key)

```text
/skill files add "C:\Users\YourName\Documents"
/skill files folders
/skill files local report
/skill files remove 1
```

Replace the example with a real absolute folder on your PC. SQUARE displays
the resolved folder path and asks you to type exactly `ADD`. It can scan the
selected folder and its visible subfolders using directory-entry metadata
only. Case-insensitive substring matching applies to the name of each file
or folder, not to its contents. Results display the folder number and relative
path, preserving spaces. It will not open, read, upload, alter or delete files.

Whole filesystem roots and direct UNC network paths are rejected; hidden
entries, symbolic links, Windows reparse points (including junctions), and
entries on a different filesystem device are skipped. Overlapping selections
are rejected. Replaced/inaccessible roots are skipped. Select up to eight
folders per session; a search returns up to 20 matches and is bounded by 10,000
entries, 25 directory levels and a best-effort 3-second scan budget (filesystem
operations themselves may block). Partial searches are labelled. This is a
read-only convenience finder, not a filesystem sandbox or security boundary
against another local process modifying paths concurrently. Pick specific
folders and do not point SQUARE at locations you do not wish to inspect.

### Google Drive names and metadata (optional)

In the existing Google Cloud project, ensure Google Drive API is enabled.
In Google Auth platform → Data Access, add this additional scope alongside the
Part 3 and 4.3 scopes:

```text
https://www.googleapis.com/auth/drive.metadata.readonly
```

This is a restricted metadata-only scope (not full Drive read access). Google
may require verification for wider distribution. Use your own configured
test user and existing Desktop OAuth client JSON.

```text
/skill files connect drive
/skill files drive Report
/skill files status
/skill files disconnect drive
```

Drive matches the beginning of a filename (Google's name-prefix search, not
full-text search). Up to 20 names are displayed with type, modification time
and size when provided. Shared-with-you files visible to the authorized
account may appear, but shared-drive corpora are not searched separately.
The request is restricted to normal Drive space, non-trashed entries, a single
escaped name literal and explicit metadata fields. It cannot request file
content, download/export, app-data memory or mutation endpoints. No Drive
file is opened automatically. Local search works even without Drive consent.

### Private session lifecycle

Spotify tokens, local folder selections and separately authorized Drive
metadata tokens are held only in the unlocked session. The existing Calendar,
Gmail and Vault behavior is unchanged. Locking, logging out, switching profiles
or quitting clears private skill state. After unlocking, reconnect Spotify
and Drive and select local folders again. Disconnecting does not revoke a
provider's server-side consent. Revoke that in the provider account settings
if desired. Keep the terminal private; use /lock to clear its screen.

Run the entire offline test suite from the repository root:
```powershell
python -m unittest discover -s tests -v
```

Spotify/Drive consent and responses are simulated in tests. Live verification
requires the user's configured Spotify/Google accounts and device. Local
directory tests run on temporary fixtures; Windows junction flags are tested
synthetically. Banking remains sandbox-only and is not implemented in 4.4.
