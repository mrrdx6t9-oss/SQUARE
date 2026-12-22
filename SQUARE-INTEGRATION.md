# SQUARE integration and release checkpoints

The root is the original Python-based SQUARE system. The `echo/` folder is the independent Electron/web companion. Do not delete the original tree when deploying the companion.

| Part | Owner/source | Status in unified repository |
|---|---|---|
| 1.1–1.5 Brain | `brain/` | Original modes, moods, Gemini, conversation and PDF support retained. |
| 2.1–2.5 Eyes | `eyes/`, `echo/web/camera.js` | Original local classifier and separate Echo face inference retained. |
| 3.1–3.5 Vault | `vault/` | Original local/Drive workflow retained; intentionally not exposed to the browser. |
| 4.1–4.4 Skills | `skills/` | Original public and private skills retained. Banking is not implemented. No confirmed 4.5 specification. |
| 5.1–5.3 | Original avatar and voice history | Preserved in Git history. |
| 5.4 | `feature/echo-5-4`, PR #4 | Merged; original root changes preserved. |
| 5.5 | `archive/echo-5-5` | Archived exact source checkpoint; later 5.6 contains the companion implementation. |
| 5.6 | `feature/echo-5-6`, PR #5 | Merged; independent companion, chat, owner-only Supabase storage and external handoffs. |
| 5.7 | `feature/workspace-5-7`, PR #6 | Draft additive integration; local-only Python bridge, private terminal launcher, regression tests. |
| 5.8 / Part 6.1 Ears | `feature/ears-5-8` | Local one-utterance voice-input integration into Chat and Workspace; desktop-only, native confirmation, review before send. |

## Known commit checkpoints

- 5.4: `865cc66b1e00edc2b753a99ad329d83fd5fd6f66`
- 5.5: `7d7c3ed93dc9f995ceba778a800eb479abd8b702`
- 5.6: `61bc25b94111a8d01ee37bf7c37c2c21ba4d1c8e`
- 5.7: `a89fec92c9303c3722133d52f0e113334c44d2ce`
- Unified master (both merges): `5376f2846ce5433cc1af172d188bee1613df6c8c`

These immutable commit SHAs and retained branches are checkpoints, not formal GitHub release tags.

## Release gate
- Run `cd echo && npm test && node scripts/build-web.cjs` after installing the locked dependencies.
- Install original Python requirements privately; do not commit `.env` or account credentials.
- Run physical Windows QA for microphone, camera, wake word, Ears one-phrase transcription/cancellation and recognition accuracy, voices, window behavior, Python bridge, original private terminal and account confirmation.
- Test actual Gemini, OpenWeather and GNews keys on the user's device. Use owner-approved test accounts for private integrations.
- Confirm Supabase owner-only access and email verification on the real account.
- Grant Vercel's GitHub application access to the private repository; choose `echo` as project root; keep independent known-good preview until the linked deployment is verified.
- Publish formal releases only after the release gate; preserve historical source and artifacts.

## Part 1 Step 1 — Brain provider foundation
A draft integration branch based on 5.8 introduces a lazy Python AI provider
boundary and structured results for the existing one-shot native Workspace
bridge. Terminal commands, mode/mood definitions and Vault history schema
remain compatible. Missing Gemini configuration or dependencies no longer
prevent non-AI terminal operations. Only Gemini is implemented; other
providers are explicit future adapters. See `brain/README.md` for private
configuration, local diagnostics and tests. Persistent native chat, full
mode/mood synchronization, and complete PDF Teacher integration remain
subsequent steps. Real credentials and physical Windows behavior are not
verified by the synthetic tests.

### Part 1 Step 2 — persistent native AI session
The full Echo chat now offers opt-in Gemini conversation via a persistent
local Python child using the shared Step 1 Brain. Prior successful AI turns
are bounded in process memory. Offline history and cloud account storage
remain separate, with no Vault, file, or private-skill IPC. Native consent,
session IDs, bounded JSON lines, timeout/cancel and renderer lifecycle resets
are enforced. The browser retains its original offline/handoff behavior.
Automated tests exercise a real Python worker with a synthetic provider and
mocked renderer/host; live Gemini and physical Windows UI QA remain pending.

### Part 1 Step 3 — shared conversation modes
The scene header, Chat/Tools selector, local reply style and Python Brain
requests now share the same four role definitions. Mode changes affect future
requests only, preserve active native AI history, and never alter mood.
Full mood and Eyes integration remains Step 1.4. Mode state is page-local;
independent terminals keep their own mode. No storage or consent expansion.

### Part 1 Step 4 — shared mood and bounded Eyes cues
A shared mood state connects the mood-world controls, Chat/Tools and the
original Brain prompts. Manual overrides clock/Eyes; clock exactly follows
the Python schedule. The full native UI may opt in to the existing bounded
local MediaPipe wake sampling and receives only a correlated validated cue
label or no-cue/cancel status. No continuous capture, public camera access,
raw frame or score sharing with Brain, or account schema change. Missing
and stale samples preserve the last selected mood. Existing standalone
Python Eyes is not restarted or replaced. The synthetic provider and mocked
IPC tests do not establish physical device or inference accuracy.

