$ErrorActionPreference = 'Continue'
$bk = 'C:\Users\Admin\AppData\Local\Temp\zed_assoc_backup_20261224'
$feRoot = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Explorer\FileExts'
$rep = New-Object System.Collections.ArrayList
function Say($s) { [void]$rep.Add($s) }

$zedExe = (Get-ItemProperty 'HKCU:\Software\Classes\Zed.txt\shell\open\command' -ErrorAction SilentlyContinue).'(default)'
$zedCmd = ($zedExe -replace '"%1"','').Trim()
$zedIcon = (Get-ItemProperty 'HKCU:\Software\Classes\Zed.txt\DefaultIcon' -ErrorAction SilentlyContinue).'(default)'
Say ('ZED_CMD=' + $zedCmd)
Say ('ZED_ICON=' + $zedIcon)

Write-Output '=== STEP 1 backup FileExts keys we are about to modify (fresh) ==='
$per2 = Join-Path $bk 'HKCU_FileExts_before_openwith_add'
New-Item -ItemType Directory -Path $per2 -Force | Out-Null
$man = Import-Csv -LiteralPath (Join-Path $bk 'targets_manifest.csv')
$exts = @($man | ForEach-Object { $_.Ext })
Say ('TARGET_EXT_FROM_MANIFEST=' + $exts.Count)
$expFail = 0
foreach ($x in $exts) {
  $k = Join-Path $feRoot $x
  if (Test-Path -LiteralPath $k) {
    $safe = $x -replace '[^A-Za-z0-9]', '_'
    Start-Process -FilePath 'reg.exe' -ArgumentList @('export', ('HKCU\Software\Microsoft\Windows\CurrentVersion\Explorer\FileExts\' + $x), (Join-Path $per2 ($safe + '.reg')), '/y') -Wait -NoNewWindow
    if (-not (Test-Path -LiteralPath (Join-Path $per2 ($safe + '.reg')))) { $expFail = $expFail + 1 }
  }
}
Say ('PERKEY2_FILES=' + @(Get-ChildItem $per2 -Filter *.reg).Count + ' FAIL=' + $expFail)

Write-Output '=== STEP 2 register Applications\Zed.exe so the picker shows Zed by name ==='
$ap = 'HKCU:\Software\Classes\Applications\Zed.exe'
if (-not (Test-Path -LiteralPath $ap)) {
  New-Item -Path $ap -Force | Out-Null
  Say ('CREATED ' + $ap)
}
Set-ItemProperty -LiteralPath $ap -Name 'FriendlyAppName' -Value 'Zed'
New-Item -Path ($ap + '\DefaultIcon') -Force | Out-Null
Set-ItemProperty -LiteralPath ($ap + '\DefaultIcon') -Name '(default)' -Value $zedIcon
New-Item -Path ($ap + '\shell\open\command') -Force | Out-Null
Set-ItemProperty -LiteralPath ($ap + '\shell\open\command') -Name '(default)' -Value $zedExe
Set-ItemProperty -LiteralPath $ap -Name 'SupportedTypes' -Type MultiString -Value $exts
Say ('APPS_REGISTERED supported=' + $exts.Count)

Write-Output '=== STEP 3 add Zed.exe / Zed.<ext> into OpenWith candidates (surgical undo recorded) ==='
$undo = New-Object System.Collections.ArrayList
[void]$undo.Add('Windows Registry Editor Version 5.00')
[void]$undo.Add('')
$touched = 0; $skipped = 0
foreach ($x in $exts) {
  $k = Join-Path $feRoot $x
  if (-not (Test-Path -LiteralPath $k)) { New-Item -Path $k -Force | Out-Null }
  $owlPath = Join-Path $k 'OpenWithList'
  if (-not (Test-Path -LiteralPath $owlPath)) { New-Item -Path $owlPath -Force | Out-Null }
  $owl = Get-ItemProperty -LiteralPath $owlPath
  $names = @($owl.PSObject.Properties | Where-Object { $_.Name -notlike 'PS*' } | ForEach-Object { $_.Name })
  $vals = @($owl.PSObject.Properties | Where-Object { $_.Name -notlike 'PS*' } | ForEach-Object { [string]$_.Value })
  if ($vals -contains 'Zed.exe') { $skipped = $skipped + 1; continue }
  $used = @($names | Where-Object { $_ -match '^[A-Za-z]$' })
  $next = $null
  foreach ($ch in [char[]]'abcdefghijklmnopqrstuvwxyz') { if (-not ($used -contains [string]$ch)) { $next = [string]$ch; break } }
  if (-not $next) { Say ('NO_FREE_LETTER ' + $x); continue }
  $prevMru = [string]$owl.MRUList
  Set-ItemProperty -LiteralPath $owlPath -Name $next -Value 'Zed.exe'
  if ($prevMru) { $newMru = $prevMru + $next } else { $newMru = $next }
  Set-ItemProperty -LiteralPath $owlPath -Name 'MRUList' -Value $newMru
  $opPath = Join-Path $k 'OpenWithProgids'
  if (-not (Test-Path -LiteralPath $opPath)) { New-Item -Path $opPath -Force | Out-Null; [void]$undo.Add('[-HKEY_CURRENT_USER\Software\Microsoft\Windows\CurrentVersion\Explorer\FileExts\' + $x + '\OpenWithProgids]'); [void]$undo.Add('') }
  $cls = (Get-ItemProperty ("HKCU:\Software\Classes\" + $x) -ErrorAction SilentlyContinue).'(default)'
  if (-not $cls) { $cls = 'Zed' + $x }
  $op = Get-ItemProperty -LiteralPath $opPath
  $already = @($op.PSObject.Properties | Where-Object { $_.Name -eq $cls }).Count -gt 0
  if (-not $already) {
    Set-ItemProperty -LiteralPath $opPath -Name $cls -Value ''
    [void]$undo.Add('[HKEY_CURRENT_USER\Software\Microsoft\Windows\CurrentVersion\Explorer\FileExts\' + $x + '\OpenWithProgids]')
    [void]$undo.Add('-' + '"' + $cls + '"=-')
    [void]$undo.Add('')
  }
  [void]$undo.Add('[HKEY_CURRENT_USER\Software\Microsoft\Windows\CurrentVersion\Explorer\FileExts\' + $x + '\OpenWithList]')
  [void]$undo.Add('-' + '"' + $next + '"=-')
  if ($prevMru) { [void]$undo.Add('"MRUList"="' + $prevMru + '"') } else { [void]$undo.Add('-"MRUList"=-') }
  [void]$undo.Add('')
  $touched = $touched + 1
}
Say ('OPENWITH_TOUCHED=' + $touched + ' ALREADY_HAD_ZED=' + $skipped)
[void]$undo.Add('[-HKEY_CURRENT_USER\Software\Classes\Applications\Zed.exe]')
Set-Content -LiteralPath (Join-Path $bk 'undo_openwith_add.reg') -Value $undo -Encoding ASCII
Say ('WROTE ' + (Join-Path $bk 'undo_openwith_add.reg'))

Add-Type -Namespace Win32 -Name Notify3 -MemberDefinition @'
[System.Runtime.InteropServices.DllImport("shell32.dll")]
public static extern void SHChangeNotify(uint wEventId, uint uFlags, System.IntPtr dwItem1, System.IntPtr dwItem2);
'@
[Win32.Notify3]::SHChangeNotify(0x08000000, 0, [IntPtr]::Zero, [IntPtr]::Zero)
Say 'NOTIFY_SENT_IDLIST_0'
$rep | Set-Content -LiteralPath (Join-Path $bk 'openwith_log.txt') -Encoding UTF8
Write-Output '=== verify sample ==='
foreach ($x in @('.cfg','.toml','.go','.editorconfig','.sql','.yaml')) {
  $o = Get-ItemProperty (Join-Path $feRoot ($x + '\OpenWithList')) -ErrorAction SilentlyContinue
  $hasZ = $false
  if ($o) { foreach ($p in $o.PSObject.Properties) { if ([string]$p.Value -eq 'Zed.exe') { $hasZ = $true } } }
  Write-Output ($x + ' openwith_has_zed=' + $hasZ + ' mru=' + [string]$o.MRUList + ' progids=' + ((Get-ItemProperty (Join-Path $feRoot ($x + '\OpenWithProgids')) -ErrorAction SilentlyContinue).PSObject.Properties | Where-Object { $_.Name -like 'Zed*' } | ForEach-Object { $_.Name }) -join '|')
}
Write-Output ('APPS_FRIENDLY=' + (Get-ItemProperty -LiteralPath $ap).'FriendlyAppName')
Write-Output ('APPS_SUPPORTED_COUNT=' + @((Get-ItemProperty -LiteralPath $ap).'SupportedTypes').Count)
Write-Output 'DONE'
