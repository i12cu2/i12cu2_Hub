// Global hotkey dictation bridge.
//
// Runs outside the page so the hotkey works while DSH is in the background:
//   1. a PowerShell listener polls the configured key and prints press/release
//      events on stdout;
//   2. a PowerShell overlay process owns a borderless always-on-top window;
//   3. this module exposes the events to the page over a same-origin route and
//      lets the page push recognized text into that overlay.
//
// Everything lives and dies with the plugin fiber: disposing the plugin kills
// both child processes, so no listener or window outlives DSH.
import { spawn } from 'node:child_process'
import { execFileSync } from 'node:child_process'
import { mkdirSync, readFileSync, renameSync, rmSync, writeFileSync } from 'node:fs'
import { dirname, isAbsolute, join } from 'node:path'
import { fileURLToPath } from 'node:url'

/** Route the page subscribes to for press/release events (Server-Sent Events). */
export const EVENTS_PATH = '/dsh-hotkey/events'
/** Route the page posts recognized text to, for the overlay window. */
export const OVERLAY_PATH = '/dsh-hotkey/overlay'
/** Route the page reads and writes the current hotkey through. */
export const HOTKEY_PATH = '/dsh-hotkey/hotkey'

const HERE = dirname(fileURLToPath(import.meta.url))
const LISTENER_SCRIPT = join(HERE, 'hotkey-listener.ps1')
const OVERLAY_SCRIPT = join(HERE, 'hotkey-overlay.ps1')

/** Right Ctrl by default; configurable because some layouts differ. */
const DEFAULT_VK = 0xA3

/** Resident PowerShell executable. */
function powershellPath() {
  const root = process.env.SystemRoot || 'C:\\Windows'
  return join(root, 'System32', 'WindowsPowerShell', 'v1.0', 'powershell.exe')
}

/**
 * Mount the hotkey bridge.
 * @param ctx - Host context (uses the optional `webServer` service).
 * @param options - key code and overlay placement.
 * @returns disposer killing both child processes and closing every stream.
 */
