# SQUARE Brain — integration repair, Part 1 Step 1

The original Python Brain remains the single source of intelligence. This repair
introduces a lazy provider interface; the terminal and the existing one-question
Echo Workspace use the same implementation. Echo's normal chat and persistent
native conversation are addressed in the following steps.

## Private setup on Windows

From the repository root:

```bat
py -3 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Keep your existing private root `.env` (do not overwrite unrelated settings):

```dotenv
SQUARE_AI_PROVIDER=gemini
GEMINI_API_KEY=YOUR_PRIVATE_KEY
# Optional: GEMINI_MODEL=<a Gemini model available to your API key>
```

Environment variables take precedence over the file. Gemini is the only
implemented provider; future providers implement `AIProvider` in
`brain/providers.py` and receive a normalized conversation, instruction and
optional document. There is no automatic fallback or unexpected provider switch.
The existing default model is preserved.

Check the local configuration without sending any request:

```bat
.venv\Scripts\python.exe brain\llm.py
```

Run the terminal:

```bat
.venv\Scripts\python.exe brain\chat.py
```

Even if Gemini is unconfigured, modes, moods and independent skills can run.
For example, type `/skill time` and `/teacher`. A normal question requires a working
Gemini API key and network. A configured status does not prove API access.
Restart after changing an already-initialized provider's credentials or model.

## Verification

```bat
.venv\Scripts\python.exe -m unittest discover -s tests -p test_brain_provider.py
cd echo
npm test
```

The regression tests use fake providers and SDK objects, not a live account.
They cover lazy initialization, settings, secret-safe errors, conversation
serialization and all mode/mood combinations, plus minimal legacy PDF safeguards.
The Electron bridge uses structured results while remaining compatible with
older Brain source checkouts. PDF Teacher's full native UI and robust document
lifecycle are reserved for Step 1.5; a remote deletion failure is now reported
rather than treated as confirmed. Live provider and Windows-device QA remain
necessary.

## Part 1 Step 2 — native multi-turn Echo

Open the full desktop Echo (not the floating companion or the browser), then
Chat → **Use AI Brain**. Approve the native dialog to enable Gemini. Each
message uses the same local Python worker and up to 12 recent AI turns
(with a further 24,000-character context limit). The visible transcript is
separate from offline chat. The app does not write AI turns to Supabase,
guest storage or Vault. The configured provider receives the typed question,
recent AI context and selected mode/mood; its own data policies and usage
limits apply. No existing chat history is imported into the session.

The user can return to offline chat at any time. End/clear the AI session to
reset context. Switching to Tools, closing the chat, hiding the desktop
window, account/companion changes, navigation, timeout and app exit also
end the session. Idle sessions expire after 15 minutes. Cancelling an
in-flight request stops the local worker and discards its result; it cannot
recall data already submitted to the provider. A new AI session requires
fresh consent. Use the Tools connection picker if the trusted SQUARE folder
is not detected; it must contain the Step 1 provider code. No local HTTP
server is started.

The original Tools → Ask Gemini path remains a separate one-question
operation. Public web Chat still uses built-in replies and manual handoffs.
Ears can dictate the message, but sending remains explicit. Full mode/mood
synchronization (including Eyes), TTS of general replies, private Vault
integration and native PDF Teacher are later steps.
