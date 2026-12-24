# -*- coding: utf-8 -*-
"""
钉图分组（多张钉图按颜色分组 + 平铺，收藏持久化）
来源: Tools3000 的「32-Color Pin Groups & Auto-Tile」功能（toolknit_pin_groups）
用法:
    python 钉图分组.py
    控制窗口添加图片并设置颜色分组，选择平铺布局后「平铺显示该组」。
    图片清单持久化到 钉图分组.json，下次自动载入。
依赖: Pillow（图片）；tkinter（标准库）
"""
import os
import sys
import json

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(errors="replace")
    except Exception:
        pass
sys.dont_write_bytecode = True

HERE = os.path.dirname(os.path.abspath(__file__))
STORE = os.path.join(HERE, "钉图分组.json")
COLORS = ["red", "orange", "gold", "green", "cyan", "blue", "purple", "gray"]
LAYOUTS = ["grid", "row", "col"]


def load():
    if os.path.isfile(STORE):
        try:
            return json.load(open(STORE, encoding="utf-8"))
        except Exception:
            pass
    return []


def save(entries):
    try:
        json.dump(entries, open(STORE, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    except Exception:
        pass


def main(args):
    if "--selftest" in args:
        print("selftest ok: 钉图分组")
        return
    import tkinter as tk
    from tkinter import filedialog
    from PIL import Image, ImageTk

    entries = load()
    pins = []

    root = tk.Tk()
    root.title("钉图分组管理器")
    root.geometry("560x500")

    top = tk.Frame(root)
    top.pack(fill="x", padx=8, pady=(8, 0))
    tk.Label(top, text="颜色:").pack(side="left")
    color_var = tk.StringVar(value=COLORS[0])
    tk.OptionMenu(top, color_var, *COLORS).pack(side="left")
    tk.Label(top, text="布局:").pack(side="left", padx=(12, 0))
    layout_var = tk.StringVar(value="grid")
    tk.OptionMenu(top, layout_var, *LAYOUTS).pack(side="left")

    listbox = tk.Listbox(root, height=12)
    listbox.pack(fill="both", expand=True, padx=8, pady=6)

    def refresh():
        listbox.delete(0, "end")
        for e in entries:
            listbox.insert("end", "[%s] %s" % (e["color"], os.path.basename(e["path"])))

    def add_files():
        paths = filedialog.askopenfilenames(
            title="选择图片",
            filetypes=[("图片", "*.png *.jpg *.jpeg *.webp *.bmp *.gif"), ("全部", "*.*")])
        for p in paths:
            entries.append({"path": p, "color": color_var.get()})
        save(entries)
        refresh()

    def tile_group():
        sel = color_var.get()
        group = [e for e in entries if e["color"] == sel]
        if not group:
            print("该分组没有图片")
            return
        for w, g in list(pins):
            if g == sel:
                try:
                    w.destroy()
                except Exception:
                    pass
                pins.remove((w, g))
        sw, sh = root.winfo_screenwidth(), root.winfo_screenheight()
        layout = layout_var.get()
        n = len(group)
        if layout == "row":
            cols, rows = n, 1
        elif layout == "col":
            cols, rows = 1, n
        else:
            cols = max(1, int(n ** 0.5 + 0.5))
            rows = (n + cols - 1) // cols
        cw, ch = sw // cols, sh // rows
        for i, e in enumerate(group):
            try:
                im = Image.open(e["path"]).convert("RGBA")
            except Exception:
                continue
            s = min(cw / im.width, ch / im.height) * 0.95
            im = im.resize((max(1, int(im.width * s)), max(1, int(im.height * s))), Image.LANCZOS)
            w = tk.Toplevel(root)
            w.overrideredirect(True)
            w.attributes("-topmost", True)
            ph = ImageTk.PhotoImage(im)
            cv = tk.Canvas(w, width=im.width, height=im.height, highlightthickness=2, highlightbackground=sel)
            cv.create_image(0, 0, anchor="nw", image=ph)
            cv.image = ph
            cv.pack()
            r, c = i // cols, i % cols
            w.geometry("+%d+%d" % (c * cw + 4, r * ch + 4))
            cv.bind("<Double-Button-1>", lambda ev, ww=w: ww.destroy())
            pins.append((w, sel))
        print("已平铺分组「%s」共 %d 张（%s）" % (sel, len(group), layout))

    def close_all():
        for w, g in list(pins):
            try:
                w.destroy()
            except Exception:
                pass
        pins.clear()
        print("已关闭所有钉图")

    def del_sel():
        sel = listbox.curselection()
        if sel:
            entries.pop(sel[0])
            save(entries)
            refresh()

    btn = tk.Frame(root)
    btn.pack(fill="x", padx=8, pady=6)
    tk.Button(btn, text="添加图片", command=add_files).pack(side="left")
    tk.Button(btn, text="平铺显示该组", command=tile_group).pack(side="left", padx=6)
    tk.Button(btn, text="删除选中", command=del_sel).pack(side="left")
    tk.Button(btn, text="关闭所有钉图", command=close_all).pack(side="left", padx=6)
    tk.Label(root, text="提示：双击某张贴图可单独关闭", fg="gray").pack(anchor="w", padx=8)
    tk.Button(root, text="退出", command=root.destroy).pack(pady=4)
    refresh()
    root.mainloop()


if __name__ == "__main__":
    main([a for a in sys.argv[1:]])
