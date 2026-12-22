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

## Part 1 Step 3 — one conversation mode

The Echo header and the selector inside Chat/Tools share the original four
Brain modes (Friendly, Teacher, PA, Opponent). Changing a mode updates the
scene accessories, a matching preview expression and suggested chat prompts.
It applies to the next message without restarting an active AI conversation.
Already-sent AI messages retain the mode used at submission. The scene's
five-mood layer remains independent. Native Workspace questions use the same
selection. Offline chat offers limited role-specific built-in replies and
honest manual handoffs; it is not a conversational AI.

The shared preference lives in the current Echo page only; it does not
synchronize with an independently launched terminal or persist to Vault.
No cloud schema or AI consent/storage policy changed.

## Part 1 Step 4 — independent mood and Eyes

Echo Chat and Tools now have a mood selector and a source selector. The
original five moods are independent of the four roles. Clicking a scene
mood or choosing a mood in Chat selects Manual and overrides other sources.
Auto · clock follows the original local-clock hours in `brain/moods.py`
(05–12 Chill, 12–17 Hyper, 17–22 Playful, otherwise Sleepy).

Eyes is available only in the full native Echo. Opt in to brief camera
checks on the desktop home screen, then select Eyes in Chat and press
**Sample Eyes** (or use the existing opted-in wake). The existing MediaPipe
overlay takes a bounded local sample; its expression cues are approximate,
not a reliable estimate of a person's feelings. Only a validated mood label
(Chill, Playful or Caring), or a no-cue/cancel status, reaches full Echo.
No usable face, denied permission, timeout, stale result or cancellation
leaves the current mood unchanged. Manual selection always wins. Explicit
samples finish automatically after a result and can be cancelled by the
user. This does not introduce continuous camera capture or public web
camera access. The Python terminal's original Eyes engine remains separate.

Each explicitly sent native AI message or Workspace question uses the
current mood and original role; no camera data or source metadata is sent
to the provider, only the selected mood label along with the existing
question/context. Changing mood never resets the AI conversation. The
AI transcript records the actual role and mood in RAM. Page reload resets
source and mood; no preference, cue or AI transcript is added to cloud or
Vault storage. Live camera and provider/device QA are still required.

## Part 1 Step 5 — PDF Teacher in native Echo

Open Chat → Tools → PDF Teacher. Connect a trusted checkout containing
Step 5 if the tool is not listed. Choose one local PDF (up to 10 MiB).
The native picker checks the file's extension, regular-file status, size
and signature, then asks for consent for the selected snapshot. Selecting
a PDF makes no provider request. Once you explicitly ask a question or
choose Summary, Key terms or Quiz, the PDF and bounded PDF-only context
are passed to the configured Gemini model as inline document input.
The original `teacher_prompts.py` presets are used; the tool always uses
Teacher mode and the current independently selected mood. Answers are
plain text, with requested page references where supported. AI answers,
page references and quiz grading can be incorrect; check the source PDF.

This path uses the existing provider adapter with inline bytes rather
than Gemini's Files API, to avoid creating a remote file object that may
require deletion after an interrupted child process. The smaller native
limit is deliberate to leave room for encoded input; requests resend
the document and may take longer or cost more. Provider data handling
policies still apply. Cancelling cannot recall previously sent data.
SQUARE keeps only one native PDF session, with no disk copies, no cloud
chat writes, no account/Vault or ordinary AI context, and no general file
access or skill execution. End, switch tools/accounts, close/hide chat,
navigation, timeout or app exit clears local document and dialogue.
Idle expiration is 15 minutes; use Choose PDF to start a new session.

The original terminal `/pdf`, `/pdf off`, `/summary`, `/terms`, `/quiz`
still work with its existing Files API upload path and 20 MiB size gate.
Terminal ordinary and PDF dialogue are now filtered from one another;
failed/unready remote documents are not attached. The existing best-effort
remote deletion warning remains, and no provider-wide erasure is claimed.
Public web Echo has no PDF picker or native PDF bridge. Real model support,
actual document parsing, page accuracy and Windows UI require live QA.
