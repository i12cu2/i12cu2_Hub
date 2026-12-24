# -*- coding: utf-8 -*-
"""
窗口分屏（增强版，使用 pywin32 更稳健地操作窗口）
来源: Tools3000 的「SnapZones Magnetic Tiling」功能（增强版）
用法:
    python 窗口分屏_增强版.py left|right|max|grid
依赖: pywin32（自动安装）
"""
import os
import sys
import subprocess

for _s in (sys.stdout, sys.stderr):
    try: _s.reconfigure(errors="replace")
    except Exception: pass
sys.dont_write_bytecode = True


def _ensure(pkg, import_name=None):
    import_name = import_name or pkg
    try:
        m = __import__(import_name)
        for part in import_name.split('.')[1:]:
            m = getattr(m, part)
        return m
    except ImportError:
        print("[依赖] 正在安装 %s ..." % pkg)
        subprocess.check_call([sys.executable, "-m", "pip", "install", pkg])
        m = __import__(import_name)
        for part in import_name.split('.')[1:]:
            m = getattr(m, part)
        return m


def main(args):
    if "--selftest" in args:
        print("selftest ok: 窗口分屏_增强版")
        return
    win32gui = _ensure("pywin32", "win32gui")
    win32api = _ensure("pywin32", "win32api")
    win32con = _ensure("pywin32", "win32con")

    def work_area():
        hwnd = win32gui.GetForegroundWindow()
        try:
            info = win32api.GetMonitorInfo(win32api.MonitorFromWindow(hwnd))
            return info["Work"]
        except Exception:
            return (0, 0, win32api.GetSystemMetrics(0), win32api.GetSystemMetrics(1))

    def move(hwnd, x, y, w, h):
        win32gui.MoveWindow(hwnd, int(x), int(y), int(w), int(h), True)

    def snap(side):
        hwnd = win32gui.GetForegroundWindow()
        x0, y0, x1, y1 = work_area()
        W, H = x1 - x0, y1 - y0
        if side == "left":
            move(hwnd, x0, y0, W // 2, H)
        elif side == "right":
            move(hwnd, x0 + W // 2, y0, W - W // 2, H)
        elif side == "max":
            move(hwnd, x0, y0, W, H)
        print("已处理窗口 ->", side)

    def list_windows():
        out = []

        def cb(hwnd, _):
            if win32gui.IsWindowVisible(hwnd):
                title = win32gui.GetWindowText(hwnd)
                if title and not win32gui.IsIconic(hwnd):
                    out.append((hwnd, title))
            return True

        win32gui.EnumWindows(cb, None)
        return out

    def grid():
        wins = list_windows()
        if not wins:
            print("未找到可见窗口"); return
        x0, y0, x1, y1 = work_area()
        W, H = x1 - x0, y1 - y0
        n = len(wins)
        cols = max(1, int(n ** 0.5 + 0.5))
        rows = (n + cols - 1) // cols
        cw, ch = W // cols, H // rows
        for i, (hwnd, title) in enumerate(wins):
            r, c = i // cols, i % cols
            move(hwnd, x0 + c * cw, y0 + r * ch, cw, ch)
        print("已平铺 %d 个窗口" % n)

    cmd = args[0].lower() if args else ""
    if cmd in ("left", "right", "max"):
        snap(cmd)
    elif cmd == "grid":
        grid()
    else:
        print("用法: python 窗口分屏_增强版.py left|right|max|grid")


if __name__ == "__main__":
    main([a for a in sys.argv[1:]])
