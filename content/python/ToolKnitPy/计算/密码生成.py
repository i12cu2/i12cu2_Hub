# -*- coding: utf-8 -*-
"""
密码生成（安全随机）
来源: ToolKnit Desktop 的「密码生成器」工具（toolknit_password）
用法:
    命令行: python 密码生成.py [参数...]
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
LENGTH = 16
COUNT = 5
USE_SYMBOLS = True
# =========================================

import secrets, string
def main(args):
    n = int(args[0]) if args else LENGTH
    c = int(args[1]) if len(args) > 1 else COUNT
    alphabet = string.ascii_letters + string.digits + (string.punctuation if USE_SYMBOLS else '')
    for _ in range(c):
        print(''.join(secrets.choice(alphabet) for _ in range(n)))

if __name__ == "__main__":
    main([a for a in sys.argv[1:] if a.strip()])
