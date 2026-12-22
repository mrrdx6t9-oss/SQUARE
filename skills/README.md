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

Calendar, Gmail, Spotify, file finding and banking are not implemented
in 4.2. Future private-data integrations must enforce the appropriate Vault
checks and explicit authorization; banking will remain sandbox-only.
