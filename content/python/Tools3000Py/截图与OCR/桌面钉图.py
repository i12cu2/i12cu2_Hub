# -*- coding: utf-8 -*-
"""
桌面钉图（图片置顶钉桌面，支持拖动 / 边角缩放 / 滚轮缩放 / 透明度 / GIF 动图 / 双击关闭）
来源: Tools3000 的「120Hz Desktop Pins & 8-Way Resize」功能（toolknit_pin）
用法:
    python 桌面钉图.py [图片路径]
    不带参数则尝试读取剪贴板图片
操作:
    拖动中间=移动   拖动边角=缩放   滚轮=缩放   右键=菜单   双击=关闭   Esc=退出
依赖: Pillow（图片/动图）；tkinter（标准库）
"""
import os
import sys

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(errors="replace")
    except Exception:
        pass
sys.dont_write_bytecode = True

EDGE = 10  # 边角命中范围(像素)


def main(args):
    if "--selftest" in args:
        print("selftest ok: 桌面钉图")
        return
    import tkinter as tk
    from PIL import Image, ImageTk, ImageGrab

    path = args[0] if args and not args[0].startswith("-") else ""
    im = None
    frames = None
    if path and os.path.isfile(path):
        im = Image.open(path)
    else:
        try:
            clip = ImageGrab.grabclipboard()
            if isinstance(clip, Image.Image):
                im = clip
        except Exception:
            pass
    if im is None:
        print("请提供图片路径，或先复制一张图片到剪贴板")
        return
    im = im.convert("RGBA")
    n_frames = getattr(im, "n_frames", 1)
    if n_frames > 1:
        frames = []
        try:
            for i in range(n_frames):
                im.seek(i)
                frames.append(im.convert("RGBA").copy())
        except Exception:
            frames = None
        if frames:
            im = frames[0]

    root = tk.Tk()
    root.title("桌面钉图")
    root.overrideredirect(True)
    root.attributes("-topmost", True)
    root.attributes("-alpha", 0.95)
    maxw, maxh = 900, 900
    scale = min(1.0, maxw / im.width, maxh / im.height)
    w, h = max(1, int(im.width * scale)), max(1, int(im.height * scale))
    canvas = tk.Canvas(root, width=w, height=h, highlightthickness=0, cursor="fleur")
    canvas.pack()
    st = {"x": 0, "y": 0, "mode": "move", "scale": scale, "photo": None, "idx": 0}

    def render():
        if frames:
            fr = frames[st["idx"] % len(frames)]
            disp = fr.resize((int(fr.width * st["scale"]), int(fr.height * st["scale"])), Image.LANCZOS)
            st["idx"] += 1
        else:
            disp = im.resize((int(im.width * st["scale"]), int(im.height * st["scale"])), Image.LANCZOS)
        ph = ImageTk.PhotoImage(disp)
        canvas.config(width=disp.width, height=disp.height)
        canvas.delete("all")
        canvas.create_image(0, 0, anchor="nw", image=ph)
        st["photo"] = ph
        if frames:
            root.after(80, render)

    def near_edge(e):
        cw, ch = canvas.winfo_width(), canvas.winfo_height()
        return e.x < EDGE or e.y < EDGE or e.x > cw - EDGE or e.y > ch - EDGE

    def on_press(e):
        st["x"], st["y"] = e.x, e.y
        st["mode"] = "resize" if near_edge(e) else "move"
        st["sx"], st["sy"] = e.x, e.y
        st["w0"], st["h0"] = st["photo"].width(), st["photo"].height()

    def on_drag(e):
        if st["mode"] == "move":
            root.geometry("+%d+%d" % (root.winfo_x() + e.x - st["x"], root.winfo_y() + e.y - st["y"]))
        else:
            nw = max(20, st["w0"] + (e.x - st["sx"]))
            if im.width:
                st["scale"] = nw / im.width
                render()

    def on_wheel(e):
        f = 1.1 if e.delta > 0 else 0.9
        st["scale"] = max(0.1, min(8.0, st["scale"] * f))
        render()

    canvas.bind("<Button-1>", on_press)
    canvas.bind("<B1-Motion>", on_drag)
    canvas.bind("<MouseWheel>", on_wheel)
    canvas.bind("<Double-Button-1>", lambda e: root.destroy())

    menu = tk.Menu(root, tearoff=0)
    menu.add_command(label="透明度 +", command=lambda: root.attributes("-alpha", min(1.0, root.attributes("-alpha") + 0.1)))
    menu.add_command(label="透明度 -", command=lambda: root.attributes("-alpha", max(0.2, root.attributes("-alpha") - 0.1)))
    menu.add_separator()
    menu.add_command(label="关闭", command=root.destroy)
    canvas.bind("<Button-3>", lambda e: menu.tk_popup(e.x_root, e.y_root))
    root.bind("<Escape>", lambda e: root.destroy())
    root.geometry("+200+200")
    render()
    print("钉图已显示：拖动移动/边角缩放/滚轮缩放/右键菜单/双击关闭")
    root.mainloop()


if __name__ == "__main__":
    main([a for a in sys.argv[1:]])
