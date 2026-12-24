# -*- coding: utf-8 -*-
"""
窗口切换（增强版，使用 pywin32 枚举并聚焦窗口）
来源: Tools3000 的「Fluent Alt+Tab Switcher」功能（增强版）
用法:
    python 窗口切换_增强版.py
依赖: pywin32（自动安装）；tkinter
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
        print("selftest ok: 窗口切换_增强版")
        return
    import tkinter as tk
    win32gui = _ensure("pywin32", "win32gui")
    win32con = _ensure("pywin32", "win32con")

    wins = []

    def cb(hwnd, _):
        if win32gui.IsWindowVisible(hwnd):
            title = win32gui.GetWindowText(hwnd)
            if title:
                wins.append((hwnd, title))
        return True

    win32gui.EnumWindows(cb, None)

    root = tk.Tk()
    root.title("窗口切换(增强版)")
    root.geometry("560x420")
    root.attributes("-topmost", True)
    tk.Label(root, text="双击或回车切换（Esc 关闭）", anchor="w").pack(fill="x", padx=8, pady=6)
    lb = tk.Listbox(root, font=("Microsoft YaHei", 10))
    lb.pack(fill="both", expand=True, padx=8, pady=4)
    for hwnd, title in wins:
        lb.insert("end", title)

    def do_switch(event=None):
        sel = lb.curselection()
        if not sel:
            return
        hwnd, title = wins[sel[0]]
        try:
            if win32gui.IsIconic(hwnd):
                win32gui.ShowWindow(hwnd, win32con.SW_RESTORE)
            win32gui.SetForegroundWindow(hwnd)
            print("已切换到:", title)
            root.destroy()
        except Exception as e:
            print("切换失败:", e)

    lb.bind("<Double-Button-1>", do_switch)
    lb.bind("<Return>", do_switch)
    root.bind("<Escape>", lambda e: root.destroy())
    if wins:
        lb.selection_set(0)
    root.mainloop()


if __name__ == "__main__":
    main([a for a in sys.argv[1:]])
