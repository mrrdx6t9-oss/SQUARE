"""Local speech for SQUARE. No text is sent to a voice service."""
import subprocess
import sys

# Static script. Only the two preset identifiers can enter the command line.
# User text arrives on stdin and is escaped before SAPI parses its pitch tags.
_SCRIPT = r"""
$ErrorActionPreference = 'Stop'
$reader = [System.IO.StreamReader]::new([Console]::OpenStandardInput(), [Text.Encoding]::UTF8)
$text = [Security.SecurityElement]::Escape($reader.ReadToEnd())
$speaker = New-Object -ComObject SAPI.SpVoice
$voices = $speaker.GetVoices('Gender=GENDER')
if ($voices.Count -gt 0) { $speaker.Voice = $voices.Item(0) }
$speaker.Rate = SPEED
[void]$speaker.Speak(('<pitch absmiddle="PITCH">' + $text + '</pitch>'), 8)
"""


def settings(profile):
    value = (profile or {}).get("settings")
    return value if isinstance(value, dict) else {}


def variant(profile):
    return "girl" if settings(profile).get("echo") == "girl" else "boy"


def speak(style, text):
    if sys.platform != "win32":
        print("Voice playback requires Windows speech. Text is still available.")
        return
    gender, pitch, speed = ("Female", "3", "1") if style == "girl" else ("Male", "-2", "0")
    script = _SCRIPT.replace("GENDER", gender).replace("PITCH", pitch).replace("SPEED", speed)
    try:
        subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", script],
                       input=str(text)[:600].encode("utf-8", "replace"), check=True,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=60)
    except (OSError, subprocess.SubprocessError):
        print("Echo couldn't play this reply. Check Windows speech settings.")


def preview(style):
    speak(style, "Hey, I'm Echo! Ready for our next adventure?")


def choose(profile):
    default = variant(profile)
    print("Choose your Echo. 1 · Echo Boy    2 · Echo Girl")
    while True:
        pick = input(f"Enter 1 or 2, or try 'preview 1' or 'preview 2' [{default}]: ").strip().lower()
        if not pick:
            return default
        if pick in ("1", "boy", "2", "girl"):
            return "girl" if pick in ("2", "girl") else "boy"
        if pick in ("preview 1", "preview 2"):
            preview("girl" if pick.endswith("2") else "boy")
        else:
            print("Pick 1 or 2. You can switch later with /echo.")
