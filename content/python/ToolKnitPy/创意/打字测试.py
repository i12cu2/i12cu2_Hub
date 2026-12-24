# -*- coding: utf-8 -*-
"""
打字测试（终端交互）
来源: ToolKnit Desktop 的「打字测试」工具（toolknit_typing_test）
用法:
    命令行: python 打字测试.py [参数...]
    无参数运行时使用下方 CONFIG 配置区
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
        try:
            subprocess.check_call([sys.executable, "-m", "pip", "install", pkg])
            m = __import__(import_name)
            for part in import_name.split('.')[1:]:
                m = getattr(m, part)
            return m
        except Exception as e:
            print("[依赖] 安装 %s 失败: %s" % (pkg, e))
            print("请手动执行: pip install %s" % pkg)
            sys.exit(1)



# ======== CONFIG 配置区（按需修改） ========
SAMPLE = 'The quick brown fox jumps over the lazy dog.'
# =========================================

import time
def main(args):
    text = args[0] if args else SAMPLE
    print("请照打以下文本（回车结束）:")
    print(text)
    t0 = time.time()
    typed = input("> ")
    dt = time.time() - t0
    correct = sum(1 for a, b in zip(text, typed) if a == b)
    acc = correct / max(len(text), 1) * 100
    wpm = len(typed) / 5 / (dt / 60) if dt > 0 else 0
    print("用时: %.1f 秒  正确率: %.1f%%  速度: %.1f WPM" % (dt, acc, wpm))

if __name__ == "__main__":
    main([a for a in sys.argv[1:] if a.strip()])
