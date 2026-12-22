$ErrorActionPreference = 'Stop'
try {
  Add-Type -AssemblyName System.Speech
  $installed = [System.Speech.Recognition.SpeechRecognitionEngine]::InstalledRecognizers()
  $voice = $installed | Where-Object { $_.Culture.Name -like 'en-*' } | Select-Object -First 1
  if (-not $voice) { throw 'Install a Windows English speech recognition language first.' }
  $engine = [System.Speech.Recognition.SpeechRecognitionEngine]::new($voice)
  $grammar = New-Object System.Speech.Recognition.GrammarBuilder
  $grammar.Culture = $voice.Culture
  $grammar.Append('hey echo')
  $engine.LoadGrammar(([System.Speech.Recognition.Grammar]::new($grammar)))
  $engine.SetInputToDefaultAudioDevice()
  [Console]::WriteLine('READY')
  while ($true) {
    $result = $engine.Recognize([TimeSpan]::FromSeconds(4))
    if ($result -and $result.Text -ieq 'hey echo' -and $result.Confidence -ge 0.72) {
      [Console]::WriteLine('WAKE')
      break
    }
  }
} catch { [Console]::WriteLine(('ERROR: ' + $_.Exception.Message)); exit 1 }
finally { if ($engine) { $engine.Dispose() } }
