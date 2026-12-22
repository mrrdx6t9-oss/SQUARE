# Dashboard / Groq update

See [SQUARE-DASHBOARD-HANDOVER.md](../SQUARE-DASHBOARD-HANDOVER.md) for the new full-world glass navigation, local Eyes access, and private Groq configuration. Main chat uses Groq only; old Gemini/PDF tooling stays separate.

# SQUARE 5.8 · Echo Chat + Workspace + Ears · desktop source preview

## Run the 5.6 portable build (historical)
1. Extract the entire Windows ZIP into a normal folder.
2. Open **SQUARE Echo.exe**. Do not run the executable directly inside the ZIP.
3. Use **Explore as guest** immediately, or create an account and confirm by email before signing in.
4. Choose Echo Boy or Echo Girl. The same 5.4 worlds and expressions remain available.
5. In the companion selector, enable local microphone listening and (optionally) allow camera expression checks. Windows may require microphone/camera access for desktop apps in Settings.
6. Say "Hey Echo". Echo should appear near the taskbar, speak using an installed Windows voice, and briefly check facial expression if enabled. Drag its face to move the actual overlay window. Pin it if desired.
7. Use Test Echo or Ctrl+Shift+E to test without speech recognition. Close with X or the tray menu. Echo also dismisses after 90 seconds. Open SQUARE from its tray icon to return or quit.

The ZIP includes the Electron Windows x64 runtime, local MediaPipe model, and offline inference code. It is an unsigned development build. Live Windows microphone, camera, voices, and GUI still need physical-device testing. A Windows English desktop speech recognition language and installed voices are needed for voice operation. If a gender-specific voice is unavailable, the Windows default voice is used. The wake recognizer uses Windows System.Speech with a phrase grammar, not a custom OpenWakeWord model.

## Privacy
Microphone and camera are off until enabled for the current app run. Listening is local. The wake word recognition process pauses while the companion is summoned. The camera samples for about 2.6 seconds after model loading, with a 12-second session timeout. It stops after results, denial, dismissal, or timeout. No images, audio recordings, or expression readings are uploaded or stored. Camera-based expression estimates are rough cues and can be wrong; neutral fallback is available. Supabase stores the email account, chosen companion and signed-in chat history. No camera data or microphone recordings are uploaded. Account connection needs internet. Guest mode does not need Supabase.

## Account setup
A free SQUARE Supabase project has been created, with an owner-only preference table. Email confirmation depends on the project's default mail and redirect settings. If email confirmation opens an unavailable localhost redirect, the confirmation may still have completed; return to SQUARE and sign in. Full email delivery and confirmation have not been exercised on a real account.

## Build from source
Install Node.js LTS on Windows x64, then run start-windows.cmd. It installs locked package versions and prepares local assets. Run npm test for tests. The prepared SDK and MediaPipe WASM files in the portable build are pinned by package-lock.json. The source archive omits generated vendor and WASM bundles; npm run assets restores them. The face model is included.

## Verification
Eleven Node tests pass, including the main-process IPC flow (mocked Electron), session movement, stale session rejection, camera access checks, expression mapping, and Echo chat routing. Supabase ownership policy was tested with rolled-back synthetic rows. Security advisor reported no lints. The Electron GUI has not been run on a Windows device. The 5.6 live web guest flow was tested for Echo Girl, mood matching, built-in replies, Google and ChatGPT handoff, and copying a question.

## 5.6 — Echo Chat

After entering a world, choose **Chat** to open Echo's themed conversation panel. Both companions use their own chat history. Mood colors and artwork follow the selected world. Local replies are deterministic, not a general AI service; unfamiliar questions offer a ChatGPT handoff, and current-information questions offer a Google search. Only clicking a handoff opens the external service. ChatGPT uses a separate Copy question button, followed by opening ChatGPT and pasting. Google receives only the selected question on click.

Guest chat history stays in the current tab's session storage. A signed-in user loads and stores their latest 100 turns per companion in `public.echo_chat_turns`. Clear deletes the conversation for the active companion after confirmation. Cloud save failure is indicated to the user; unsaved messages are only retained in the current page. The table permits authenticated users to select, insert and delete only their own history. Apply `db/echo_chat_turns.sql` only on a project where it is not already installed. No secret keys or paid AI API are needed.

