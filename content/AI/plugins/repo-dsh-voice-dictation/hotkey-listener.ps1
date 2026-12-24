# DSH global hotkey listener.
#
# Polls ONE key system-wide and reports press/release as JSON lines on stdout.
# The Host plugin reads them and forwards them to the DSH page.
#
# Why this shape:
#   * GetAsyncKeyState is a system-wide query, so it works while DSH is in the
#     background, minimized, or unfocused.
#   * A hotkey needs the *held* state; RegisterHotKey is event-based and only
#     reports the press, so polling is the correct primitive here.
#   * Right Ctrl (VK_RCONTROL = 0xA3) is distinct from left Ctrl (0xA2), so
#     ordinary shortcuts never start dictation.
#   * This script reads no stdin: PowerShell blocks on synchronous stdin, which
#     would freeze the poll loop. The overlay lives in a separate process.
#
# stdout protocol, one JSON object per line:
#   {"kind":"ready"}
#   {"kind":"down","time":<ms>}
#   {"kind":"up","time":<ms>,"heldMs":<ms>}

$ErrorActionPreference = 'Stop'

# Only one listener may run, or every keystroke would be reported twice.
$mutexName = 'Global\DSH_HotkeyDictation_Listener'
$hasMutex = $false
try {
  $mutex = New-Object System.Threading.Mutex($false, $mutexName)
  $hasMutex = $mutex.WaitOne(0)
  if (-not $hasMutex) { exit 0 }
} catch { }

Add-Type -Namespace DshHotkey -Name Native -MemberDefinition @'
[DllImport("user32.dll")] public static extern short GetAsyncKeyState(int vKey);
'@

# The trigger is `main key held AND (no modifier required OR one of the listed
# modifiers held)`. `$MODS` empty means a bare single key, as before.
$VK = 0xA3            # VK_RCONTROL
$script:MODS = @()
# Escape is watched here, not in the page: while DSH is in the background the
# page receives no key events at all, so cancelling a dictation has to be
# detected at the system level too.
$VK_ESCAPE = 0x1B
try {
  $raw = [Environment]::GetEnvironmentVariable('DSH_HOTKEY_VK')
  if ($raw) { $VK = [int]$raw }
} catch { }
try {
  $rawMods = [Environment]::GetEnvironmentVariable('DSH_HOTKEY_MODS')
  if ($rawMods) {
    $script:MODS = @($rawMods.Split(',') | Where-Object { $_ -ne '' } | ForEach-Object { [int]$_ })
  }
} catch { }

# The page can change the hotkey without restarting this process: it rewrites a
# small file, and the poll loop picks the new code up on its next tick. Reading
# the environment once would otherwise force a full plugin reload per change.
$hotkeyFile = $env:DSH_HOTKEY_FILE
$hotkeyMtime = -1

function Read-HotkeyOverride {
  if (-not $hotkeyFile) { return }
  try {
    if (-not (Test-Path -LiteralPath $hotkeyFile)) { return }
    $info = Get-Item -LiteralPath $hotkeyFile
    $mtime = $info.LastWriteTimeUtc.Ticks
    if ($mtime -eq $script:hotkeyMtime) { return }
    $script:hotkeyMtime = $mtime
    $text = [System.IO.File]::ReadAllText($hotkeyFile, (New-Object System.Text.UTF8Encoding($false)))
    $parsed = ($text -replace '^\uFEFF', '') | ConvertFrom-Json
    if ($parsed.vk -is [int] -or $parsed.vk -is [long]) {
      $next = [int]$parsed.vk
      $nextMods = @()
      if ($parsed.mods) {
        foreach ($m in $parsed.mods) {
          if (($m -is [int]) -or ($m -is [long])) { $nextMods += [int]$m }
        }
      }
      $modsChanged = (($nextMods -join ',') -ne ($script:MODS -join ','))
      if ($next -gt 0 -and (($next -ne $script:VK) -or $modsChanged)) {
        $script:VK = $next
        $script:MODS = $nextMods
        # A binding change invalidates the held state of the previous one.
        $script:wasDown = $false
        $script:wasEsc = $false
      }
    }
  } catch {
    # A half-written file must not kill the listener.
  }
}

function Write-Event([string]$kind, [long]$heldMs) {
  $payload = @{ kind = $kind; time = [DateTimeOffset]::UtcNow.ToUnixTimeMilliseconds() }
  if ($heldMs -gt 0) { $payload.heldMs = $heldMs }
  $json = $payload | ConvertTo-Json -Compress
  [Console]::Out.WriteLine($json)
  [Console]::Out.Flush()
}

Write-Event 'ready' 0

$wasDown = $false
$downAt = 0L
$wasEsc = $false

while ($true) {
  Read-HotkeyOverride
  $state = [DshHotkey.Native]::GetAsyncKeyState($VK)
  # 0x8000 is set while the key is held.
  $mainDown = (($state -band 0x8000) -ne 0)
  # A combo only fires while one of its modifiers is held; a bare key has none.
  $modDown = $true
  if ($script:MODS.Count -gt 0) {
    $modDown = $false
    foreach ($m in $script:MODS) {
      if (([DshHotkey.Native]::GetAsyncKeyState($m) -band 0x8000) -ne 0) {
        $modDown = $true
        break
      }
    }
  }
  $isDown = ($mainDown -and $modDown)

  if ($isDown -and -not $wasDown) {
    $wasDown = $true
    $downAt = [DateTimeOffset]::UtcNow.ToUnixTimeMilliseconds()
    Write-Event 'down' 0
  } elseif (-not $isDown -and $wasDown) {
    $wasDown = $false
    $held = [DateTimeOffset]::UtcNow.ToUnixTimeMilliseconds() - $downAt
    Write-Event 'up' $held
  }

  # Escape only matters while the dictation key is held; report the edge once so
  # the page can mark the current dictation as cancelled.
  if ($wasDown) {
    $escState = [DshHotkey.Native]::GetAsyncKeyState($VK_ESCAPE)
    $escDown = (($escState -band 0x8000) -ne 0)
    if ($escDown -and -not $wasEsc) { Write-Event 'cancel' 0 }
    $wasEsc = $escDown
  } else {
    $wasEsc = $false
  }

  Start-Sleep -Milliseconds 20
}