### Part 1 Step 5 — native PDF Teacher
The PDF Teacher tool uses a native one-file picker and consent, bounded
local PDF snapshot, and isolated Python worker with the original teacher
prompts and selected mood. Explicit questions resend the document inline
without creating an uploaded Gemini Files API resource; no IPC path or
document bytes are accepted from the renderer. Session and transcript
remain in memory; nothing is added to Supabase, Vault or ordinary AI
history. Native limit 10 MiB; the original terminal remains compatible
with its separate 20 MiB upload path and explicit cleanup warning.
Provider and physical Windows QA pending. All Part 1 integration code is
now on review branches; no release, deployment or merge is implied.

### Part 2 Step 1 — local camera and face detection
The original `eyes/face_detect.py` is an independent OpenCV webcam test,
using a Haar cascade and marking the largest face. It is retained.
Full native Echo now offers **Chat → Check camera**, a separately consented,
isolated local preview window with live landmark-derived face boxes and a
count capped at four. The already bundled MediaPipe task is reused with
blendshapes disabled rather than starting another Python camera process.
The diagnostic uses no microphone, identity recognition, emotion inference,
mood updates, photos, recording, provider calls, or result persistence.
The camera is independent of the wake-camera toggle. The host pauses wake
listening, prevents competing wake/sampling/dictation sessions, and destroys
the preview on timeout (30 seconds including startup), close, focus loss,
navigation, or quit. The native diagnostic assets are excluded from the
public web build. Hardware-free tests validate geometry, permissions,
cancellation and release; the real model, webcam, and native window still
require physical-device QA. Dataset, classifier, live mood and mood-engine
integration are distinct later Part 2 steps.

### Part 2 Step 2 — FER2013 dataset audit
The original `eyes/check_dataset.py` developer utility is upgraded against
the existing Colab training notebook and exported label metadata. It
validates the seven classes and 48×48 grayscale contract, measures class
distribution, image readability and dimensions, and flags exact decoded
image leakage across splits or conflicting labels. Full scan is the default;
deterministic sampling is explicitly marked incomplete. Existing data is
never changed. Preview grids are opt-in, stored under ignored `eyes/data/`,
and never opened or uploaded automatically. Reports contain aggregate
counts; local relative examples are optional. No dataset or new runtime
dependency is added to Echo. See `eyes/README.md` for commands, exit codes,
limitations and synthetic tests. A dedicated Windows/Ubuntu Eyes CI job
checks the real OpenCV decoder against generated non-face images. Owner's
actual dataset, near-duplicate and label/representativeness review, and
classifier accuracy remain unverified.

### Part 2 Step 3 — shared ONNX expression classifier
The original model and label metadata remain byte-identical. Python
`eyes/emotion.py` now provides a lazily loaded, validated, CPU-only OpenCV
ONNX classifier using the exact training tensor contract and stable
seven-logit softmax. Its legacy dictionary API and original 0.40
uncertainty threshold are preserved; invalid inputs and invalid model
outputs fail explicitly. Existing Python live and mood callers preflight
the model with a synthetic input before opening the webcam. The separate
native MediaPipe behavior remains unchanged. `eyes/test_model.py` provides
a dataset-free model smoke test and a full-audit-gated sampled or full
test evaluation with aggregate confusion, accuracy and uncertainty
metrics. No training or model modification, camera capture, storage,
network or claim of actual emotion accuracy is added. The Eyes CI
workflow requires the original bundled model to run on both OSes.
Real FER2013 evaluation and physical webcam QA remain pending.

### Part 2 Step 4 — live expression diagnostic

Full native Echo → Chat → Live expression. A separate native consent starts a
single local Python worker in the trusted checkout. It owns the only stream
for this diagnostic. Echo displays transient labels, never scores or images.
See eyes/README.md for protocol and echo/README.md for Windows verification.
No change to the standalone developer tools, MediaPipe sampling, mood source,
Brain, Vault or public web capabilities. Step 2.5 is deliberately separate.

### Part 2 Step 5 — local mood adaptation

Native Echo Chat → Source → Eyes → Adapt once. Each click requires separate
consent. A bounded ONNX session applies one stable mood and closes. Manual,
clock, quick MediaPipe samples and the read-only live expression check
remain independent. No background tracking. See eyes/README.md for rules.

### Part 3.1 — Google sign-in for the original Windows Vault

In full desktop Echo, connect a trusted checkout of this revision in Tools. Install the root requirements.txt in its .venv and place the local Google Desktop OAuth configuration in vault/client_secret.json. Never commit or distribute that file. Close other private terminals before starting.

Choose **Google sign-in · Vault** and confirm. Echo reports only whether it launched the private terminal. Finish Google consent in the system browser (openid, email, profile and Drive app data). The loopback callback waits up to two minutes. Check the result with /whoami in the terminal. A returning protected profile still requires its existing unlock. A new account follows the original setup. Use /login to retry and /logout before switching accounts. Quitting alone leaves the login cached.

