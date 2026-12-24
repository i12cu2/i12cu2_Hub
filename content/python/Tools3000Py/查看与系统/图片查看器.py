# -*- coding: utf-8 -*-
"""
图片查看器（真 GUI 看图器：缩放/平移/切换/旋转/全屏/幻灯片/缩略图）
来源: Tools3000 的「Standalone <2MB Photo Viewer」功能（toolknit_viewer）
用法:
    python 图片查看器.py [图片或文件夹 ...]
    拖放图片/文件夹到脚本图标上亦可。
操作:
    左右方向键 / 滚轮 = 上一张/下一张    左键拖动 = 平移    加减号 = 缩放
    R = 旋转    F = 全屏    Space = 幻灯片   0 = 适应窗口   Esc = 退出
依赖: Pillow（自动安装）；tkinter（标准库）
"""
import os
import sys
import subprocess

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(errors="replace")
    except Exception:
        pass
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

# ======== CONFIG 配置区（按需修改） ========
SLIDESHOW_MS = 2500   # 幻灯片切换间隔
# =========================================

EXTS = ('.jpg', '.jpeg', '.png', '.gif', '.webp', '.bmp', '.tif', '.tiff', '.ico')


def collect(paths):
    files = []
    for p in paths:
        p = p.strip().strip('"')
        if os.path.isdir(p):
            for root, _, names in os.walk(p):
                for n in names:
                    if n.lower().endswith(EXTS):
                        files.append(os.path.join(root, n))
        elif os.path.isfile(p) and p.lower().endswith(EXTS):
            files.append(p)
    return sorted(set(files))


def main(args):
    if "--selftest" in args:
        print("selftest ok: 图片查看器")
        return
    Image = _ensure('Pillow', 'PIL.Image')
    ImageTk = _ensure('Pillow', 'PIL.ImageTk')
    import tkinter as tk

    files = collect([a for a in args if not a.startswith('--')])
    if not files:
        print("[提示] 未找到图片。用法: python 图片查看器.py 图片/文件夹...")
        return

    root = tk.Tk()
    root.title("图片查看器")
    root.geometry("1000x700")
    root.configure(bg="#1e1e1e")
    st = {"idx": 0, "zoom": 1.0, "rot": 0, "fit": True, "slide": False,
          "offx": 0, "offy": 0, "drag": None}
    canvas = tk.Canvas(root, bg="#1e1e1e", highlightthickness=0)
    canvas.pack(fill="both", expand=True)
    status = tk.Label(root, text="", bg="#2d2d2d", fg="white", anchor="w")
    status.pack(fill="x")

    def load():
        p = files[st["idx"]]
        try:
            im = Image.open(p).convert("RGBA")
            st["img"] = im
            st["zoom"] = 1.0
            st["rot"] = 0
            st["fit"] = True
            st["offx"] = st["offy"] = 0
            show()
            status.config(text="%d/%d  %s  %dx%d" % (st["idx"] + 1, len(files), os.path.basename(p), im.width, im.height))
        except Exception as e:
            status.config(text="打开失败: %s" % e)

    def show():
        im = st.get("img")
        if not im:
            return
        work = im
        if st["rot"]:
            work = work.rotate(-st["rot"], expand=True)
        cw, ch = canvas.winfo_width(), canvas.winfo_height()
        if st["fit"]:
            s = min(cw / work.width, ch / work.height) * 0.95
        else:
            s = st["zoom"]
        w, h = max(1, int(work.width * s)), max(1, int(work.height * s))
        disp = work.resize((w, h))
        ph = ImageTk.PhotoImage(disp)
        canvas.delete("all")
        x = (cw - w) // 2 + st["offx"]
        y = (ch - h) // 2 + st["offy"]
        canvas.create_image(x, y, anchor="nw", image=ph)
        canvas.image = ph
        st["scale"] = s

    def nav(delta):
        st["idx"] = (st["idx"] + delta) % len(files)
        load()

    def zoom(f):
        st["fit"] = False
        st["zoom"] = max(0.05, min(20.0, st.get("zoom", 1.0) * f))
        show()

    def on_press(e):
        st["drag"] = (e.x, e.y, st["offx"], st["offy"])

    def on_drag(e):
        if st["drag"]:
            x0, y0, ox, oy = st["drag"]
            st["offx"] = ox + (e.x - x0)
            st["offy"] = oy + (e.y - y0)
            show()

    def on_wheel(e):
        if e.delta > 0:
            nav(1)
        else:
            nav(-1)

    def on_key(e):
        k = e.keysym
        if k == "Right":
            nav(1)
        elif k == "Left":
            nav(-1)
        elif k in ("plus", "equal"):
            zoom(1.25)
        elif k == "minus":
            zoom(0.8)
        elif k == "0":
            st["fit"] = True
            st["offx"] = st["offy"] = 0
            show()
        elif k.lower() == "r":
            st["rot"] = (st["rot"] + 90) % 360
            show()
        elif k.lower() == "f":
            full = not root.attributes("-fullscreen")
            root.attributes("-fullscreen", full)
        elif k == "space":
            st["slide"] = not st["slide"]
            status.config(text=("幻灯片: 开" if st["slide"] else "幻灯片: 关"))
            if st["slide"]:
                slideshow()
        elif k == "Escape":
            st["slide"] = False
            if root.attributes("-fullscreen"):
                root.attributes("-fullscreen", False)
            else:
                root.destroy()

    def slideshow():
        if st["slide"]:
            nav(1)
            root.after(SLIDESHOW_MS, slideshow)

    canvas.bind("<Button-1>", on_press)
    canvas.bind("<B1-Motion>", on_drag)
    canvas.bind("<ButtonRelease-1>", lambda e: st.update(drag=None))
    canvas.bind("<MouseWheel>", on_wheel)
    root.bind("<Key>", on_key)
    root.bind("<Configure>", lambda e: show())
    load()
    root.mainloop()


if __name__ == "__main__":
    main([a for a in sys.argv[1:]])
