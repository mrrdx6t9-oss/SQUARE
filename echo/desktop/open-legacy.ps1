param(
  [Parameter(Mandatory=$true)][string]$ProjectRoot,
  [Parameter(Mandatory=$true)][string]$PythonExe,
  [switch]$VaultLogin,
  [switch]$VaultSetup,
  [switch]$VaultSecurity,
  [switch]$VaultMemory,
  [switch]$VaultRecovery,
  [switch]$UseLauncher
)
$ErrorActionPreference = 'Stop'
if (!(Test-Path -LiteralPath (Join-Path $ProjectRoot 'brain\chat.py') -PathType Leaf)) { exit 1 }
# Arguments are fixed, with the selected trusted project as the working directory.
$Arguments = @('brain/chat.py')
if ($UseLauncher) { $Arguments = @('-3', 'brain/chat.py') }
$Actions = @($VaultLogin, $VaultSetup, $VaultSecurity, $VaultMemory, $VaultRecovery)
if (@($Actions | Where-Object { $_.IsPresent }).Count -gt 1) { exit 1 }
if ($VaultRecovery) { $Arguments += '--vault-recovery' }
if ($VaultMemory) { $Arguments += '--vault-memory' }
if ($VaultSecurity) { $Arguments += '--vault-security' }
if ($VaultSetup) { $Arguments += '--vault-setup' }
if ($VaultLogin) { $Arguments += '--vault-login' }
Start-Process -FilePath $PythonExe -ArgumentList $Arguments -WorkingDirectory $ProjectRoot -WindowStyle Normal | Out-Null
exit 0
