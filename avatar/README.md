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

## 5.4 Float positioning

Choose Enter SQUARE → Float, or load the companion view directly. Drag Echo with a mouse, pen or touch. A tap still changes the expression. Releasing near an edge docks to it. Hold Alt during release for precise mouse placement. Dock lets you choose an edge or return to center. Arrow keys move a focused Echo by eight pixels and Shift + arrow docks it.

Pin locks movement and saves the relative position in this browser when local storage is available. Unpin unlocks the character and removes the saved position. With storage blocked, the pin lasts in the current page. The full page and embedded companion use separate positions. The controls retain a strip at the top. Echo stays within its page or iframe when the viewport changes. The host controls the iframe itself.

Run `node tests/echo_float.cjs` for offline placement and interaction tests. The Playwright smoke test covers pointer dragging in a browser.
