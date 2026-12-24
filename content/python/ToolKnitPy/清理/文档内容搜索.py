# -*- coding: utf-8 -*-
"""
文档内容搜索（在文本/文档中搜索关键词）
来源: ToolKnit Desktop 的「文档内容搜索」工具（toolknit_doc_search）
用法:
    1) 拖放一个或多个文件/文件夹到本脚本图标上
    2) 命令行: python 文档内容搜索.py 路径1 路径2 ...
    3) 双击运行: 使用下方 DEFAULT_PATHS 兜底路径

行为: 递归收集文本/文档, 搜索配置关键词, 打印命中文件与行号。
依赖: （标准库）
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
KEYWORD = '关键词'   # 搜索关键词
DEFAULT_PATHS = [r""]   # 双击运行时在此填写默认路径
# =========================================

SRC_EXTS = ('.txt','.md','.log','.csv','.json','.html')

def collect(paths):
    files = []
    for p in paths:
        p = p.strip().strip('"')
        if os.path.isdir(p):
            for root, _, names in os.walk(p):
                for n in names:
                    if n.lower().endswith(SRC_EXTS):
                        files.append(os.path.join(root, n))
        elif os.path.isfile(p) and p.lower().endswith(SRC_EXTS):
            files.append(p)
    return files

def main(paths):
    files = collect(paths)
    if not files:
        print("[提示] 未找到文档"); return
    hits = 0
    for src in files:
        try:
            text = open(src, encoding='utf-8', errors='replace').read()
        except OSError:
            continue
        if KEYWORD in text:
            lines = [i + 1 for i, l in enumerate(text.splitlines()) if KEYWORD in l]
            print("命中:", src, "行:", lines[:10])
            hits += 1
    print("共 %d 个文件包含关键词「%s」" % (hits, KEYWORD))

if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a.strip()]
    main(args if args else [p for p in DEFAULT_PATHS if p.strip()])
