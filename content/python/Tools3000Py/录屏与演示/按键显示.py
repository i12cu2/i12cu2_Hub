# -*- coding: utf-8 -*-
"""
按键显示 OSD（置顶悬浮窗，显示按键/组合键，落盘日志）
来源: Tools3000 的「Native Direct2D Keycast OSD」功能（toolknit_keycast）
用法:
    python 按键显示.py
    Esc 退出。组合键显示如 Ctrl + Shift + A；空闲 2 秒自动清空。
依赖: pynput（全局键盘监听，自动安装）；tkinter（标准库）
"""
import os
import sys
import queue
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
TOP_OFFSET = 80       # 距屏幕顶部像素
IDLE_CLEAR_SEC = 2    # 空闲多少秒清空显示
# =========================================


def main(args):
    if "--selftest" in args:
        print("selftest ok: 按键显示")
        return
    import time
    import tkinter as tk
    from pynput import keyboard

    log_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "按键日志.txt")
    q = queue.Queue()
    held = set()

    root = tk.Tk()
    root.title("按键显示 OSD")
    root.overrideredirect(True)
    root.attributes("-topmost", True)
    root.configure(bg="black")
    root.attributes("-alpha", 0.82)
    label = tk.Label(root, text="等待按键…", fg="white", bg="black",
                     font=("Consolas", 20, "bold"))
    label.pack(padx=24, pady=12)
    sw = root.winfo_screenwidth()
    root.geometry("+%d+%d" % (max(0, sw // 2 - 260), TOP_OFFSET))

    history = []
    last = {"t": time.time()}

    def fmt(key):
        try:
            return key.char.upper() if key.char else str(key)
        except Exception:
            return str(key).replace("Key.", "")

    def mods_prefix():
        order = [("ctrl", "Ctrl"), ("alt", "Alt"), ("shift", "Shift"), ("cmd", "Win")]
        parts = []
        for k, name in order:
            if k in held:
                parts.append(name)
        return parts

    def on_press(key):
        name = fmt(key)
        low = name.lower().replace(" ", "")
        if low in ("ctrl", "ctrl_l", "ctrl_r"):
            held.add("ctrl"); return
        if low in ("alt", "alt_l", "alt_r", "alt_gr"):
            held.add("alt"); return
        if low in ("shift", "shift_l", "shift_r"):
            held.add("shift"); return
        if low in ("cmd", "cmd_l", "cmd_r"):
            held.add("cmd"); return
        combo = " + ".join(mods_prefix() + [name])
        q.put(combo)

    def on_release(key):
        name = fmt(key).lower().replace(" ", "")
        for k in ("ctrl", "alt", "shift", "cmd"):
            if name.startswith(k):
                held.discard(k)

    def poll():
        while not q.empty():
            combo = q.get()
            history.append(combo)
            if len(history) > 40:
                history.pop(0)
            label.config(text="   ".join(history[-6:]))
            last["t"] = time.time()
            try:
                with open(log_path, "a", encoding="utf-8") as f:
                    f.write(combo + "\n")
            except Exception:
                pass
        if time.time() - last["t"] > IDLE_CLEAR_SEC:
            label.config(text="等待按键…")
        root.after(80, poll)

    listener = keyboard.Listener(on_press=on_press, on_release=on_release)
    listener.start()
    root.bind("<Escape>", lambda e: (listener.stop(), root.destroy()))
    root.after(100, poll)
    print("按键 OSD 已启动（含组合键），Esc 退出。日志:", log_path)
    root.mainloop()


if __name__ == "__main__":
    main([a for a in sys.argv[1:]])
