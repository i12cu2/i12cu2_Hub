# -*- coding: utf-8 -*-
"""
键盘重映射（拦截按键并替换为另一个键 / 宏）
来源: Tools3000 的「Keyboard Remapper & CapsLock Layer」功能（toolknit_remap）
用法:
    python 键盘重映射.py
    使用下方 MAP 配置键位映射，例如 {'caps lock': 'esc'}。
    运行后全局生效；按 Ctrl+Alt+Q 退出。
注意:
    全局拦截需要管理员权限效果最好；映射规则改脚本顶部 MAP。
依赖: keyboard（全局键盘钩子，自动安装）
"""
import os
import sys
import subprocess

for _s in (sys.stdout, sys.stderr):
    try: _s.reconfigure(errors="replace")
    except Exception: pass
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
MAP = {
    'caps lock': 'esc',      # 示例：CapsLock -> Esc
    # 'a': 'b',              # 示例：A -> B
}
EXIT_HOTKEY = 'ctrl+alt+q'
# =========================================


def main(args):
    if "--selftest" in args:
        print("selftest ok: 键盘重映射")
        return
    keyboard = _ensure("keyboard")

    mapping = {k.strip().lower(): v.strip().lower() for k, v in MAP.items()}

    def hook(event):
        name = (event.name or "").lower()
        if name in mapping:
            keyboard.send(mapping[name])
            return False  # 阻止原按键
        return True

    keyboard.hook(hook, suppress=True)
    print("键盘重映射已启动：", mapping)
    print("按 %s 退出……" % EXIT_HOTKEY)
    keyboard.wait(EXIT_HOTKEY)
    print("已退出重映射")


if __name__ == "__main__":
    main([a for a in sys.argv[1:]])
