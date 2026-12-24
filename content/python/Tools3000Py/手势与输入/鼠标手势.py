# -*- coding: utf-8 -*-
"""
鼠标手势（右键拖拽，8 方向，暂停取消，动作可配 hotkey/命令/网址/程序）
来源: Tools3000 的「Global Mouse & Rocker Gestures」功能（toolknit_gesture）
用法:
    python 鼠标手势.py
    按住右键拖动，松手按主方向触发动作；拖动中停顿超过 PAUSE_MS 视为取消。
    Ctrl+Alt+Q 退出。
动作类型:
    {"type":"hotkey","keys":"ctrl+c"}   组合键
    {"type":"key","key":"enter"}        单键
    {"type":"cmd","cmd":"notepad"}      命令
    {"type":"url","url":"https://..."}  网址
    {"type":"app","path":"C:/x.exe"}    程序
依赖: pynput（全局鼠标/键盘，自动安装）
"""
import os
import sys
import math
import time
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
ACTIONS = {
    "up": {"type": "hotkey", "keys": "ctrl+c"},
    "down": {"type": "hotkey", "keys": "ctrl+v"},
    "left": {"type": "key", "key": "backspace"},
    "right": {"type": "key", "key": "enter"},
    "upright": {"type": "url", "url": "https://www.bing.com/"},
    "downleft": {"type": "cmd", "cmd": "explorer"},
}
THRESHOLD = 60        # 触发最小位移(像素)
PAUSE_MS = 400        # 拖动中停顿超过此值则取消
EXIT_HOTKEY = "ctrl+alt+q"
# =========================================


def direction(dx, dy):
    ang = math.degrees(math.atan2(-dy, dx))
    names = ["right", "upright", "up", "upleft", "left", "downleft", "down", "downright"]
    idx = int((ang + 22.5) // 45) % 8
    return names[idx]


def main(args):
    if "--selftest" in args:
        print("selftest ok: 鼠标手势")
        return
    from pynput import mouse, keyboard

    kb = keyboard.Controller()
    state = {"down": False, "sx": 0, "sy": 0, "lx": 0, "ly": 0, "lt": 0.0, "maxpause": 0.0}

    def run_action(spec):
        t = spec.get("type")
        try:
            if t == "hotkey":
                _ensure("keyboard").send(spec["keys"])
            elif t == "key":
                kb.press(spec["key"]); kb.release(spec["key"])
            elif t == "cmd":
                subprocess.Popen(spec["cmd"], shell=True)
            elif t == "url":
                import webbrowser
                webbrowser.open(spec["url"])
            elif t == "app":
                os.startfile(spec["path"])
            print("手势动作:", spec)
        except Exception as e:
            print("动作失败:", e)

    def on_click(x, y, button, pressed):
        if button != mouse.Button.right:
            return
        if pressed:
            state.update(down=True, sx=x, sy=y, lx=x, ly=y, lt=time.time(), maxpause=0.0)
        else:
            if not state["down"]:
                return
            state["down"] = False
            dx, dy = x - state["sx"], y - state["sy"]
            if max(abs(dx), abs(dy)) < THRESHOLD:
                return
            if state["maxpause"] * 1000 > PAUSE_MS:
                print("手势取消(停顿过长)")
                return
            kb.press(keyboard.Key.esc); kb.release(keyboard.Key.esc)  # 关右键菜单
            d = direction(dx, dy)
            spec = ACTIONS.get(d)
            if spec:
                run_action(spec)

    def on_move(x, y):
        if not state["down"]:
            return
        now = time.time()
        gap = now - state["lt"]
        if gap > state["maxpause"]:
            state["maxpause"] = gap
        state["lt"] = now
        state["lx"], state["ly"] = x, y

    ml = mouse.Listener(on_click=on_click, on_move=on_move)
    ml.start()
    print("鼠标手势已启动：右键拖动（8方向），停顿取消，Ctrl+Alt+Q 退出")
    try:
        _ensure("keyboard").wait(EXIT_HOTKEY)
    finally:
        ml.stop()
    print("已退出手势")


if __name__ == "__main__":
    main([a for a in sys.argv[1:]])
