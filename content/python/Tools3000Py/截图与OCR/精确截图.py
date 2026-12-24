# -*- coding: utf-8 -*-
"""
精确截图（鼠标框选区域截图，支持延迟）
来源: Tools3000 的「Precision Capture & Pinned Regions」功能（toolknit_capture）
用法:
    python 精确截图.py                 # 全屏遮罩下拖拽框选
    python 精确截图.py out.png         # 指定输出
    python 精确截图.py out.png 3       # 3 秒后开始
说明:
    全屏半透明遮罩上按住左键拖出矩形，松开即截取该区域并保存。Esc 取消。
依赖: Pillow（截图）；tkinter（标准库）
"""
import os
import sys

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(errors="replace")
    except Exception:
        pass
sys.dont_write_bytecode = True

# ======== CONFIG 配置区（按需修改） ========
OUTPUT = "screenshot.png"
# =========================================


def main(args):
    if "--selftest" in args:
        print("selftest ok: 精确截图")
        return
    import tkinter as tk
    from PIL import ImageGrab

    out = OUTPUT
    delay = 0
    for a in args:
        if a.isdigit():
            delay = int(a)
        elif not a.startswith("-"):
            out = a

    def start():
        root = tk.Tk()
        root.attributes("-fullscreen", True)
        root.attributes("-alpha", 0.3)
        root.attributes("-topmost", True)
        root.configure(bg="black")
        canvas = tk.Canvas(root, cursor="cross", bg="black", highlightthickness=0)
        canvas.pack(fill="both", expand=True)
        st = {"x0": 0, "y0": 0, "rect": None}

        def on_press(e):
            st["x0"], st["y0"] = e.x, e.y
            st["rect"] = canvas.create_rectangle(e.x, e.y, e.x, e.y, outline="red", width=3)

        def on_drag(e):
            if st["rect"]:
                canvas.coords(st["rect"], st["x0"], st["y0"], e.x, e.y)

        def on_release(e):
            x0, y0, x1, y1 = st["x0"], st["y0"], e.x, e.y
            root.destroy()
            l, t = min(x0, x1), min(y0, y1)
            r, b = max(x0, x1), max(y0, y1)
            if r - l < 5 or b - t < 5:
                print("区域太小，已取消")
                return
            img = ImageGrab.grab(bbox=(l, t, r, b))
            img.save(out)
            print("截图已保存:", out, img.size)

        canvas.bind("<Button-1>", on_press)
        canvas.bind("<B1-Motion>", on_drag)
        canvas.bind("<ButtonRelease-1>", on_release)
        root.bind("<Escape>", lambda e: root.destroy())
        root.mainloop()

    if delay > 0:
        print("%d 秒后开始框选…" % delay)
        import time
        time.sleep(delay)
    print("请在遮罩上拖拽框选区域（Esc 取消）")
    start()


if __name__ == "__main__":
    main([a for a in sys.argv[1:]])
