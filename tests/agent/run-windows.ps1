# The device check on Windows, for CI: Windows PowerShell 5.1 and PowerShell 7, watching with a
# scheduled task, and the console's command with its hash check. One script, because Windows ends
# the processes a step started when the step ends.
$ErrorActionPreference = 'Stop'
$env:ARMOR_API = 'http://127.0.0.1:3199'
$env:ARMOR_LAN_SELF = '127.0.0.5'
$env:ARMOR_LAN_GATEWAY = '127.0.0.1'

function Must([string]$what) { if ($LASTEXITCODE) { throw "$what (exit $LASTEXITCODE)" } }
function Reports { (Invoke-RestMethod http://127.0.0.1:3199/test/state).reports }

$mock = Start-Process node -ArgumentList 'tests/agent/mock-api.mjs', '3199', 'out' -RedirectStandardOutput mock.log -RedirectStandardError mock.err -PassThru -WindowStyle Hidden
$lan = Start-Process node -ArgumentList 'tests/agent/fake-lan.mjs' -RedirectStandardOutput lan.log -RedirectStandardError lan.err -PassThru -WindowStyle Hidden
$web = Start-Process python -ArgumentList '-m', 'http.server', '8077', '--bind', '127.0.0.1', '--directory', 'agent' -PassThru -WindowStyle Hidden
Start-Sleep 4
Get-Content mock.log, lan.log, lan.err

try {
  Write-Host '=== Windows PowerShell 5.1' -ForegroundColor Cyan
  powershell -NoProfile -ExecutionPolicy Bypass -File agent/armor.ps1 -Code TEST-CODE -Yes; Must 'armor.ps1 on 5.1'
  node tests/agent/check-report.mjs out windows full admin native; Must 'report from 5.1'

  Write-Host '=== PowerShell 7' -ForegroundColor Cyan
  pwsh -NoProfile -ExecutionPolicy Bypass -File agent/armor.ps1 -Code TEST-CODE -Yes; Must 'armor.ps1 on 7'
  node tests/agent/check-report.mjs out windows full admin native; Must 'report from 7'

  Write-Host '=== Watching with a scheduled task, a job from the console, then removed' -ForegroundColor Cyan
  powershell -NoProfile -ExecutionPolicy Bypass -File agent/armor.ps1 -Code TEST-CODE -Yes -Watch; Must 'watch install'
  Get-ScheduledTask -TaskName 'Armor device check' | Format-List TaskName, State, Principal
  $dir = Join-Path $env:ProgramData 'ArmorHelper'
  if (-not (Test-Path (Join-Path $dir 'key'))) { throw 'no key saved' }
  $before = Reports
  Invoke-RestMethod -Method Post http://127.0.0.1:3199/test/queue -ContentType 'application/json' -Body '{}' | Out-Null
  powershell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $dir 'armor.ps1') -Poll
  for ($i = 0; $i -lt 60; $i++) { if ((Reports) -gt $before) { break }; Start-Sleep 2 }
  node tests/agent/check-report.mjs out windows quick admin; Must 'report from the scheduled job'
  powershell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $dir 'armor.ps1') -Uninstall
  if (Get-ScheduledTask -TaskName 'Armor device check' -ErrorAction SilentlyContinue) { throw 'task still there' }
  if (Test-Path $dir) { throw 'folder still there' }
  if ((Invoke-RestMethod http://127.0.0.1:3199/test/state).byes -ne 1) { throw 'no goodbye' }

  Write-Host '=== The command from the console, with its hash check' -ForegroundColor Cyan
  node tests/agent/console-command.mjs ps1 http://127.0.0.1:8077/ | Set-Content cmd.ps1 -Encoding ASCII
  Get-Content cmd.ps1
  powershell -NoProfile -ExecutionPolicy Bypass -File cmd.ps1
  node tests/agent/check-report.mjs out windows full admin native; Must 'report from the console command'
  node tests/agent/console-command.mjs ps1 http://127.0.0.1:8077/ --tamper | Set-Content bad.ps1 -Encoding ASCII
  $out = powershell -NoProfile -ExecutionPolicy Bypass -File bad.ps1 *>&1 | Out-String
  $out
  if ($out -notmatch 'Stopped: this is not the file Armor published') { throw 'a changed file was not stopped' }
  Write-Host 'ALL WINDOWS CHECKS PASSED' -ForegroundColor Green
} finally {
  foreach ($p in $mock, $lan, $web) { try { Stop-Process -Id $p.Id -Force } catch {} }
}
