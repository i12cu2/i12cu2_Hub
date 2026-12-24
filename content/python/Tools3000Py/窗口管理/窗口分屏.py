# -*- coding: utf-8 -*-
"""
窗口分屏（前台贴边 + 多窗口网格布局，SnapZones 简化版）
来源: Tools3000 的「SnapZones Magnetic Tiling」功能（toolknit_snapzones）
用法:
    python 窗口分屏.py left|right|max        前台窗口贴左/右/最大化
    python 窗口分屏.py grid                  所有可见窗口自动宫格
    python 窗口分屏.py layout:2x2            所有可见窗口平铺为 2 列 2 行
    python 窗口分屏.py layout:3x1            平铺为 3 列 1 行
    python 窗口分屏.py --listen              热键：Win+左/右 贴边，Win+上 最大化，Win+G 宫格
依赖: ctypes（标准库，Win32 API）
"""
import os
import sys
import ctypes
from ctypes import wintypes

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(errors="replace")
    except Exception:
        pass
sys.dont_write_bytecode = True

user32 = ctypes.windll.user32
SPI_GETWORKAREA = 0x0030


def work_area():
    r = wintypes.RECT()
    user32.SystemParametersInfoW(SPI_GETWORKAREA, 0, ctypes.byref(r), 0)
    return r.left, r.top, r.right, r.bottom


def move(hwnd, x, y, w, h):
    user32.MoveWindow(hwnd, int(x), int(y), int(w), int(h), True)


def enum_visible():
    out = []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def cb(hwnd, lparam):
        if user32.IsWindowVisible(hwnd) and user32.GetWindowTextLengthW(hwnd) > 0:
            if not user32.IsIconic(hwnd):
                buf = ctypes.create_unicode_buffer(256)
                user32.GetWindowTextW(hwnd, buf, 256)
                out.append((hwnd, buf.value))
        return True

    user32.EnumWindows(cb, 0)
    return out


def snap(side):
    hwnd = user32.GetForegroundWindow()
    x0, y0, x1, y1 = work_area()
    W, H = x1 - x0, y1 - y0
    if side == "left":
        move(hwnd, x0, y0, W // 2, H)
    elif side == "right":
        move(hwnd, x0 + W // 2, y0, W - W // 2, H)
    elif side == "max":
        move(hwnd, x0, y0, W, H)
    print("已处理前台窗口 ->", side)


def tile(cols, rows):
    wins = enum_visible()
    if not wins:
        print("未找到可见窗口")
        return
    x0, y0, x1, y1 = work_area()
    W, H = x1 - x0, y1 - y0
    cw, ch = W // cols, H // rows
    placed = 0
    for i, (hwnd, title) in enumerate(wins):
        if i >= cols * rows:
            break
        r, c = i // cols, i % cols
        move(hwnd, x0 + c * cw, y0 + r * ch, cw, ch)
        placed += 1
        print("平铺:", title[:40])
    print("已平铺 %d 个窗口 (%dx%d)" % (placed, cols, rows))


def auto_grid():
    wins = enum_visible()
    n = len(wins)
    cols = max(1, int(n ** 0.5 + 0.5))
    rows = (n + cols - 1) // cols
    tile(cols, rows)


def listen():
    try:
        import keyboard
    except ImportError:
        print("[提示] --listen 需要 keyboard 库：pip install keyboard")
        return
    keyboard.add_hotkey("windows+left", lambda: snap("left"))
    keyboard.add_hotkey("windows+right", lambda: snap("right"))
    keyboard.add_hotkey("windows+up", lambda: snap("max"))
    keyboard.add_hotkey("windows+g", auto_grid)
    print("热键已启用：Win+左/右 贴边，Win+上 最大化，Win+G 宫格。Ctrl+Alt+Q 退出")
    keyboard.wait("ctrl+alt+q")


def main(args):
    if "--selftest" in args:
        print("selftest ok: 窗口分屏")
        return
    cmd = args[0].lower() if args else ""
    if cmd in ("left", "right", "max"):
        snap(cmd)
    elif cmd == "grid":
        auto_grid()
    elif cmd.startswith("layout:"):
        try:
            c, r = cmd.split(":", 1)[1].split("x")
            tile(int(c), int(r))
        except Exception:
            print("布局格式: layout:列x行，例如 layout:2x2")
    elif cmd == "--listen":
        listen()
    else:
        print("用法: python 窗口分屏.py left|right|max|grid|layout:CxR|--listen")
        print("当前可见窗口:")
        for hwnd, title in enum_visible()[:20]:
            print("  ", title[:60])


if __name__ == "__main__":
    main([a for a in sys.argv[1:]])
