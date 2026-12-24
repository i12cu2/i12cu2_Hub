# -*- coding: utf-8 -*-
"""
文档对比（文本 diff）
来源: ToolKnit Desktop 的「文档对比」工具（toolknit_doc_diff）
用法:
    命令行: python 文档对比.py [参数...]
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
FILE_A = r'a.txt'
FILE_B = r'b.txt'
# =========================================

import difflib
def main(args):
    a = args[0] if len(args) > 0 else FILE_A
    b = args[1] if len(args) > 1 else FILE_B
    if not (os.path.isfile(a) and os.path.isfile(b)):
        print("文件不存在:", a, b); return
    la = open(a, encoding='utf-8', errors='replace').read().splitlines()
    lb = open(b, encoding='utf-8', errors='replace').read().splitlines()
    for line in difflib.unified_diff(la, lb, fromfile=a, tofile=b, lineterm=''):
        print(line)

if __name__ == "__main__":
    main([a for a in sys.argv[1:] if a.strip()])
