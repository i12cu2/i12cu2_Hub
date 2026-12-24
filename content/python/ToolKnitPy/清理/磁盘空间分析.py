# -*- coding: utf-8 -*-
"""
磁盘空间分析（各目录占用）
来源: ToolKnit Desktop 的「磁盘空间分析」工具（toolknit_disk_space）
用法:
    命令行: python 磁盘空间分析.py [参数...]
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
ROOT = 'C:/'   # 分析根目录
OUTPUT = r'磁盘空间.txt'
# =========================================

def main(args):
    root = args[0] if args else ROOT
    out = args[1] if len(args) > 1 else OUTPUT
    sizes = {}
    for dp, dirs, files in os.walk(root):
        try:
            total = sum(os.path.getsize(os.path.join(dp, n)) for n in files if os.path.isfile(os.path.join(dp, n)))
        except OSError:
            total = 0
        rel = os.path.relpath(dp, root)
        top = rel.split(os.sep)[0] if rel != '.' else '.'
        sizes[top] = sizes.get(top, 0) + total
    items = sorted(sizes.items(), key=lambda x: -x[1])
    lines = ["%8.1f MB  %s" % (sz / 1024 / 1024, name) for name, sz in items]
    with open(out, 'w', encoding='utf-8') as f:
        f.write("\n".join(lines))
    print("\n".join(lines[:20]))
    print("... ->", out)

if __name__ == "__main__":
    main([a for a in sys.argv[1:] if a.strip()])
