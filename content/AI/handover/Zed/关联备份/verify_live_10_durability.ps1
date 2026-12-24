$ErrorActionPreference = 'Continue'
$dir = 'C:\Users\Admin\AppData\Local\Temp\zed_assoc_test'
$feRoot = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Explorer\FileExts'
$run = @(Get-Process -Name Zed -ErrorAction SilentlyContinue | ForEach-Object { $_.Id })
if ($run.Count -gt 0) { Write-Output ('ABORT zed running ' + ($run -join ',')); exit 0 }

function Test1($file) {
  $b = @{}
  Get-Process | Where-Object { $_.ProcessName -notin @('conhost','git','reg','tasklist','grep','bash','pwsh') } | ForEach-Object { $b[[string]$_.Id] = $_.ProcessName }
  try { Invoke-Item -LiteralPath (Join-Path $dir $file) -ErrorAction Stop } catch { Write-Output ('INVOKE_FAIL ' + $file + ' ' + $_.Exception.Message) }
  Start-Sleep -Seconds 7
  $new = @(Get-Process | Where-Object { -not $b.ContainsKey([string]$_.Id) -and $_.ProcessName -notin @('conhost','git','reg','tasklist','grep','bash','pwsh') })
  $n = ($new | ForEach-Object { $_.ProcessName }) -join ','
  Write-Output ('TEST ' + $file + ' new=[' + $n + ']')
  foreach ($p in $new) { Stop-Process -Id $p.Id -Force -ErrorAction SilentlyContinue }
  Start-Sleep -Seconds 2
}

New-Item -Path 'HKCU:\Software\Classes\.cnf' -Force | Out-Null
Set-ItemProperty -LiteralPath 'HKCU:\Software\Classes\.cnf' -Name '(default)' -Value 'Zed.conf'
Set-Content -LiteralPath (Join-Path $dir 'probe2.cnf') -Value 'second try' -Encoding ASCII
Write-Output ('.cnf fileexts_exists_now=' + (Test-Path -LiteralPath (Join-Path $feRoot '.cnf')))
Write-Output ('.cnf classes=' + (Get-ItemProperty -LiteralPath 'HKCU:\Software\Classes\.cnf' -ErrorAction SilentlyContinue).'(default)')
Write-Output ('.cnf userchoice=' + (Get-ItemProperty (Join-Path $feRoot '.cnf\UserChoice') -ErrorAction SilentlyContinue).ProgId)
Test1 'probe.cnf'
Write-Output ('after_2nd .cnf fileexts_exists=' + (Test-Path -LiteralPath (Join-Path $feRoot '.cnf')))
Test1 'probe2.cnf'
Write-Output ('after_3rd .cnf fileexts_exists=' + (Test-Path -LiteralPath (Join-Path $feRoot '.cnf')))
Write-Output ('.conf fileexts_exists=' + (Test-Path -LiteralPath (Join-Path $feRoot '.conf')))
Test1 'probe.conf'
Write-Output ('after .conf fileexts_exists=' + (Test-Path -LiteralPath (Join-Path $feRoot '.conf')))
