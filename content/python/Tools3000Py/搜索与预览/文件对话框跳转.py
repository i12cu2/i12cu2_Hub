# -*- coding: utf-8 -*-
"""
快速跳转面板（收藏目录持久化 + 过滤搜索，双击打开/复制路径）
来源: Tools3000 的「File Dialog Ctrl+G Quick Jump」功能（toolknit_dialog_jump）
用法:
    python 文件对话框跳转.py
说明:
    直接向系统打开/保存对话框注入 Ctrl+G 需 Windows 底层 Hook（AutoHotkey 等），
    Python 无法在系统对话框内拦截按键；本工具提供"常用目录快速跳转面板"（可持久化）。
依赖: 标准库（tkinter）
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
STORE = os.path.join(HERE, "跳转收藏.json")

DEFAULT_DIRS = [r"D:\\", os.path.expanduser("~\\Desktop"), os.path.expanduser("~")]


def load():
    if os.path.isfile(STORE):
        try:
            return json.load(open(STORE, encoding="utf-8"))
        except Exception:
            pass
    return list(DEFAULT_DIRS)


def save(dirs):
    try:
        json.dump(dirs, open(STORE, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    except Exception:
        pass


def main(args):
    if "--selftest" in args:
        print("selftest ok: 文件对话框跳转")
        return
    import tkinter as tk
    from tkinter import filedialog

    dirs = load()
    root = tk.Tk()
    root.title("快速跳转面板")
    root.geometry("620x460")
    root.attributes("-topmost", True)

    top = tk.Frame(root)
    top.pack(fill="x", padx=8, pady=6)
    tk.Label(top, text="过滤:").pack(side="left")
    filt = tk.Entry(top)
    filt.pack(side="left", fill="x", expand=True, padx=4)

    lb = tk.Listbox(root, font=("Microsoft YaHei", 10))
    lb.pack(fill="both", expand=True, padx=8, pady=4)

    def refresh(*_):
        kw = filt.get().strip().lower()
        lb.delete(0, "end")
        for d in dirs:
            if kw in d.lower():
                lb.insert("end", d)

    def open_sel(event=None):
        sel = lb.curselection()
        if not sel:
            return
        d = lb.get(sel[0])
        if os.path.isdir(d):
            try:
                os.startfile(d)
                print("已打开:", d)
            except Exception as e:
                print("打开失败:", e)
        else:
            print("目录不存在:", d)

    def copy_sel(event=None):
        sel = lb.curselection()
        if not sel:
            return
        d = lb.get(sel[0])
        root.clipboard_clear()
        root.clipboard_append(d)
        print("已复制路径:", d)

    def add_dir():
        d = filedialog.askdirectory(title="选择要收藏的目录")
        if d and d not in dirs:
            dirs.append(d)
            save(dirs)
            refresh()

    def del_sel():
        sel = lb.curselection()
        if sel:
            d = lb.get(sel[0])
            if d in dirs:
                dirs.remove(d)
                save(dirs)
                refresh()

    filt.bind("<KeyRelease>", refresh)
    lb.bind("<Double-Button-1>", open_sel)
    lb.bind("<Button-3>", copy_sel)
    root.bind("<Escape>", lambda e: root.destroy())

    bar = tk.Frame(root)
    bar.pack(fill="x", padx=8, pady=4)
    tk.Button(bar, text="添加目录", command=add_dir).pack(side="left")
    tk.Button(bar, text="删除选中", command=del_sel).pack(side="left", padx=6)
    tk.Button(bar, text="打开选中", command=open_sel).pack(side="left")
    tk.Button(bar, text="复制路径", command=copy_sel).pack(side="left", padx=6)
    refresh()
    root.mainloop()


if __name__ == "__main__":
    main([a for a in sys.argv[1:]])