The chat panel is deliberately omitted from the summoned 340 × 330 native overlay; it is accessible in the full companion window and browser. The native host opens allowlisted external handoff URLs in the system browser, not inside Electron. Windows device QA remains required.

### 5.6 QA
Run `npm test` for the original host and classifier tests plus local routing tests. Verify the guest flow and both companions, clear and reload, all world changes, external handoff, account isolation, and Windows host browser launch. Existing real-email account confirmation remains a manual QA item.

## GitHub and Vercel

This 5.6 Electron/web project lives in the repository's `echo/` directory, retaining the earlier Python-based SQUARE implementation at the repository root. Set the Vercel project root to `echo`; the included `vercel.json` defines the install and test/build process. The static deployment excludes all native-only runtime assets. On a fresh checkout run `npm ci --omit=dev` and then `node scripts/build-web.cjs` to create `dist/`. The source includes only the public Supabase publishable key and URL; never commit secret or service-role credentials. Database migrations remain explicit owner-controlled operations, not automatic browser builds.


## 5.7 Workspace: connect Parts 1–4 to Echo

Use a trusted checkout of the unified SQUARE GitHub repository. The original Python project remains at the root and the Electron app lives in `echo/`.

1. Install Python and Node.js LTS. In the repository root, create the original Python virtual environment (`py -3 -m venv .venv` on Windows), and install the existing `requirements.txt` into it.
2. Configure the existing root `.env` locally if needed: `GEMINI_API_KEY`, optional `GEMINI_MODEL`, `OPENWEATHER_API_KEY` and `GNEWS_API_KEY`. Do not place secrets in the web configuration, GitHub, or the chat.
3. On Windows double-click `echo/start-windows.cmd` (or run `npm ci`, `npm run assets`, and `npm start` from the echo folder).
4. Open the full Echo chat, then **Tools**. The repository root is recognized when you run from the checkout. For a separately installed desktop app, select your own trusted repository root with **Connect SQUARE folder**.
5. **Local clock**, **Weather** and **News** use the original allowlisted skills. **Ask Gemini Brain** starts a fresh Python process; the native host confirms the exact question and sends only that question with the selected mode and mood. There is no conversation, Vault, file or account data in the request. Results are ephemeral and are not saved in Echo's Supabase chat history.
6. **Open private SQUARE terminal** is Windows-only. It launches the original `brain/chat.py` in a separate interactive console. Use the existing authentication, Vault unlock and confirmation flows there. The public panel never gets the passkey or private account responses. This is a launcher, not an embedded private-account API. PDF and legacy voice controls remain in the original terminal.

The web deployment runs a local clock and the existing chat handoffs; it does not access the local Python project, personal files, Vault or private skills. Gemini and public provider requests need your existing valid keys and internet; no new secret is required for the browser. A Windows source run and live provider/account verification are still required before calling this a production release.

### Verification

`npm test` includes allowlist, IPC sender gating, a temporary Python fixture with fake Brain and public skills, error redaction, cancellation and oversized request checks. Python-dependent tests skip only if Python cannot be located (install Python for complete desktop verification). The original clock was also exercised against the actual prior SQUARE Python source.


## 5.8 Ears (Part 6.1): local voice input

Ears extends the original opt-in **Hey Echo** wake-word listener. In the full Windows Echo window, open Chat and click the microphone icon; in Chat → Tools, choose a text-input tool and click **Dictate with Ears**. Confirm the native microphone prompt, speak one short English phrase, then review or edit the result. Send Chat or Run Tool yourself. The transcript is a draft, never an automatic command, provider request or account action.

The native host uses Windows System.Speech with the installed English desktop recognition engine and dictation grammar. It releases the wake-word listener before acquiring the microphone and resumes it only if it was enabled. A phrase ends on silence or recognition, a 20-second host limit, cancellation, loss of focus, page navigation, closing/hiding the UI or app exit. A stuck microphone process blocks further sessions until restart. The normal wake word remains separately opt-in. Browser microphone permissions remain disabled; voice input is not available in the web preview. No recorded audio files, cloud speech-recognition requests, raw microphone streams, automatic speech-to-provider transmission, or raw OS error messages are exposed. This is local single-utterance transcription, not continuous conversation, speaker identification, non-speech sound or vocal emotion recognition, background monitoring, or multilingual speech support.