export function mountHotkeyBridge(ctx, options = {}) {
  const vk = Number.isInteger(options.vk) ? options.vk : DEFAULT_VK
  const hotkeyName = typeof options.hotkeyName === 'string' ? options.hotkeyName : 'right-ctrl'
  const position = typeof options.position === 'string' ? options.position : 'bottom-right'
  const margin = Number.isInteger(options.margin) ? options.margin : 24

  const stateDir = join(ctx.get?.('profileContext')?.profileDir ?? process.cwd(), '.hotkey-overlay')
  try { mkdirSync(stateDir, { recursive: true }) } catch {}
  const statePath = join(stateDir, 'overlay-state.json')
  // The listener polls this file, so a hotkey change applies without restarting
  // any process.
  const hotkeyPath = join(stateDir, 'hotkey.json')

  // The key the user last chose wins over the configured default, so a restart
  // no longer silently resets the hotkey back to right-ctrl.
  let initialVk = vk
  let initialName = hotkeyName
  /** Modifier VKs that must be held with the main key; empty means a bare key. */
  let initialMods = Array.isArray(options.mods) ? options.mods.filter((m) => Number.isInteger(m) && m >= 1 && m <= 255) : []
  try {
    const saved = JSON.parse(readFileSync(hotkeyPath, 'utf8').replace(/^\uFEFF/, ''))
    if (Number.isInteger(saved.vk) && saved.vk >= 1 && saved.vk <= 255) {
      initialVk = saved.vk
      if (typeof saved.name === 'string' && saved.name) initialName = saved.name
      if (Array.isArray(saved.mods)) {
        initialMods = saved.mods.filter((m) => Number.isInteger(m) && m >= 1 && m <= 255)
      }
    }
  } catch {
    // No saved key yet (first run) — keep the configured default.
  }

  /** Current key, kept in memory so the page can read it back. */
  let currentVk = initialVk
  let currentName = initialName
  let currentMods = initialMods

  /** Publish the active key for the listener process. */
  function writeHotkey(vkCode, name, mods = currentMods) {
    currentVk = vkCode
    currentName = name
    currentMods = Array.isArray(mods) ? mods : []
    try {
      const temp = `${hotkeyPath}.tmp`
      writeFileSync(temp, '\uFEFF' + JSON.stringify({ vk: vkCode, name, mods: currentMods }), 'utf8')
      renameSync(temp, hotkeyPath)
      ctx.logger?.info?.(`hotkey: key changed to ${name} (vk=0x${vkCode.toString(16)}, mods=${currentMods.join(',') || 'none'})`)
    } catch (error) {
      ctx.logger?.warn?.(`hotkey: writing the key failed: ${error}`)
    }
  }
  writeHotkey(initialVk, initialName, initialMods)

  /** Subscribers receiving one line of listener output at a time. */
  const clients = new Set()
  /** Last events, replayed to a subscriber so a reload does not miss state. */
  let lastHeld = null

  function broadcast(event) {
    const payload = `data: ${JSON.stringify(event)}\n\n`
    for (const res of clients) {
      try { res.write(payload) } catch { clients.delete(res) }
    }
  }

  // ---- key listener ----
  // A previous instance may still be running after a crash or a reload that did
  // not run its disposer. Kill by command line: taskkill's WINDOWTITLE filter
  // never matches these hidden PowerShell processes (their title is not the
  // script name), which left duplicate overlays fighting over one window.
  for (const scriptName of ['hotkey-listener.ps1', 'hotkey-overlay.ps1']) {
    try {
      const out = execFileSync('powershell', [
        '-NoProfile', '-NonInteractive', '-Command',
        `Get-CimInstance Win32_Process -Filter "Name='powershell.exe'" | ` +
        `Where-Object { $_.CommandLine -like '*${scriptName}*' } | ` +
        `ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }`,
      ], { encoding: 'utf8', windowsHide: true, stdio: ['ignore', 'pipe', 'ignore'] })
      if (out && out.trim()) ctx.logger?.info?.(`hotkey: cleared previous ${scriptName}`)
    } catch {
      // Nothing matched, which is the normal case.
    }
  }

  let listener
  try {
    listener = spawn(powershellPath(), [
      '-NoLogo', '-NoProfile', '-NonInteractive', '-ExecutionPolicy', 'Bypass',
      '-File', LISTENER_SCRIPT,
    ], {
    cwd: HERE,
    env: {
      ...process.env,
      DSH_HOTKEY_VK: String(initialVk),
      DSH_HOTKEY_MODS: (initialMods || []).join(','),
      DSH_HOTKEY_FILE: hotkeyPath,
    },
    stdio: ['ignore', 'pipe', 'pipe'],
    windowsHide: true,
  })
  } catch (error) {
    ctx.logger?.warn?.(`hotkey: listener failed to start: ${error}`)
  }

  let pending = ''
  listener?.stdout?.setEncoding('utf8')
  listener?.stdout?.on('data', (chunk) => {
    pending += chunk
    let cut
    while ((cut = pending.indexOf('\n')) >= 0) {
      const line = pending.slice(0, cut).trim()
      pending = pending.slice(cut + 1)
      if (!line) continue
      let event
      try { event = JSON.parse(line) } catch { continue }
      if (event.kind === 'ready') {
        ctx.logger?.info?.('hotkey: listener ready')
        continue
      }
      if (event.kind === 'down') lastHeld = event
      if (event.kind === 'up') lastHeld = null
      broadcast(event)
    }
  })
  listener?.stderr?.setEncoding('utf8')
  listener?.stderr?.on('data', (text) => {
    const note = String(text).trim()
    if (note) ctx.logger?.warn?.(`hotkey: ${note}`)
  })

  // ---- overlay process ----
  let overlay
  try {
    overlay = spawn(powershellPath(), [
      '-NoLogo', '-NoProfile', '-NonInteractive', '-ExecutionPolicy', 'Bypass',
      // Hide the console window itself; the WinForms window this script opens
      // stays visible because it is a separate top-level window.
      '-WindowStyle', 'Hidden',
      '-File', OVERLAY_SCRIPT,
    ], {
      cwd: HERE,
      env: {
        ...process.env,
        DSH_OVERLAY_STATE: statePath,
        DSH_OVERLAY_POSITION: position,
        DSH_OVERLAY_MARGIN: String(margin),
      },
      stdio: ['ignore', 'ignore', 'pipe'],
      // Leaving windowsHide off is what lets the WinForms window appear: the
      // hidden window style above only suppresses the console.
      windowsHide: false,
    })
  } catch (error) {
    ctx.logger?.warn?.(`hotkey: overlay failed to start: ${error}`)
  }
  overlay?.stderr?.setEncoding('utf8')
  overlay?.stderr?.on('data', (text) => {
    const note = String(text).trim()
    if (note) ctx.logger?.warn?.(`hotkey overlay: ${note}`)
  })

  /** Replace the overlay state atomically so the window never reads a partial file. */
  function writeOverlay(payload) {
    try {
      const temp = `${statePath}.tmp`
      // Write a BOM-prefixed UTF-8 file: the overlay process runs under Windows
      // PowerShell 5.1, which otherwise decodes a BOM-less file as ANSI and
      // turns Chinese text into question marks.
      writeFileSync(temp, '\uFEFF' + JSON.stringify(payload), 'utf8')
      renameSync(temp, statePath)
    } catch (error) {
      ctx.logger?.warn?.(`hotkey: overlay write failed: ${error}`)
    }
  }

  // ---- routes ----
  const disposers = []
  /** Heartbeat: keeps a backgrounded page's stream from being reclaimed. */
  let heartbeat
  // `webServer` is provided by its own fiber, so it may not exist yet at the
  // instant this plugin activates. Reading it once and giving up silently is
  // why the routes vanish after a restart: retry briefly instead.
  const webServer = ctx.get?.('webServer')
  if (webServer === undefined) {
    ctx.logger?.info?.('hotkey: webServer not ready at activation; will retry')
    let attempts = 0
    const retry = () => {
      const found = ctx.get?.('webServer')
      if (found !== undefined) {
        registerRoutes(found)
        ctx.logger?.info?.('hotkey: routes registered after waiting for webServer')
        return
      }
      if (++attempts >= 200) {
        ctx.logger?.warn?.('hotkey: webServer never appeared; hotkey events cannot reach the page')
        return
      }
      const t = setTimeout(retry, 100)
      t.unref?.()
    }
    const t = setTimeout(retry, 100)
    t.unref?.()
  } else {
    registerRoutes(webServer)
  }

  /**
   * Register both routes on one carrier.
   * @param server - the web server service.
   */
  function registerRoutes(server) {
    disposers.push(server.register({
      kind: 'exact',
      path: EVENTS_PATH,
      auth: 'anonymous',
      handler: (req, res) => {
        res.writeHead(200, {
          'Content-Type': 'text/event-stream; charset=utf-8',
          'Cache-Control': 'no-store',
          Connection: 'keep-alive',
          'X-Accel-Buffering': 'no',
        })
        // A comment opens the stream immediately so the browser fires `open`.
        res.write(': connected\n\n')
        clients.add(res)
        // Replay an in-flight press, so a page that reloads mid-dictation
        // still learns the key is currently held.
        if (lastHeld !== null) res.write(`data: ${JSON.stringify(lastHeld)}\n\n`)
        const stop = () => clients.delete(res)
        req.on('close', stop)
        req.on('error', stop)
        // A page in the background may be throttled; a periodic comment keeps
        // the connection provably alive in both directions.
        heartbeat ??= setInterval(() => {
          for (const client of clients) {
            try { client.write(': ping\n\n') } catch { clients.delete(client) }
          }
        }, 15000)
        heartbeat.unref?.()
      },
    }))

    disposers.push(server.register({
      kind: 'exact',
      path: OVERLAY_PATH,
      auth: 'anonymous',
      handler: (req, res) => {
        // The page posts JSON: { visible, state, text, tone, lines } or
        // { visible: false }. `lines` is the transcript the window renders;
        // `text` stays for older payloads.
        let body = ''
        req.setEncoding('utf8')
        req.on('data', (chunk) => { body += chunk })
        req.on('end', () => {
          try {
            const parsed = JSON.parse(body || '{}')
            const lines = Array.isArray(parsed.lines)
              ? parsed.lines.filter((line) => typeof line === 'string' && line.trim() !== '')
              : []
            writeOverlay({
              visible: parsed.visible !== false,
              state: typeof parsed.state === 'string' ? parsed.state : '',
              text: typeof parsed.text === 'string' ? parsed.text : '',
              tone: typeof parsed.tone === 'string' ? parsed.tone : 'info',
              lines,
            })
            res.writeHead(204, { 'Cache-Control': 'no-store' })
            res.end()
          } catch (error) {
            res.writeHead(400, { 'Content-Type': 'text/plain; charset=utf-8' })
            res.end(String(error))
          }
        })
      },
    }))

    // Read or change the hotkey. `GET` reports the active key; `POST` with
    // `{ name, vk }` switches it. No process restarts: the listener polls the
    // file this writes, so a new key applies on its next tick.
    disposers.push(server.register({
      kind: 'exact', path: HOTKEY_PATH, auth: 'anonymous',
      handler: (req, res) => {
        if (req.method === 'GET') {
          res.writeHead(200, {
            'Content-Type': 'application/json; charset=utf-8',
            'Cache-Control': 'no-store',
          })
          res.end(JSON.stringify({ vk: currentVk, name: currentName, mods: currentMods }))
          return
        }
        if (req.method !== 'POST') {
          res.writeHead(405, { Allow: 'GET, POST' })
          res.end()
          return
        }
        let body = ''
        req.setEncoding('utf8')
        req.on('data', (chunk) => { body += chunk })
        req.on('end', () => {
          try {
            const parsed = JSON.parse(body || '{}')
            const next = Number(parsed.vk)
            // 1..255 is the usable Windows virtual-key range.
            if (!Number.isInteger(next) || next < 1 || next > 255) {
              res.writeHead(400, { 'Content-Type': 'text/plain; charset=utf-8' })
              res.end('vk must be an integer between 1 and 255')
              return
            }
            const label = typeof parsed.name === 'string' && parsed.name.trim() !== ''
              ? parsed.name.trim()
              : `VK 0x${next.toString(16)}`
            const mods = Array.isArray(parsed.mods)
              ? parsed.mods.map(Number).filter((m) => Number.isInteger(m) && m >= 1 && m <= 255)
              : []
            writeHotkey(next, label, mods)
            res.writeHead(204, { 'Cache-Control': 'no-store' })
            res.end()
          } catch (error) {
            res.writeHead(400, { 'Content-Type': 'text/plain; charset=utf-8' })
            res.end(String(error))
          }
        })
      },
    }))
  }

  writeOverlay({ visible: false, state: '', text: '', tone: 'info', lines: [] })

  return async () => {
    for (const dispose of disposers.splice(0)) {
      try { dispose() } catch {}
    }
    if (heartbeat !== undefined) { clearInterval(heartbeat); heartbeat = undefined }
    for (const res of clients) { try { res.end() } catch {} }
    clients.clear()
    for (const child of [listener, overlay]) {
      try { child?.kill() } catch {}
    }
    try { rmSync(statePath, { force: true }) } catch {}
    // hotkey.json is deliberately NOT removed: it is the persisted user choice
    // that this plugin reads back on the next start.
  }
}

export { DEFAULT_VK }
