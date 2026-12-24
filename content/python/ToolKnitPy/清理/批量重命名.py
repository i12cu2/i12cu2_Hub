# -*- coding: utf-8 -*-
"""
批量重命名（序号/前缀，支持预览与撤销）
来源: ToolKnit Desktop 的「批量重命名」工具（toolknit_batch_rename）
用法:
    命令行: python 批量重命名.py [参数...]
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
FOLDER = r'.'
PREFIX = 'file_'
START = 1
DRY_RUN = True   # True=只预览，False=真正重命名
# =========================================

def main(args):
    folder = args[0] if args else FOLDER
    files = sorted(f for f in os.listdir(folder) if os.path.isfile(os.path.join(folder, f)))
    plan = []
    for i, f in enumerate(files, START):
        ext = os.path.splitext(f)[1]
        new = "%s%03d%s" % (PREFIX, i, ext)
        plan.append((f, new))
    for old, new in plan:
        print(("[预览] " if DRY_RUN else "[重命名] ") + old + " -> " + new)
    if not DRY_RUN:
        for old, new in plan:
            os.rename(os.path.join(folder, old), os.path.join(folder, new))

if __name__ == "__main__":
    main([a for a in sys.argv[1:] if a.strip()])
