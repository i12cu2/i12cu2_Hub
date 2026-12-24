// Host half of the global hotkey dictation plugin.
//
// All the real work happens in two PowerShell processes that this module owns:
//   1. a listener that polls the bound key system-wide and prints press/release
//      events on stdout (so it works while DSH is in the background);
//   2. an overlay process that owns a borderless always-on-top window showing
//      the live transcript.
//
// This module spawns both, exposes the events to the page over same-origin
// routes, and lets the page push transcript lines into that overlay.
// Everything lives and dies with the plugin fiber.
import { mountHotkeyBridge } from './hotkey.js'

/**
 * Virtual-key codes for the hotkeys the settings surface offers. Right Ctrl is
 * the default because it is distinct from the left Ctrl every editor uses, and
 * F9/F10 exist as fallbacks for layouts where a modifier conflicts.
 */
const HOTKEYS = {
  'right-ctrl': { vk: 0xA3, mods: [] },
  'right-alt': { vk: 0xA5, mods: [] },
  f9: { vk: 0x78, mods: [] },
  f10: { vk: 0x79, mods: [] },
  // Combo example: either Shift held together with Space. `mods` lists both
  // Shift keys so the physical side does not matter.
  'shift+space': { vk: 0x20, mods: [0xA0, 0xA1] },
}
const DEFAULT_BINDING = HOTKEYS['right-ctrl']

/** Default runtime options; a deployment may override them through the patch. */
const DEFAULT_CONFIG = {
  hotkey: 'right-ctrl',
  overlayPosition: 'bottom-right',
  overlayMargin: 24,
}

export function apply(ctx, config = {}) {
  const options = { ...DEFAULT_CONFIG, ...config }

  ctx.effect(() => {
    let dispose
    const binding = HOTKEYS[String(options.hotkey)] ?? DEFAULT_BINDING
    try {
      dispose = mountHotkeyBridge(ctx, {
        vk: binding.vk,
        mods: binding.mods,
        hotkeyName: String(options.hotkey),
        position: options.overlayPosition,
        margin: options.overlayMargin,
      })
    } catch (error) {
      ctx.logger?.warn?.(`hotkey bridge failed to mount: ${error}`)
      return
    }
    return () => { if (dispose) void dispose() }
  })
}
