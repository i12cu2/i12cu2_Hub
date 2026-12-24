$ErrorActionPreference = 'SilentlyContinue'
$bk = 'C:\Users\Admin\AppData\Local\Temp\zed_assoc_backup_20261224'
New-Item -ItemType Directory -Path $bk -Force | Out-Null
$log = New-Object System.Collections.ArrayList
function Say($s) { [void]$log.Add($s); }

Say '=== STEP 1 full snapshots (disaster recovery) ==='
$s1 = Start-Process -FilePath 'reg.exe' -ArgumentList @('export','HKCU\Software\Classes',"$bk\HKCU_Software_Classes.reg",'/y') -Wait -PassThru -NoNewWindow
Say ('export HKCU\Software\Classes exit=' + $s1.ExitCode)
$s2 = Start-Process -FilePath 'reg.exe' -ArgumentList @('export','HKCU\Software\Microsoft\Windows\CurrentVersion\Explorer\FileExts',"$bk\HKCU_FileExts.reg",'/y') -Wait -PassThru -NoNewWindow
Say ('export HKCU FileExts exit=' + $s2.ExitCode)
Get-ChildItem $bk -Filter *.reg | ForEach-Object { Say ('BACKUP_FILE ' + $_.Name + ' bytes=' + $_.Length) }

