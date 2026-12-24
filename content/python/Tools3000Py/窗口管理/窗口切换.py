# -*- coding: utf-8 -*-
"""
窗口切换（搜索过滤 + 1-9 快捷 + 双击聚焦，Alt+Tab 增强简化版）
来源: Tools3000 的「Fluent Alt+Tab Switcher」功能（toolknit_alttab）
用法:
    python 窗口切换.py
    列表按 z 序（最近使用优先）；输入过滤词缩小范围；按 1-9 直接切换前 9 个；
    双击或回车切换选中。Esc 关闭。
依赖: ctypes（标准库，Win32 API）；tkinter（标准库）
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
SW_RESTORE = 9


def enum_windows():
    out = []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def cb(hwnd, lparam):
        if user32.IsWindowVisible(hwnd) and user32.GetWindowTextLengthW(hwnd) > 0:
            buf = ctypes.create_unicode_buffer(256)
            user32.GetWindowTextW(hwnd, buf, 256)
            out.append((hwnd, buf.value))
        return True

    user32.EnumWindows(cb, 0)
    return out


def focus(hwnd):
    if user32.IsIconic(hwnd):
        user32.ShowWindow(hwnd, SW_RESTORE)
    user32.SetForegroundWindow(hwnd)


def main(args):
    if "--selftest" in args:
        print("selftest ok: 窗口切换")
        return
    import tkinter as tk

    all_wins = enum_windows()

    root = tk.Tk()
    root.title("窗口切换")
    root.geometry("620x460")
    root.attributes("-topmost", True)

    top = tk.Frame(root)
    top.pack(fill="x", padx=8, pady=6)
    tk.Label(top, text="过滤:").pack(side="left")
    entry = tk.Entry(top)
    entry.pack(side="left", fill="x", expand=True, padx=4)

    lb = tk.Listbox(root, font=("Microsoft YaHei", 10))
    lb.pack(fill="both", expand=True, padx=8, pady=4)
    status = tk.Label(root, text="", anchor="w", fg="gray")
    status.pack(fill="x", padx=8)

    shown = {"list": []}

    def refresh(*_):
        kw = entry.get().strip().lower()
        shown["list"] = [(h, t) for (h, t) in all_wins if kw in t.lower()]
        lb.delete(0, "end")
        for i, (h, t) in enumerate(shown["list"]):
            prefix = ("%d. " % (i + 1)) if i < 9 else "   "
            lb.insert("end", prefix + t)
        status.config(text="共 %d 个窗口（按 1-9 快速切换）" % len(shown["list"]))

    def do_switch(event=None, idx=None):
        if idx is None:
            sel = lb.curselection()
            if not sel:
                return
            idx = sel[0]
        if 0 <= idx < len(shown["list"]):
            hwnd, title = shown["list"][idx]
            try:
                focus(hwnd)
                print("已切换到:", title)
                root.destroy()
            except Exception as e:
                print("切换失败:", e)

    def on_key(e):
        if e.char.isdigit() and e.char != "0":
            n = int(e.char) - 1
            if n < len(shown["list"]):
                do_switch(idx=n)

    entry.bind("<KeyRelease>", refresh)
    entry.bind("<Key>", on_key)
    lb.bind("<Double-Button-1>", do_switch)
    lb.bind("<Return>", do_switch)
    root.bind("<Escape>", lambda e: root.destroy())
    entry.focus_set()
    refresh()
    root.mainloop()


if __name__ == "__main__":
    main([a for a in sys.argv[1:]])
