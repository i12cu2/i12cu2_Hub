# -*- coding: utf-8 -*-
"""
文件快速搜索（按名称递归）
来源: ToolKnit Desktop 的「文件快速搜索」工具（toolknit_file_search）
用法:
    命令行: python 文件快速搜索.py [参数...]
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
ROOT = 'D:/'   # 搜索根目录
KEYWORD = '关键词'   # 文件名关键词
OUTPUT = r'搜索结果.txt'
# =========================================

def main(args):
    root = args[0] if len(args) > 0 else ROOT
    kw = args[1] if len(args) > 1 else KEYWORD
    out = args[2] if len(args) > 2 else OUTPUT
    hits = []
    for dp, dirs, files in os.walk(root):
        for n in files:
            if kw.lower() in n.lower():
                hits.append(os.path.join(dp, n))
    with open(out, 'w', encoding='utf-8') as f:
        f.write("\n".join(hits))
    print("找到 %d 个文件 -> %s" % (len(hits), out))

if __name__ == "__main__":
    main([a for a in sys.argv[1:] if a.strip()])