Say '=== STEP 2 build target list ==='
$feRoot = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Explorer\FileExts'
$ucMap = @{}
foreach ($e in @(Get-ChildItem $feRoot)) {
  $u = (Get-ItemProperty (Join-Path $e.PSPath 'UserChoice') -ErrorAction SilentlyContinue).ProgId
  if ($u) { $ucMap[$e.PSChildName.ToLower()] = [string]$u }
}
$zeedCmd = (Get-ItemProperty 'HKCU:\Software\Classes\Zed.txt\shell\open\command' -ErrorAction SilentlyContinue).'(default)'
$zeedIcon = (Get-ItemProperty 'HKCU:\Software\Classes\Zed.txt\DefaultIcon' -ErrorAction SilentlyContinue).'(default)'
Say ('TEMPLATE_CMD=' + $zeedCmd)
$progids = @(Get-ChildItem 'HKCU:\Software\Classes' | Where-Object { $_.PSChildName -like 'Zed.*' } | ForEach-Object { $_.PSChildName })
$txtfam = @('txtfile','txtfilelegacy')
$targets = New-Object System.Collections.ArrayList
$skipped = New-Object System.Collections.ArrayList
foreach ($p in $progids) {
  $x = ('.' + $p.Substring(4)).ToLower()
  $cmd = (Get-ItemProperty ("HKCU:\Software\Classes\$p\shell\open\command") -ErrorAction SilentlyContinue).'(default)'
  if (-not $cmd) { [void]$skipped.Add($x + ' REASON=progid-has-no-open-command'); continue }
  if ($ucMap.ContainsKey($x)) { [void]$skipped.Add($x + ' REASON=userchoice-exists(' + $ucMap[$x] + ')'); continue }
  $lm = (Get-ItemProperty ("HKLM:\SOFTWARE\Classes\" + $x) -ErrorAction SilentlyContinue).'(default)'
  $cu = (Get-ItemProperty ("HKCU:\Software\Classes\" + $x) -ErrorAction SilentlyContinue).'(default)'
  $cuExists = Test-Path -LiteralPath ("HKCU:\Software\Classes\" + $x)
  if ($lm -and -not ($txtfam -contains $lm)) { [void]$skipped.Add($x + ' REASON=hklm-owned-by(' + $lm + ')'); continue }
  if ($cu -and $cu -notlike 'Zed*') { [void]$skipped.Add($x + ' REASON=hkcu-classes-occupied-by(' + $cu + ')'); continue }
  [void]$targets.Add([pscustomobject]@{ Ext = $x; ProgId = $p; KeyExists = $cuExists; PrevValue = [string]$cu })
}
# extra text types not registered by Zed itself
foreach ($x in @('.conf','.gitmodules','.dic','.exc')) {
  $p = 'Zed' + $x
  if (-not (Test-Path -LiteralPath ("HKCU:\Software\Classes\" + $p))) {
    New-Item -Path ("HKCU:\Software\Classes\" + $p) -Force | Out-Null
    New-Item -Path ("HKCU:\Software\Classes\$p\shell\open\command") -Force | Out-Null
    Set-ItemProperty -Path ("HKCU:\Software\Classes\$p\shell\open\command") -Name '(default)' -Value $zeedCmd
    New-Item -Path ("HKCU:\Software\Classes\$p\DefaultIcon") -Force | Out-Null
    Set-ItemProperty -Path ("HKCU:\Software\Classes\$p\DefaultIcon") -Name '(default)' -Value $zeedIcon
    Say ("CREATED_PROGID " + $p)
  }
  if (-not $ucMap.ContainsKey($x)) {
    [void]$targets.Add([pscustomobject]@{ Ext = $x; ProgId = $p; KeyExists = (Test-Path -LiteralPath ("HKCU:\Software\Classes\" + $x)); PrevValue = [string]((Get-ItemProperty ("HKCU:\Software\Classes\" + $x) -ErrorAction SilentlyContinue).'(default)') })
  } else { Say ("SKIP-EXTRA " + $x + " userchoice exists") }
}
Say ('TARGET_COUNT=' + $targets.Count)
Say ('SKIPPED_COUNT=' + $skipped.Count)
foreach ($s in $skipped) { Say ('SKIPPED ' + $s) }

Say '=== STEP 3 surgical undo file ==='
$undo = New-Object System.Collections.ArrayList
[void]$undo.Add('Windows Registry Editor Version 5.00')
[void]$undo.Add('')
foreach ($t in $targets) {
  if ($t.KeyExists) {
    # key already existed: restore only the default value, never delete (subkeys must survive)
    [void]$undo.Add('[HKEY_CURRENT_USER\Software\Classes\' + $t.Ext + ']')
    [void]$undo.Add('@="' + ($t.PrevValue -replace '\\','\\\\') + '"')
  } else {
    # key was created by us: undo = remove it
    [void]$undo.Add('[-HKEY_CURRENT_USER\Software\Classes\' + $t.Ext + ']')
  }
  [void]$undo.Add('')
}
$undoFile = Join-Path $bk 'undo_groupA.reg'
Set-Content -LiteralPath $undoFile -Value $undo -Encoding ASCII
Say ('WROTE_UNDO ' + $undoFile)

Say '=== STEP 4 apply ==='
$ok = 0
foreach ($t in $targets) {
  $k = "HKCU:\Software\Classes\" + $t.Ext
  if (-not (Test-Path -LiteralPath $k)) { New-Item -Path $k -Force | Out-Null; Say ('MKKEY ' + $t.Ext) }
  Set-ItemProperty -LiteralPath $k -Name '(default)' -Value $t.ProgId
  $now = (Get-ItemProperty -LiteralPath $k).'(default)'
  if ($now -eq $t.ProgId) { $ok = $ok + 1 } else { Say ('VERIFY-FAIL ' + $t.Ext + ' read=' + $now) }
}
Say ('APPLIED_OK=' + $ok + ' / ' + $targets.Count)

Say '=== STEP 5 refresh shell ==='
$r = Start-Process -FilePath 'ie4uinit.exe' -ArgumentList '-show' -Wait -PassThru -NoNewWindow
Say ('ie4uinit exit=' + $r.ExitCode)

Say '=== STEP 6 final map of touched exts ==='
foreach ($t in $targets) {
  $now = (Get-ItemProperty ("HKCU:\Software\Classes\" + $t.Ext) -ErrorAction SilentlyContinue).'(default)'
  Say ('NOW ' + $t.Ext + ' -> ' + $now)
}
$targets | Select-Object Ext, ProgId, KeyExists, PrevValue | Export-Csv -LiteralPath (Join-Path $bk 'targets_manifest.csv') -NoTypeInformation -Encoding UTF8
$log | Set-Content -LiteralPath (Join-Path $bk 'apply_log.txt') -Encoding UTF8
Write-Output ('DONE targets=' + $targets.Count + ' ok=' + $ok + ' skipped=' + $skipped.Count)
Write-Output ('LOG=' + (Join-Path $bk 'apply_log.txt'))
