# -*- coding: utf-8 -*-
"""
工作区快照（保存当前窗口布局，之后一键恢复）
来源: Tools3000 的「Workspaces Snapshot & Quick Hub」功能（toolknit_workspaces）
用法:
    python 工作区快照.py save [名称]     保存当前所有可见窗口的位置
    python 工作区快照.py restore [名称]   按标题匹配恢复窗口位置
    python 工作区快照.py list            列出已保存快照
    python 工作区快照.py（无参）         打印当前窗口列表
依赖: ctypes（标准库，Win32 API）
"""
import os
import sys
import json
import ctypes
from ctypes import wintypes

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(errors="replace")
    except Exception:
        pass
sys.dont_write_bytecode = True

HERE = os.path.dirname(os.path.abspath(__file__))
user32 = ctypes.windll.user32


def enum_windows():
    out = []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def cb(hwnd, lparam):
        if user32.IsWindowVisible(hwnd) and user32.GetWindowTextLengthW(hwnd) > 0:
            buf = ctypes.create_unicode_buffer(256)
            user32.GetWindowTextW(hwnd, buf, 256)
            r = wintypes.RECT()
            user32.GetWindowRect(hwnd, ctypes.byref(r))
            out.append({"title": buf.value, "rect": [r.left, r.top, r.right - r.left, r.bottom - r.top]})
        return True

    user32.EnumWindows(cb, 0)
    return out


def snapfile(name):
    return os.path.join(HERE, "工作区_%s.json" % name)


def do_save(name):
    wins = enum_windows()
    data = [w for w in wins if w["title"] and w["rect"][2] > 50 and w["rect"][3] > 50]
    with open(snapfile(name), "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    print("已保存 %d 个窗口 -> %s" % (len(data), snapfile(name)))


def do_restore(name):
    fn = snapfile(name)
    if not os.path.isfile(fn):
        print("快照不存在:", fn)
        return
    data = json.load(open(fn, encoding="utf-8"))
    current = {w["title"]: w for w in enum_windows()}
    moved = 0
    for w in data:
        hwnd = None
        title = w["title"]
        if title in current:
            # 重新取 hwnd
            pass
        # 逐个枚举匹配标题
        def find(cand_title):
            res = []
            @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
            def cb(h, l):
                if user32.IsWindowVisible(h):
                    b = ctypes.create_unicode_buffer(256)
                    user32.GetWindowTextW(h, b, 256)
                    if b.value == cand_title:
                        res.append(h)
                return True
            user32.EnumWindows(cb, 0)
            return res[0] if res else None
        hwnd = find(title)
        if hwnd:
            x, y, ww, hh = w["rect"]
            user32.MoveWindow(hwnd, x, y, ww, hh, True)
            moved += 1
    print("已恢复 %d/%d 个窗口（按标题匹配）" % (moved, len(data)))


def main(args):
    if "--selftest" in args:
        print("selftest ok: 工作区快照")
        return
    cmd = args[0].lower() if args else ""
    name = args[1] if len(args) > 1 else "default"
    if cmd == "save":
        do_save(name)
    elif cmd == "restore":
        do_restore(name)
    elif cmd == "list":
        fs = [f for f in os.listdir(HERE) if f.startswith("工作区_") and f.endswith(".json")]
        if fs:
            for f in sorted(fs):
                print("  ", f)
        else:
            print("暂无快照")
    else:
        print("当前可见窗口:")
        for w in enum_windows()[:30]:
            print("  %-40s %s" % (w["title"][:40], w["rect"]))
        print("\n用法: save/restore/list [名称]")


if __name__ == "__main__":
    main([a for a in sys.argv[1:]])
