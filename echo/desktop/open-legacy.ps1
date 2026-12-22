param(
  [Parameter(Mandatory=$true)][string]$ProjectRoot,
  [Parameter(Mandatory=$true)][string]$PythonExe,
  [switch]$VaultLogin,
  [switch]$UseLauncher
)
$ErrorActionPreference = 'Stop'
if (!(Test-Path -LiteralPath (Join-Path $ProjectRoot 'brain\chat.py') -PathType Leaf)) { exit 1 }
# Arguments are fixed, with the selected trusted project as the working directory.
$Arguments = @('brain/chat.py')
if ($UseLauncher) { $Arguments = @('-3', 'brain/chat.py') }
if ($VaultLogin) { $Arguments += '--vault-login' }
Start-Process -FilePath $PythonExe -ArgumentList $Arguments -WorkingDirectory $ProjectRoot -WindowStyle Normal | Out-Null
exit 0
