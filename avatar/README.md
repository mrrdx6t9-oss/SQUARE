# SQUARE · 5.1 · Echo

Extract the archive and open index.html in a modern browser. Keep art/ beside the page. No server, network, packages, camera or credentials are required. Open index.html#hyper to start in the volcanic scene. Select Hyper and press Phoenix to replay. Press pause to hold a frame. With reduced motion enabled, playback starts paused.

## Asset selection

The project direction uses a single original 2D screen character across five habitats. Each habitat supports Friendly, Teacher, PA and Opponent accessories. Tap Echo or use the face menu to inspect 43 expressions. The three dots show shadow, fixed peak and highlight. The submood menu follows SQUARE's eyes/mood_settings.json. The colour pairs are design choices. The controls simulate inputs locally.

| Scene | Peak | Form | Visitor | Available submoods |
|---|---|---|---|---|
| Chill | #39D6DD | Aquatic glider | Dolphin | neutral |
| Caring | #45D44E | Sprout with feet | Butterfly | angry, sad, fear, disgust |
| Playful | #F8D32E | Cloud rider | Paper plane | happy, surprise |
| Sleepy | #6262FF | Moon cradle | Shooting star | Base only |
| Hyper | #FF4636 | Armoured robot | Phoenix | Base only |

## Editing

The readable HTML source includes CSS and plain Canvas JavaScript. The photos array references the five PNGs in art/. Edit scenes and pairs for palettes, face for expressions, robot for silhouettes, scenery for environments and encounter / visit for the visitor timeline. The phoenix function draws the feather layers, crown, tail and ember trail. Each seven-second pass has four wing cycles. Echo's motion follows the visitor position.

The package covers the 5.1 assets and local review controls. It contains no live emotion detection, desktop overlay, Android wrapper, permissions, voice services or discovery checklist. The standalone HTML version embeds the same art. SHA256SUMS covers the extracted files except itself.

## 5.2 web preview

Press **Float** to remove the illustrated scene and leave the idle character over a transparent canvas. **Worlds** restores scene selection. Pause or resume with the playback control. Escape or × stops animation and hides the character. **Show Echo** restores it. Background tabs suspend playback. The reduced-motion preference starts playback paused.

To embed the transparent view over a web page, load `avatar/index.html?companion=1` in a transparent iframe with a descriptive title and a size of at least 240 by 240 CSS pixels. The host controls the position and must leave other interactive controls accessible. Browser tabs can supply their own opaque backdrop. This is an in-page companion only.

## White Echo opening screen

Open index.html without a hash to start with white Echo. Themes offers a transparent canvas or four landscapes. Enter SQUARE opens the five existing worlds. Home returns to the opening screen. The #hyper deep link and ?companion=1 embedded view bypass the introduction.

The local calendar drives the greeting, seasonal quarter and fixed-date accessories. The hemisphere defaults to a time-zone estimate with a manual override. December through February is winter in the north and summer in the south. The estimate cannot represent every location or local climate. Christmas (Dec 24–25), Halloween (Oct 31), New Year (Dec 31 and Jan 1), Valentine's Day (Feb 14) and Earth Day (Apr 22) follow the device date. Birthday, Diwali and Holi are manual choices. Settings last for this page session.

Weather is optional. The local weather button requests browser geolocation and shares latitude and longitude rounded to one decimal degree with Open-Meteo. The returned current weather code drives a one-time effect. Local files can lack location access. Use HTTPS when hosting. No credentials or location records are stored. The offline effects and date presets work independently. Before commercial deployment, review https://open-meteo.com/en/terms and configure an appropriate service plan.

### Festival backgrounds

In Themes, Occasion selects the matching background and White Echo accessories. Auto follows the device date for the fixed dates above. Choose Seasonal for the usual seasonal background and outfit or None to remove the outfit. A Transparent landscape hides the artwork regardless of occasion. Manual weather takes precedence over ambient festival particles. Holiday scenes apply only to the welcome screen.

The embedded companion loads world illustrations only when Worlds opens and skips welcome artwork. In small embedded windows, the five mood buttons remain available and tapping Echo cycles the expressions. Use a larger view to access the full expression and submood pickers.

For the offline browser smoke test run `node tests/echo_browser.cjs` from the repository root with Playwright and its Chromium browser available in the development environment.

## 5.3 White Echo daily routine

The welcome screen uses device time. From 05:00 to 11:59 Echo wakes, stretches both arms, waves and returns to idle. From noon to 21:59 Echo waves on entry. From 22:00 through 04:59 Echo yawns, settles and breathes in sleep. The existing calendar check picks up schedule changes within a minute while playing. Returning to the tab or resuming also checks local time. No account or additional permissions are needed.

Open Themes to put Echo to sleep or wake Echo. Tap a sleeping Echo to wake it. Tapping an awake Echo interrupts the gesture and cycles expressions. A manual choice lasts until the next sleep or wake boundary or re-entry through Home. Reduced motion starts paused with static poses. The five worlds and embedded Float view keep their existing behavior.

Run `node tests/echo_routine.cjs` for clock and interruption tests. The Playwright smoke test accepts an optional CHROMIUM_PATH override.

## 5.4 Desktop placement

Echo stays centered in the app, including Float and the embedded companion. Taps still cycle expressions. Drag, Pin, Dock and keyboard positioning are reserved for the summoned PC overlay. Opening the companion URL alone gives no access to these controls.

Only the dedicated top-level companion (?companion=1) accepts a preloaded window.squareDesktop bridge. The host must expose connect(handler) and dismiss(id). The handler accepts these events with a unique string id per session.

- A wake event such as {type:'wake', id:'a', overlayGranted:true} reveals Echo after the host verifies desktop access and recognizes “Hey Echo”.
- A mood event such as {type:'mood', id:'a', mood:'caring'} animates to chill, caring or playful. Repeated readings are ignored. Reduced motion switches immediately.
- An end event such as {type:'end', id:'a'} hides Echo. Closing, pressing Escape or leaving the page requests dismissal from the host. Stale mood events are ignored.

Drag to move, release near an edge to dock, or hold Alt for precise placement. Use Dock for a specific edge or center. Arrow keys move a focused Echo and Shift + arrow docks. Pin locks and saves the relative position locally when storage is available. Unpin clears it. Placement is confined to the host viewport.

The native overlay and listener are future 5.5 work. Only enable listening by opt-in. Require separate camera consent and OS permission before automatic sampling on wake. Show a camera indicator and stop capture after a reading, timeout, revocation or dismissal. Leave Echo usable without a camera. Treat facial cues as guesses. This view does not open either device.

Run node tests/echo_float.cjs for simulated bridge and placement checks. The Playwright smoke test checks fixed placement without a host.

## Echo Boy and Echo Girl

After first Google sign-in, select 1 or 2 in terminal setup. Try preview 1 or preview 2 first. Spoken replies are a separate choice. Older profiles keep the original look and silent replies until changed.

- /echo boy or /echo girl saves a choice for this local profile without rerunning setup.
- /echo open launches the selected avatar. Reopen after switching. The page receives only the variant through ?echo=girl or ?echo=boy. A future desktop host should pass the same parameter alongside companion=1.
- /voice preview plays a sample. /voice on and /voice off control automatic AI reply playback. Local Windows SAPI prefers installed male or female voices, falling back to the default with different pitches and rates. Playback is synchronous and limited to 600 characters. Other platforms retain text.
- Girl adds a ribbon, lashes, blush and signature expressions. Both keep the same mood detection, routine and full expression picker.
