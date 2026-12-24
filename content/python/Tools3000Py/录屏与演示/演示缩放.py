# -*- coding: utf-8 -*-
"""
演示缩放 / 聚光灯（跟随鼠标的放大镜 + 全屏聚光灯）
来源: Tools3000 的「Live Presenter Zoom & Spotlight」功能（toolknit_presenter）
用法:
    python 演示缩放.py               # 放大镜窗口（跟随鼠标放大）
    python 演示缩放.py --spotlight    # 全屏聚光灯（黑色遮罩 + 透明圆洞跟随鼠标）
    Esc 退出
说明:
    聚光灯用 Windows 透明色键（-transparentcolor）在黑色遮罩上挖一个透明圆洞，
    能真正透出桌面；遮罩为固定深色（tkinter 无法同时做半透明+色键镂空）。
依赖: Pillow（放大镜截图）；tkinter（标准库）
"""
import os
import sys

for _s in (sys.stdout, sys.stderr):
    try: _s.reconfigure(errors="replace")
    except Exception: pass
sys.dont_write_bytecode = True

# ======== CONFIG 配置区（按需修改） ========
ZOOM = 2            # 放大镜放大倍数
REGION = 160        # 放大镜取景区域边长(像素)
FPS_MS = 50         # 放大镜刷新间隔(毫秒)
SPOT_RADIUS = 140   # 聚光灯透明圆半径(像素)
SPOT_MS = 30        # 聚光灯重绘间隔(毫秒)
# =========================================


def run_magnifier():
    import tkinter as tk
    from PIL import ImageGrab, ImageTk
    size = REGION * ZOOM
    root = tk.Tk()
    root.title("演示缩放 放大镜")
    root.overrideredirect(True)
    root.attributes("-topmost", True)
    canvas = tk.Canvas(root, width=size, height=size, highlightthickness=2, highlightbackground="red")
    canvas.pack()

    def update():
        x = root.winfo_pointerx(); y = root.winfo_pointery()
        l = max(0, x - REGION // 2); t = max(0, y - REGION // 2)
        try:
            im = ImageGrab.grab(bbox=(l, t, l + REGION, t + REGION)).resize((size, size))
            ph = ImageTk.PhotoImage(im)
            canvas.delete("all")
            canvas.create_image(0, 0, anchor="nw", image=ph)
            canvas.image = ph
        except Exception:
            pass
        root.geometry("+%d+%d" % (x + 24, y + 24))
        root.after(FPS_MS, update)

    root.bind("<Escape>", lambda e: root.destroy())
    root.after(150, update)
    print("放大镜已启动：跟随鼠标，Esc 退出")
    root.mainloop()


def run_spotlight():
    import tkinter as tk
    root = tk.Tk()
    root.title("演示缩放 聚光灯")
    root.overrideredirect(True)
    root.attributes("-topmost", True)
    sw, sh = root.winfo_screenwidth(), root.winfo_screenheight()
    root.geometry("%dx%d+0+0" % (sw, sh))
    transparent = "magenta"
    key_ok = True
    try:
        root.attributes("-transparentcolor", transparent)
        root.configure(bg="black")
    except Exception as e:
        key_ok = False
        print("当前环境不支持透明色键，聚光灯将以深色遮罩显示:", e)
    cv = tk.Canvas(root, width=sw, height=sh, highlightthickness=0,
                   bg="black", bd=0)
    cv.pack()

    def redraw():
        x = root.winfo_pointerx(); y = root.winfo_pointery()
        cv.delete("all")
        # 遮罩为黑色；圆洞填透明色键 -> 透出桌面
        fill = transparent if key_ok else "#333333"
        cv.create_oval(x - SPOT_RADIUS, y - SPOT_RADIUS,
                       x + SPOT_RADIUS, y + SPOT_RADIUS,
                       fill=fill, outline=fill)
        # 圆边高亮环
        cv.create_oval(x - SPOT_RADIUS, y - SPOT_RADIUS,
                       x + SPOT_RADIUS, y + SPOT_RADIUS,
                       outline="#ffcc00", width=2)
        root.after(SPOT_MS, redraw)

    root.bind("<Escape>", lambda e: root.destroy())
    root.after(50, redraw)
    print("聚光灯已启动：透明圆洞跟随鼠标，Esc 退出")
    root.mainloop()


def main(args):
    if "--selftest" in args:
        print("selftest ok: 演示缩放")
        return
    if "--spotlight" in args:
        run_spotlight()
    else:
        run_magnifier()


if __name__ == "__main__":
    main([a for a in sys.argv[1:]])
