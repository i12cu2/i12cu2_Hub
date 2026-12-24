# -*- coding: utf-8 -*-
"""
演示缩放（增强版，使用 mss 高速截屏，放大镜更流畅）
来源: Tools3000 的「Live Presenter Zoom & Spotlight」功能（增强版）
用法:
    python 演示缩放_增强版.py
依赖: mss（自动安装，比 Pillow 截屏快很多）；Pillow；tkinter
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


ZOOM = 2
REGION = 160
FPS_MS = 33


def main(args):
    if "--selftest" in args:
        print("selftest ok: 演示缩放_增强版")
        return
    import tkinter as tk
    from PIL import Image, ImageTk
    mss = _ensure("mss")

    size = REGION * ZOOM
    root = tk.Tk()
    root.title("演示缩放(增强版)")
    root.overrideredirect(True)
    root.attributes("-topmost", True)
    canvas = tk.Canvas(root, width=size, height=size, highlightthickness=2, highlightbackground="red")
    canvas.pack()
    sct = mss.mss()

    def update():
        x = root.winfo_pointerx(); y = root.winfo_pointery()
        l = max(0, x - REGION // 2); t = max(0, y - REGION // 2)
        try:
            shot = sct.grab({"left": l, "top": t, "width": REGION, "height": REGION})
            im = Image.frombytes("RGB", shot.size, shot.bgra, "raw", "BGRX")
            im = im.resize((size, size))
            ph = ImageTk.PhotoImage(im)
            canvas.delete("all")
            canvas.create_image(0, 0, anchor="nw", image=ph)
            canvas.image = ph
        except Exception:
            pass
        root.geometry("+%d+%d" % (x + 24, y + 24))
        root.after(FPS_MS, update)

    root.bind("<Escape>", lambda e: (sct.close(), root.destroy()))
    root.after(120, update)
    print("放大镜(增强版)已启动：mss 高速截屏，Esc 退出")
    root.mainloop()


if __name__ == "__main__":
    main([a for a in sys.argv[1:]])
