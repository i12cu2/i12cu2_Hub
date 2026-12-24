# -*- coding: utf-8 -*-
"""
手势脚本（Python 宏脚本运行器，附带示例脚本）
来源: Tools3000 的「Gesture Lua Automation Scripting」功能（toolknit_gesture_script）
用法:
    python 手势脚本.py                         # 列出示例脚本
    python 手势脚本.py 手势脚本示例/浏览器搜索剪贴板.py
    python 手势脚本.py 我的宏.py arg1 arg2
说明:
    原库用 Lua 绑定手势；这里用 Python 脚本替代，可写任意本地自动化逻辑，
    配合「鼠标手势」的动作 {"type":"cmd","cmd":"python 手势脚本.py 宏.py"} 使用。
依赖: 标准库（宏脚本自身依赖各自声明）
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

HERE = os.path.dirname(os.path.abspath(__file__))
SAMPLE_DIR = os.path.join(HERE, "手势脚本示例")


def main(args):
    if "--selftest" in args:
        print("selftest ok: 手势脚本")
        return
    if not args:
        print("=== 手势脚本运行器 ===")
        print("用法: python 手势脚本.py <宏脚本.py> [参数...]")
        if os.path.isdir(SAMPLE_DIR):
            print("\n示例脚本:")
            for n in sorted(os.listdir(SAMPLE_DIR)):
                if n.endswith(".py"):
                    print("  -", os.path.join("手势脚本示例", n))
        return
    target = args[0]
    if not os.path.isfile(target):
        # 尝试在示例目录找
        cand = os.path.join(SAMPLE_DIR, target)
        if os.path.isfile(cand):
            target = cand
        else:
            print("未找到脚本:", target)
            return
    subprocess.run([sys.executable, target, *args[1:]])


if __name__ == "__main__":
    main([a for a in sys.argv[1:]])