The original google_token.json and user.json in %LOCALAPPDATA%/SQUARE are sensitive local files outside passkey protection. Local logout clears the cache without revoking the Google grant. The browser and Supabase sessions are independent. No terminal data, account identity or Google credentials are returned by the launcher.

Windows manual checks with a test account should cover cancelling the native prompt, cancelling Google consent, first login, reopening a protected profile, refusing unlock, local logout and relaunch. Confirm the overlay and web app cannot launch sign-in.

### Part 3.2 — Vault profile setup

After Google sign-in, use **Set up Vault profile** in full Windows Echo Tools to resume or edit setup. The terminal also supports /setup. Close other private terminals first. The original onboarding prompts choose Echo Boy or Girl, local voice playback, a preferred name and optional passkey protection. These are local Vault preferences. They do not update the web account or switch an already open Echo window.

A protected profile requires unlock and confirmation before editing. Turning protection off requires a separate confirmation. Cancelling or failing passkey creation discards pending edits. The account must still match at save time. Profiles with linked memory keep the original setup restriction. Restore a damaged profile from a trusted backup before editing.

For manual Windows QA use a test account. Cancel mid-setup, resume, preview both voices, save, restart and check /profile. Check refused unlock and declined protection removal preserve the profile. Verify that private details never appear in the Tools panel.

### Part 3.3 — Passkey and auto-lock

In full Windows Echo Tools choose **Passkey & auto-lock**. Close other private terminals first. This opens a new terminal using the connected project and the normal startup unlock. It cannot lock a different terminal, the web account or the PC. Enable protection using /setup before using these commands.

- /lock clears the current screen before cleanup, stops local Eyes and releases the PDF. Unlock is required to continue.
- /autolock shows the current setting. Use /autolock 1 through /autolock 240 for minutes or /autolock off to disable it.
- /passkey change uses the original confirmation and memory handling. Enter passkeys only in the private terminal.

The interactive Windows chat prompt checks inactivity while waiting for keys. Typing resets the timer. Expiry discards the unfinished line. This simple prompt supports backspace but does not provide shell history or cursor navigation. Other platforms and redirected input check elapsed time on submission. The timer does not run inside nested prompts or while commands execute. Screen clearing cannot guarantee removal of external terminal logs.

Windows manual QA with an isolated test profile should verify a one-minute idle lock without Enter, typing resets, cancellation, restart with the saved timeout, and passkey change with and without linked memory. Check that the Tools panel receives no profile data.

### Part 3.4 — Encrypted Vault memory

Close other private terminals. In Windows Echo Tools choose **Encrypted memory**, confirm and complete the existing terminal unlock. This shows status without enabling memory. A previously enabled profile loads saved history after unlock. Echo web history remains separate.

- /memory on requests consent for first setup and confirms the passkey. Keep the original recovery key private. Saved text can be included in Gemini chat requests.
- /memory status checks local size and Drive availability. /memory view shows the active history in the terminal.
- /memory off saves and clears the active chat while retaining stored copies. Check the terminal for storage or sync errors. /memory forget is permanent and requires confirmation.

The original SQM1 format retains up to 60 chat messages. Tagged PDF turns are excluded. Local autosave runs after replies. Drive sync is attempted every five replies and on lock or exit while enabled. The Drive credential must match the account. Offline use can continue locally. Upload checks the last observed encrypted Drive copy and pauses on unreadable or conflicting data. This is a preflight check, not an atomic multi-device merge. Avoid concurrent sessions and preserve both copies before resolving conflicts.

Manual QA requires an isolated Google test account with Drive app data access. Verify opt-in, restart, lock and unlock, offline use, restoration, and switching off with disposable messages. Never paste credentials, passkeys or recovery material into the chat.

### Part 3.5 — Vault recovery

Close other private terminals and choose **Vault recovery** in Windows Echo Tools. Opening the tool starts the normal unlock flow. A successful unlock may load and sync previously enabled memory. Use /recovery for status and /recovery new to create or rotate a key after confirming your passkey. Save the key privately and confirm it in the terminal. Avoid screen sharing or terminal logging.

If you forgot the passkey, press Enter at the unlock prompt. Choose R when available. Enter the saved recovery key, choose a new passkey and confirm the replacement recovery key. Keep the existing recovery key until the save succeeds. Recovery preserves the encrypted history and requires the original local profile containing the wrapped keys.

W is a destructive last resort. It requires confirmation, fresh same-account Google verification, a replacement passkey and typing WIPE. Saving the new protected profile removes the old memory keys before file cleanup. Cleanup failures may leave encrypted files on the device or in Drive. This operation cannot be undone through the app.

For Windows QA use disposable accounts and synthetic messages. Check cancellation, restart after key rotation, preserved history and rejection of a different Google account. Never test wiping against real user data.
