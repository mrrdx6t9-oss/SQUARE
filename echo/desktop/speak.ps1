param([ValidateSet('boy','girl')][string]$Companion,[ValidateSet('chill','caring','playful')][string]$Mood)
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Speech
$synth = New-Object System.Speech.Synthesis.SpeechSynthesizer
try {
  $wanted = if ($Companion -eq 'girl') { 'Female' } else { 'Male' }
  $voice = $synth.GetInstalledVoices() | Where-Object { $_.Enabled -and $_.VoiceInfo.Gender.ToString() -eq $wanted -and $_.VoiceInfo.Culture.Name -like 'en-*' } | Select-Object -First 1
  if ($voice) { $synth.SelectVoice($voice.VoiceInfo.Name) }
  $synth.Rate = if ($Companion -eq 'girl') { 1 } else { 0 }
  $line = switch ($Mood) {
    'caring' { "Hey. I'm here with you." }
    'playful' { "Hey! Ready for an adventure?" }
    default { "Hey! I'm here." }
  }
  $synth.Speak($line)
} finally { $synth.Dispose() }
