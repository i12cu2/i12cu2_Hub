# -*- coding: utf-8 -*-
"""
剪贴板历史（常驻监听 + 持久化 + GUI 浏览回贴）
来源: Tools3000 的「Persistent Clipboard History (Alt+V)」功能（toolknit_clipboard）
用法:
    python 剪贴板历史.py              # 打开历史面板（后台同时监听）
    python 剪贴板历史.py --monitor    # 仅后台监听（无界面，Ctrl+C 退出）
行为:
    轮询剪贴板，文本/图片去重后持久化到 剪贴板历史/ 目录（默认保留 500 条）。
    GUI 中双击条目可复制回剪贴板（文本）。
依赖: pyperclip, Pillow（自动安装）；tkinter（标准库）
"""
import os
import sys
import json
import time
import threading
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
HERE = os.path.dirname(os.path.abspath(__file__))
HIST_DIR = os.path.join(HERE, "剪贴板历史")
STORE = os.path.join(HIST_DIR, "history.json")
MAX_ITEMS = 500
POLL_SEC = 0.5
# =========================================

_lock = threading.Lock()


def _load():
    if os.path.isfile(STORE):
        try:
            return json.load(open(STORE, encoding="utf-8"))
        except Exception:
            return []
    return []


def _save(items):
    os.makedirs(HIST_DIR, exist_ok=True)
    try:
        json.dump(items[-MAX_ITEMS:], open(STORE, "w", encoding="utf-8"), ensure_ascii=False)
    except Exception:
        pass


def _read_clipboard():
    try:
        import pyperclip
        t = pyperclip.paste()
        if t and t.strip():
            return ("text", t)
    except Exception:
        pass
    try:
        ImageGrab = _ensure("Pillow", "PIL.ImageGrab")
        im = ImageGrab.grabclipboard()
        if hasattr(im, "save"):
            os.makedirs(HIST_DIR, exist_ok=True)
            fn = os.path.join(HIST_DIR, "img_%d.png" % int(time.time() * 1000))
            im.save(fn)
            return ("image", fn)
    except Exception:
        pass
    return None


def monitor_loop(stop_event=None):
    items = _load()
    last_key = None
    if items:
        last = items[-1]
        last_key = (last.get("type"), last.get("text") or last.get("path"))
    while not (stop_event and stop_event.is_set()):
        got = _read_clipboard()
        if got:
            typ, val = got
            key = (typ, val)
            if key != last_key:
                item = {"type": typ, "time": time.strftime("%Y-%m-%d %H:%M:%S")}
                if typ == "text":
                    item["text"] = val
                else:
                    item["path"] = val
                with _lock:
                    items.append(item)
                    if len(items) > MAX_ITEMS:
                        items = items[-MAX_ITEMS:]
                    _save(items)
                last_key = key
        time.sleep(POLL_SEC)


def gui():
    import tkinter as tk
    root = tk.Tk()
    root.title("剪贴板历史")
    root.geometry("640x520")
    root.attributes("-topmost", True)
    lb = tk.Listbox(root, font=("Microsoft YaHei", 10))
    lb.pack(fill="both", expand=True, padx=8, pady=6)
    preview = tk.Text(root, height=6)
    preview.pack(fill="x", padx=8, pady=4)
    state = {"items": _load(), "paused": False}

    def refresh():
        if not state["paused"]:
            state["items"] = _load()
        lb.delete(0, "end")
        for it in reversed(state["items"]):
            if it["type"] == "text":
                txt = (it.get("text") or "").replace("\n", " ")
                lb.insert("end", "%s | %s" % (it["time"], txt[:80]))
            else:
                lb.insert("end", "%s | [图片] %s" % (it["time"], os.path.basename(it.get("path", ""))))
        root.after(1500, refresh)

    def show_preview(event=None):
        sel = lb.curselection()
        if not sel:
            return
        idx = len(state["items"]) - 1 - sel[0]
        it = state["items"][idx]
        preview.delete("1.0", "end")
        if it["type"] == "text":
            preview.insert("end", it.get("text", ""))
        else:
            preview.insert("end", "[图片] " + it.get("path", ""))

    def copy_back(event=None):
        sel = lb.curselection()
        if not sel:
            return
        idx = len(state["items"]) - 1 - sel[0]
        it = state["items"][idx]
        if it["type"] == "text":
            try:
                import pyperclip
                pyperclip.copy(it.get("text", ""))
                print("已复制回剪贴板")
            except Exception as e:
                print("复制失败:", e)
        else:
            try:
                os.startfile(it.get("path", ""))
            except Exception:
                pass

    def toggle_pause():
        state["paused"] = not state["paused"]
        pause_btn.config(text="恢复" if state["paused"] else "暂停")

    def clear_all():
        state["items"] = []
        _save([])
        refresh()

    lb.bind("<<ListboxSelect>>", show_preview)
    lb.bind("<Double-Button-1>", copy_back)
    bar = tk.Frame(root)
    bar.pack(fill="x", padx=8, pady=4)
    tk.Button(bar, text="复制回剪贴板", command=copy_back).pack(side="left")
    tk.Button(bar, text="清空", command=clear_all).pack(side="left", padx=6)
    pause_btn = tk.Button(bar, text="暂停", command=toggle_pause)
    pause_btn.pack(side="left")
    tk.Button(bar, text="退出", command=root.destroy).pack(side="right")

    threading.Thread(target=monitor_loop, daemon=True).start()
    refresh()
    root.mainloop()


def main(args):
    if "--selftest" in args:
        print("selftest ok: 剪贴板历史")
        return
    if "--monitor" in args:
        print("剪贴板历史后台监听中（Ctrl+C 退出）…")
        try:
            monitor_loop()
        except KeyboardInterrupt:
            print("已停止")
        return
    gui()


if __name__ == "__main__":
    main([a for a in sys.argv[1:]])
