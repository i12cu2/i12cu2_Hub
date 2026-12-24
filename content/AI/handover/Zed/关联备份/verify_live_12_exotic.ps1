$ErrorActionPreference = 'Continue'
$dir = 'C:\Users\Admin\AppData\Local\Temp\zed_assoc_test'
$run = @(Get-Process -Name Zed -ErrorAction SilentlyContinue | ForEach-Object { $_.Id })
if ($run.Count -gt 0) { Write-Output ('ABORT zed running ' + ($run -join ',')); exit 0 }
function Test1($file) {
  $b = @{}
  Get-Process | Where-Object { $_.ProcessName -notin @('conhost','git','reg','tasklist','grep','bash','pwsh') } | ForEach-Object { $b[[string]$_.Id] = $_.ProcessName }
  try { Invoke-Item -LiteralPath (Join-Path $dir $file) -ErrorAction Stop } catch { Write-Output ('INVOKE_FAIL ' + $file + ' ' + $_.Exception.Message) }
  Start-Sleep -Seconds 7
  $new = @(Get-Process | Where-Object { -not $b.ContainsKey([string]$_.Id) -and $_.ProcessName -notin @('conhost','git','reg','tasklist','grep','bash','pwsh') })
  Write-Output ('TEST ' + $file + ' new=[' + (($new | ForEach-Object { $_.ProcessName }) -join ',') + ']')
  foreach ($p in $new) { Stop-Process -Id $p.Id -Force -ErrorAction SilentlyContinue }
  Start-Sleep -Seconds 2
}
$feRoot = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Explorer\FileExts'
foreach ($x in @('.eyaml', '.fsscript', '.mkdn', '.wxi')) {
  $cls = (Get-ItemProperty -LiteralPath ("HKCU:\Software\Classes\" + $x) -ErrorAction SilentlyContinue).'(default)'
  $fex = Test-Path -LiteralPath (Join-Path $feRoot $x)
  Write-Output ('PRE ' + $x + ' classes=' + $cls + ' fileexts_exists=' + $fex)
  Set-Content -LiteralPath (Join-Path $dir ('probe' + $x)) -Value 'zed assoc exotic probe' -Encoding ASCII
  Test1 ('probe' + $x)
}
Write-Output ('POST .eyaml fileexts_exists=' + (Test-Path -LiteralPath (Join-Path $feRoot '.eyaml')))
