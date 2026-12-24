# DSH always-on-top dictation overlay.
#
# A borderless WinForms window pinned above every other application. It shows a
# scrolling transcript: finalized phrases stay visible, the phrase still being
# recognized refreshes at the bottom, and older lines scroll up once the window
# is full.
#
# Content arrives through a small JSON file that the Host rewrites, because
# PowerShell blocks on synchronous stdin and a blocked read would freeze the
# window's message pump.
#
# Protocol: the Host writes <state.json> atomically (write temp + rename).
# Shape: {
#   "visible": true,
#   "state": "...",            // title line
#   "text": "...",             // current partial phrase (kept for compatibility)
#   "tone": "info|ok|error",   // accent color
#   "lines": ["...", "..."]    // full display transcript, oldest first
# }
#
# Lifecycle: the Host starts this process with the overlay's placement in the
# environment and kills it on plugin disposal, so no window outlives DSH.

$ErrorActionPreference = 'Stop'

Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing

Add-Type -Namespace DshOverlay -Name Native -MemberDefinition @'
[DllImport("user32.dll")] public static extern bool SetWindowPos(IntPtr hWnd, IntPtr hWndInsertAfter, int X, int Y, int cx, int cy, uint uFlags);
[DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr hWnd, int nCmdShow);
[DllImport("user32.dll")] public static extern int GetWindowLong(IntPtr hWnd, int nIndex);
[DllImport("user32.dll")] public static extern int SetWindowLong(IntPtr hWnd, int nIndex, int dwNewLong);
'@

$HWND_TOPMOST = [IntPtr](-1)
$SWP_NOMOVE = 0x0002
$SWP_NOSIZE = 0x0001
$SWP_NOACTIVATE = 0x0010
$SW_SHOWNOACTIVATE = 4

# The Host writes BOM-prefixed UTF-8. Windows PowerShell 5.1 decodes a BOM-less
# file as ANSI, which turns Chinese into question marks, so read through an
# explicit UTF-8 reader and strip the BOM before parsing.
$utf8 = New-Object System.Text.UTF8Encoding($false)

$statePath = $env:DSH_OVERLAY_STATE
if (-not $statePath) { exit 1 }

$position = if ($env:DSH_OVERLAY_POSITION) { $env:DSH_OVERLAY_POSITION } else { 'bottom-right' }
$margin = if ($env:DSH_OVERLAY_MARGIN) { [int]$env:DSH_OVERLAY_MARGIN } else { 24 }

$face = [System.Drawing.Color]::FromArgb(24, 24, 27)
$ink = [System.Drawing.Color]::FromArgb(238, 240, 244)

$form = New-Object System.Windows.Forms.Form
$form.FormBorderStyle = 'None'
$form.StartPosition = 'Manual'
$form.TopMost = $true
$form.ShowInTaskbar = $false
$form.BackColor = $face
$form.Opacity = 0.95
$form.Width = 560
$form.Height = 200

$title = New-Object System.Windows.Forms.Label
$title.Text = 'DSH 语音输入'
$title.ForeColor = [System.Drawing.Color]::FromArgb(138, 146, 163)
$title.Font = New-Object System.Drawing.Font('Microsoft YaHei', 9)
$title.AutoSize = $false
$title.Left = 16
$title.Top = 8
$title.Width = 528
$title.Height = 18
$form.Controls.Add($title)

# A read-only multiline TextBox. ScrollBars is None on purpose: a native
# scrollbar renders as a bright light track against this dark card and looks
# out of place. ScrollToCaret still scrolls the view programmatically without
# one, so the newest line stays visible while no bar is drawn.
$box = New-Object System.Windows.Forms.TextBox
$box.Multiline = $true
$box.ReadOnly = $true
$box.BorderStyle = 'None'
$box.ScrollBars = 'None'
$box.WordWrap = $true
$box.BackColor = $face
$box.ForeColor = $ink
$box.Font = New-Object System.Drawing.Font('Microsoft YaHei', 11)
$box.Left = 14
$box.Top = 30
$box.Width = 532
$box.Height = 160
$box.TabStop = $false
$form.Controls.Add($box)

# Corner anchoring keeps the window on-screen across resolution changes.
$area = [System.Windows.Forms.Screen]::PrimaryScreen.WorkingArea
switch ($position) {
  'bottom-left' { $form.Left = $area.Left + $margin;  $form.Top = $area.Bottom - $form.Height - $margin }
  'top-right'   { $form.Left = $area.Right - $form.Width - $margin; $form.Top = $area.Top + $margin }
  'top-left'    { $form.Left = $area.Left + $margin;  $form.Top = $area.Top + $margin }
  default       { $form.Left = $area.Right - $form.Width - $margin; $form.Top = $area.Bottom - $form.Height - $margin }
}

