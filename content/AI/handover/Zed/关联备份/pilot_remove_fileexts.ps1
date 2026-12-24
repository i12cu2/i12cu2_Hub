$ErrorActionPreference = 'Continue'
$bk = 'C:\Users\Admin\AppData\Local\Temp\zed_assoc_backup_20261224'
$per = Join-Path $bk 'HKCU_FileExts_perkey'
New-Item -ItemType Directory -Path $per -Force | Out-Null
$rep = New-Object System.Collections.ArrayList
function Say($s) { [void]$rep.Add($s); Write-Output $s }

Say '=== build list: exts where I set HKCU classes AND FileExts key exists AND no UserChoice ==='
$feRoot = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Explorer\FileExts'
$list = @()
foreach ($e in @(Get-ChildItem $feRoot)) {
  $x = $e.PSChildName
  $uc = (Get-ItemProperty (Join-Path $e.PSPath 'UserChoice') -ErrorAction SilentlyContinue).ProgId
  if ($uc) { continue }
  $cls = (Get-ItemProperty ("HKCU:\Software\Classes\" + $x) -ErrorAction SilentlyContinue).'(default)'
  if ($cls -like 'Zed*') { $list += [pscustomobject]@{ Ext = $x; Cls = $cls } }
}
Say ('BLOCKED_BY_FILEEXTS_COUNT=' + $list.Count)
Say '=== per-key export (surgical restore units) ==='
$fail = 0
foreach ($i in $list) {
  $safe = $i.Ext -replace '[^A-Za-z0-9]', '_'
  $rf = Join-Path $per ($safe + '.reg')
  $r = Start-Process -FilePath 'reg.exe' -ArgumentList @('export', ('HKCU\Software\Microsoft\Windows\CurrentVersion\Explorer\FileExts\' + $i.Ext), $rf, '/y') -Wait -PassThru -NoNewWindow
  if (-not (Test-Path -LiteralPath $rf)) { $fail = $fail + 1; Say ('EXPORT_FAIL ' + $i.Ext) }
}
Say ('EXPORT_FAIL_COUNT=' + $fail)
Say ('PERKEY_FILES=' + (@(Get-ChildItem $per -Filter *.reg).Count))
$list | Select-Object Ext, Cls | Export-Csv -LiteralPath (Join-Path $bk 'blocked_by_fileexts.csv') -NoTypeInformation -Encoding UTF8

Say '=== pilot: 3 extensions ==='
$running = @(Get-Process -Name Zed -ErrorAction SilentlyContinue | ForEach-Object { $_.Id })
if ($running.Count -gt 0) { Say 'ABORT_PILOT: Zed already running, will not touch user instance'; $rep | Set-Content -LiteralPath (Join-Path $bk 'pilot_log.txt') -Encoding UTF8; exit 0 }

$pilot = @('.cfg', '.toml', '.go')
foreach ($x in $pilot) {
  $safe = $x -replace '[^A-Za-z0-9]', '_'
  $rf = Join-Path $per ($safe + '.reg')
  if (-not (Test-Path -LiteralPath $rf)) { Say ('PILOT_SKIP_NO_BACKUP ' + $x); continue }
  Remove-Item -LiteralPath ("HKCU:\Software\Microsoft\Windows\CurrentVersion\Explorer\FileExts\" + $x) -Recurse -Force -ErrorAction SilentlyContinue
  $gone = -not (Test-Path -LiteralPath ("HKCU:\Software\Microsoft\Windows\CurrentVersion\Explorer\FileExts\" + $x))
  Say ('PILOT_REMOVED ' + $x + ' fileexts_key_gone=' + $gone + ' backup=' + $rf)
}
Say '=== launch test after pilot removal ==='
$dir = 'C:\Users\Admin\AppData\Local\Temp\zed_assoc_test'
foreach ($x in $pilot) {
  $f = Join-Path $dir ('probe' + $x)
  if (-not (Test-Path -LiteralPath $f)) { Set-Content -LiteralPath $f -Value 'zed assoc pilot' -Encoding ASCII }
  $b = @{}; Get-Process | ForEach-Object { $b[[string]$_.Id] = $_.ProcessName }
  try { Invoke-Item -LiteralPath $f -ErrorAction Stop } catch { Say ('PILOT_INVOKE_FAIL ' + $x + ' ' + $_.Exception.Message) }
  Start-Sleep -Seconds 7
  $new = @(Get-Process | Where-Object { -not $b.ContainsKey([string]$_.Id) })
  $names = ($new | ForEach-Object { $_.ProcessName }) -join ','
  Say ('PILOT_RESULT ' + $x + ' newprocs=[' + $names + ']')
  foreach ($p in $new) { if ($p.ProcessName -eq 'Zed' -or $p.ProcessName -eq 'OpenWith') { Stop-Process -Id $p.Id -Force -ErrorAction SilentlyContinue } }
  Start-Sleep -Seconds 3
}
Say '=== pilot test files left on disk; no FileExts key recreated unless OpenWith ran ==='
foreach ($x in $pilot) {
  Say ('AFTER_' + $x + ' fileexts_exists=' + (Test-Path -LiteralPath ("HKCU:\Software\Microsoft\Windows\CurrentVersion\Explorer\FileExts\" + $x)))
}
$rep | Set-Content -LiteralPath (Join-Path $bk 'pilot_log.txt') -Encoding UTF8
Write-Output ('PILOT_DONE log=' + (Join-Path $bk 'pilot_log.txt'))