Windows requires a usable microphone, Windows desktop microphone permissions and an installed English System.Speech recognition language with dictation support. If unavailable, use the normal text input. A spoken result may be inaccurate; always review it before sending, particularly for account or provider operations.

Tests cover protocol bounds, cancellation, late result rejection, no automatic submission, unsupported web and overlay contexts, native confirmation, exclusive wake-word microphone handoff and restart, plus PowerShell parser validation on Windows CI. Real microphone and recognition accuracy must still be checked on the owner's physical Windows device.

## Part 2.1 — Eyes webcam diagnostic

From the full native Echo companion, open Chat and click **Check camera**.
Confirm the native prompt; in the diagnostic window choose **Start preview**.
The mirrored preview marks the largest detected face in green, other
detected faces in cyan, and displays a face count (up to four). A landmark
model is loaded from the existing local MediaPipe assets. This approximate
face-presence check is independent of the optional wake-camera permission
and does not infer expression, mood or identity. It sends nothing to Brain,
Vault, Supabase or any external service. No images are saved. Only include
people who agree to be on camera.

Stop the camera or close the window; focus loss, hiding, navigation or app
exit also ends the session. A host-enforced 30-second window lifetime
includes startup time. A new diagnostic requires fresh consent. Wake and
Ears requests cannot overlap the camera check. Normal wake sampling retains
its previous behavior. The public browser preview has no diagnostic camera
access. Run `npm run assets` to prepare the existing local vision bundle;
the diagnostic does not require the Python emotion ONNX model.

The original OpenCV test remains available from the repository root with
`python eyes/face_detect.py` in a correctly configured Python environment.
Its standalone window and its original dependencies remain unchanged.
The new UI is tested using simulated capture and Electron IPC; physically
test the native camera, model loading, preview tracking and physical camera
indicator on Windows before release.

## Part 2.4 · Live expression (native only)

Install the root requirements in the checkout's .venv and use the current
Echo desktop sources. In a packaged host, connect that trusted SQUARE folder
in Tools first. In full Echo Chat, choose **Live expression**, read the
notice and select **Start live expression**. Include only yourself. The
estimate is an uncertain description of a facial expression, not a reading
of feelings or health. Use **Stop & close** or Escape to cancel. Windows
may require camera access for desktop apps. No microphone or web camera
permission is granted by this feature. Check camera remains face-only.

### Windows device acceptance checklist

- [ ] Decline consent and check the camera light stays off. Try a missing
      model or dependency and verify unavailability before camera access.
- [ ] With consent, check no-face, uncertain and single-face readouts.
      Test multiple boxes with a synthetic fixture. Do not include bystanders.
- [ ] Try OS denial, camera in use and disconnection. Confirm safe failure.
- [ ] Stop, blur, minimize, navigate away, quit and wait for the 30-second
      timeout in separate runs. Confirm the camera indicator and Python
      process exit, then reopen and check no previous result reappears.
- [ ] Check wake sampling, Check camera and Ears cannot overlap the session
      and that normal operation resumes. Verify no new chat, mood change,
      files, recordings or external requests arise from the diagnostic.
- [ ] Check the browser build contains no live diagnostic or local bridge.

## Part 2.5 · Adapt once

In native Chat select Eyes and click Adapt once. Consent applies to one
local camera session only. A stable cue changes the world and conversation
mood once, leaving the role alone. Future AI requests can include that
mood label. There is no camera data, score or source metadata in a request.
The label is an estimate, not evidence of how you feel. The separate Sample
Eyes button still uses MediaPipe. Live expression only displays labels.

Windows QA: decline once, then try an authorized session with one person.
Check that weak evidence, timeout and cancellation leave the mood alone.
Check automatic closure on a stable cue, immediate Manual and Clock control,
no stale cue after switching away, unchanged role and camera release.