# The window always exists; visibility is expressed through opacity and an
# off-screen park. Show()/Hide() cycles tear down the native handle and a later
# Show() does not reliably repaint a borderless TopMost form.
$VISIBLE_OPACITY = 0.95
$HIDDEN_COORD = -4000
$SHOWN_LEFT = $form.Left
$SHOWN_TOP = $form.Top

[void]$form.Handle
# Hide from Alt+Tab: add WS_EX_TOOLWINDOW to the extended style. ShowInTaskbar
# alone only removes it from the taskbar; a tool window is also excluded from
# the Alt+Tab switcher. Keep WS_EX_APPWINDOW off so it never reappears there.
$GWL_EXSTYLE = -20
$WS_EX_TOOLWINDOW = 0x00000080
$WS_EX_APPWINDOW = 0x00040000
$exStyle = [DshOverlay.Native]::GetWindowLong($form.Handle, $GWL_EXSTYLE)
$exStyle = ($exStyle -bor $WS_EX_TOOLWINDOW) -band (-bnot $WS_EX_APPWINDOW)
[void][DshOverlay.Native]::SetWindowLong($form.Handle, $GWL_EXSTYLE, $exStyle)
$form.Opacity = 0.0
$form.Left = $HIDDEN_COORD
$form.Top = $HIDDEN_COORD
$form.Show()
[System.Windows.Forms.Application]::DoEvents()

$lastSig = ''
$lastMtime = -1

while ($true) {
  try {
    if (Test-Path -LiteralPath $statePath) {
      $info = Get-Item -LiteralPath $statePath
      $mtime = $info.LastWriteTimeUtc.Ticks
      if ($mtime -ne $lastMtime) {
        $lastMtime = $mtime
        $raw = [System.IO.File]::ReadAllText($statePath, $utf8)
        if ($raw) {
          $s = ($raw -replace '^\uFEFF', '') | ConvertFrom-Json

          # Compose the transcript: finished phrases, then the live one.
          $lines = @()
          if ($s.lines) { foreach ($line in $s.lines) { if ($line -is [string] -and $line.Trim() -ne '') { $lines += $line } } }
          if ($lines.Count -eq 0 -and $s.text) { $lines += [string]$s.text }
          $transcript = if ($lines.Count -gt 0) { $lines -join "`r`n" } else { '' }

          $sig = '{0}|{1}|{2}|{3}' -f $s.visible, $s.state, $transcript, $s.tone
          if ($sig -ne $lastSig) {
            $lastSig = $sig
            if ($s.visible) {
              # Tone colors the title text: the accent bar is gone, so state is
              # carried by a quieter cue than a full-height stripe.
              switch ([string]$s.tone) {
                'error' { $title.ForeColor = [System.Drawing.Color]::FromArgb(240, 110, 115) }
                'ok'    { $title.ForeColor = [System.Drawing.Color]::FromArgb(90, 200, 120) }
                default { $title.ForeColor = [System.Drawing.Color]::FromArgb(138, 146, 163) }
              }
              $title.Text = if ($s.state) { [string]$s.state } else { 'DSH 语音输入' }
              if ($box.Text -ne $transcript) {
                $box.Text = $transcript
                # Keep the newest line in view: the transcript grows upward.
                $box.SelectionStart = $box.TextLength
                $box.SelectionLength = 0
                $box.ScrollToCaret()
              }
              $form.Left = $SHOWN_LEFT
              $form.Top = $SHOWN_TOP
              $form.Opacity = $VISIBLE_OPACITY
              [void][DshOverlay.Native]::ShowWindow($form.Handle, $SW_SHOWNOACTIVATE)
              [void][DshOverlay.Native]::SetWindowPos($form.Handle, $HWND_TOPMOST, 0, 0, 0, 0,
                ($SWP_NOMOVE -bor $SWP_NOSIZE -bor $SWP_NOACTIVATE))
              $form.Refresh()
            } else {
              # Hidden means transparent and parked off-screen; the window lives on.
              $form.Opacity = 0.0
              $form.Left = $HIDDEN_COORD
              $form.Top = $HIDDEN_COORD
            }
          }
        }
      }
    }
  } catch {
    # A half-written state file must never kill the overlay.
  }
  [System.Windows.Forms.Application]::DoEvents()
  Start-Sleep -Milliseconds 60
}
