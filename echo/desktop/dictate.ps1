# One local utterance; never write audio files or use a network speech service.
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = New-Object System.Text.UTF8Encoding($false)
$engine = $null
try {
  Add-Type -AssemblyName System.Speech
  $recognizers = [System.Speech.Recognition.SpeechRecognitionEngine]::InstalledRecognizers()
  $voice = $recognizers | Where-Object { $_.Culture.Name -like 'en-*' } | Select-Object -First 1
  if (-not $voice) {
    [Console]::WriteLine('{"status":"language"}')
    exit 0
  }
  $engine = [System.Speech.Recognition.SpeechRecognitionEngine]::new($voice)
  $grammar = New-Object System.Speech.Recognition.DictationGrammar
  $engine.LoadGrammar($grammar)
  $engine.EndSilenceTimeout = [TimeSpan]::FromMilliseconds(700)
  $engine.EndSilenceTimeoutAmbiguous = [TimeSpan]::FromMilliseconds(1000)
  $engine.SetInputToDefaultAudioDevice()
  [Console]::WriteLine('READY')
  $result = $engine.Recognize([TimeSpan]::FromSeconds(7))
  if (-not $result -or [string]::IsNullOrWhiteSpace($result.Text)) {
    [Console]::WriteLine('{"status":"silence"}')
  } elseif ($result.Confidence -lt 0.35) {
    [Console]::WriteLine('{"status":"unclear"}')
  } else {
    $text = $result.Text.Trim()
    if ($text.Length -gt 2000) { $text = $text.Substring(0,2000) }
    $json = @{ status = 'ok'; text = $text } | ConvertTo-Json -Compress
    [Console]::WriteLine($json)
  }
} catch {
  # Never return raw OS or microphone errors.
  [Console]::WriteLine('{"status":"unavailable"}')
} finally {
  if ($engine) { $engine.Dispose() }
}
