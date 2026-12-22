# SQUARE 5.5 · Windows preview

## Run the portable build
1. Extract the entire Windows ZIP into a normal folder.
2. Open **SQUARE Echo.exe**. Do not run the executable directly inside the ZIP.
3. Use **Explore as guest** immediately, or create an account and confirm by email before signing in.
4. Choose Echo Boy or Echo Girl. The same 5.4 worlds and expressions remain available.
5. In the companion selector, enable local microphone listening and (optionally) allow camera expression checks. Windows may require microphone/camera access for desktop apps in Settings.
6. Say "Hey Echo". Echo should appear near the taskbar, speak using an installed Windows voice, and briefly check facial expression if enabled. Drag its face to move the actual overlay window. Pin it if desired.
7. Use Test Echo or Ctrl+Shift+E to test without speech recognition. Close with X or the tray menu. Echo also dismisses after 90 seconds. Open SQUARE from its tray icon to return or quit.

The ZIP includes the Electron Windows x64 runtime, local MediaPipe model, and offline inference code. It is an unsigned development build. Live Windows microphone, camera, voices, and GUI still need physical-device testing. A Windows English desktop speech recognition language and installed voices are needed for voice operation. If a gender-specific voice is unavailable, the Windows default voice is used. The wake recognizer uses Windows System.Speech with a phrase grammar, not a custom OpenWakeWord model.

## Privacy
Microphone and camera are off until enabled for the current app run. Listening is local. The wake word recognition process pauses while the companion is summoned. The camera samples for about 2.6 seconds after model loading, with a 12-second session timeout. It stops after results, denial, dismissal, or timeout. No images, audio recordings, or expression readings are uploaded or stored. Camera-based expression estimates are rough cues and can be wrong; neutral fallback is available. Supabase stores email account and chosen companion only. Account connection needs internet. Guest mode does not need Supabase.

## Account setup
A free SQUARE Supabase project has been created, with an owner-only preference table. Email confirmation depends on the project's default mail and redirect settings. If email confirmation opens an unavailable localhost redirect, the confirmation may still have completed; return to SQUARE and sign in. Full email delivery and confirmation have not been exercised on a real account.

## Build from source
Install Node.js LTS on Windows x64, then run start-windows.cmd. It installs locked package versions and prepares local assets. Run npm test for tests. The prepared SDK and MediaPipe WASM files in the portable build are pinned by package-lock.json. The source archive omits generated vendor and WASM bundles; npm run assets restores them. The face model is included.

## Verification
Six Node tests pass, including the main-process IPC flow (mocked Electron), session movement, stale session rejection, camera access checks, and expression mapping. Supabase ownership policy was tested with rolled-back synthetic rows. Security advisor reported no lints. The Linux sandbox prevents launching Electron GUI, so this build has not been run on a Windows device.
