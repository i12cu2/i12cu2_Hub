$ErrorActionPreference = 'Continue'
$bk = 'C:\Users\Admin\AppData\Local\Temp\zed_assoc_backup_20261224'
$per = Join-Path $bk 'HKCU_FileExts_perkey'
$feRoot = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Explorer\FileExts'

Write-Output '=== restore the 3 pilot keys from their per-key backups ==='
foreach ($x in @('.cfg', '.toml', '.go')) {
  $safe = $x -replace '[^A-Za-z0-9]', '_'
  $rf = Join-Path $per ($safe + '.reg')
  if (Test-Path -LiteralPath $rf) {
    Start-Process -FilePath 'reg.exe' -ArgumentList @('import', $rf) -Wait -NoNewWindow
    Write-Output ('RESTORED ' + $x + ' exists=' + (Test-Path -LiteralPath (Join-Path $feRoot $x)))
  } else { Write-Output ('NO_BACKUP ' + $x) }
}

Write-Output '=== census: Zed.exe present in OpenWithList / OpenWithProgids? ==='
$withZed = 0; $without = @()
foreach ($f in @(Get-ChildItem $per -Filter *.reg)) {
  $txt = Get-Content -LiteralPath $f -Raw
  if ($txt -match 'Zed\.exe' -or $txt -match '"Zed\.') { $withZed = $withZed + 1 } else { $without += $f.BaseName }
}
Write-Output ('PERKEY_TOTAL=' + @(Get-ChildItem $per -Filter *.reg).Count)
Write-Output ('PERKEY_WITH_ZED=' + $withZed)
Write-Output ('PERKEY_WITHOUT_ZED=' + $without.Count)
Write-Output ('SAMPLE_WITHOUT=' + (($without | Select-Object -First 20) -join ' '))

Write-Output '=== live OpenWithList zed presence (current registry, not backup) ==='
$cnt = 0; $miss = @()
foreach ($e in @(Get-ChildItem $feRoot)) {
  $x = $e.PSChildName
  $cls = (Get-ItemProperty ("HKCU:\Software\Classes\" + $x) -ErrorAction SilentlyContinue).'(default)'
  if ($cls -notlike 'Zed*') { continue }
  $uc = (Get-ItemProperty (Join-Path $e.PSPath 'UserChoice') -ErrorAction SilentlyContinue).ProgId
  if ($uc) { continue }
  $owl = Get-ItemProperty (Join-Path $e.PSPath 'OpenWithList') -ErrorAction SilentlyContinue
  $has = $false
  if ($owl) { foreach ($pp in $owl.PSObject.Properties) { if ([string]$pp.Value -match 'Zed') { $has = $true } } }
  if ($has) { $cnt = $cnt + 1 } else { $miss += $x }
}
Write-Output ('LIVE_TARGETS_WITH_ZED_in_openwith=' + $cnt)
Write-Output ('LIVE_TARGETS_MISSING_ZED=' + $miss.Count)
Write-Output ('SAMPLE_MISSING=' + (($miss | Select-Object -First 25) -join ' '))
