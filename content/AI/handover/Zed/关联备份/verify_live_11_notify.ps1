$ErrorActionPreference = 'Continue'
$dir = 'C:\Users\Admin\AppData\Local\Temp\zed_assoc_test'
Add-Type -Namespace Win32 -Name Notify2 -MemberDefinition @'
[System.Runtime.InteropServices.DllImport("shell32.dll")]
public static extern void SHChangeNotify(uint wEventId, uint uFlags, System.IntPtr dwItem1, System.IntPtr dwItem2);
'@
$run = @(Get-Process -Name Zed -ErrorAction SilentlyContinue | ForEach-Object { $_.Id })
if ($run.Count -gt 0) { Write-Output ('ABORT zed running ' + ($run -join ',')); exit 0 }

[Win32.Notify2]::SHChangeNotify(0x08000000, 0, [IntPtr]::Zero, [IntPtr]::Zero)
Write-Output 'NOTIFY_SHCNF_IDLIST_SENT'
[Win32.Notify2]::SHChangeNotify(0x08000000, 0x00001000, [IntPtr]::Zero, [IntPtr]::Zero)
Write-Output 'NOTIFY_SHCNF_FLUSH_SENT'
Start-Sleep -Seconds 3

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
foreach ($x in @('.cfg', '.toml', '.go')) {
  if (-not (Test-Path -LiteralPath (Join-Path $dir ('probe' + $x)))) { Set-Content -LiteralPath (Join-Path $dir ('probe' + $x)) -Value 'zed assoc retry' -Encoding ASCII }
  Test1 ('probe' + $x)
}
Set-Content -LiteralPath (Join-Path $dir 'probe.newext') -Value 'brand new extension' -Encoding ASCII
New-Item -Path 'HKCU:\Software\Classes\.newext' -Force | Out-Null
Set-ItemProperty -LiteralPath 'HKCU:\Software\Classes\.newext' -Name '(default)' -Value 'Zed.conf'
Test1 'probe.newext'
