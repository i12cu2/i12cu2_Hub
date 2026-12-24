# -*- coding: utf-8 -*-
"""
TXT/HTML -> Markdown（html2text / 直拷）
用法:
    1) 拖放文件/文件夹到本脚本图标上
    2) 命令行: python 文本转Markdown.py 路径1 路径2 ...
    3) 双击运行: 用 CONFIG 区 DEFAULT_PATHS
依赖: html2text
"""
import os
import sys
import subprocess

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
            print("[依赖] 安装 %s 失败: %s" % (pkg, e)); sys.exit(1)

import re as _re

# ======== CONFIG 配置区 ========
# 无需配置
DEFAULT_PATHS = [r""]
# ===============================

SRC_EXTS = ('.txt','.html','.htm')

def collect(paths, exts=None):
    exts = exts or SRC_EXTS
    files = []
    for p in paths:
        p = p.strip().strip('"')
        if os.path.isdir(p):
            for root, _, names in os.walk(p):
                for n in names:
                    if n.lower().endswith(exts): files.append(os.path.join(root, n))
        elif os.path.isfile(p) and p.lower().endswith(exts):
            files.append(p)
    return files

def out_path(src, suffix):
    return os.path.splitext(src)[0] + suffix

def main(paths):
    files = collect(paths)
    if not files: print("[提示] 未找到文件"); return
    for src in files:
        dst = out_path(src, ".md")
        if os.path.exists(dst): print("跳过:", os.path.basename(dst)); continue
        raw = open(src, encoding="utf-8", errors="replace").read()
        if src.lower().endswith((".html", ".htm")):
            h2t = _ensure("html2text", "html2text")
            h = h2t.HTML2Text(); h.body_width = 0; h.ignore_links = False
            md = h.handle(raw)
        else:
            md = raw
        open(dst, "w", encoding="utf-8").write(_re.sub(r"\n{3,}", "\n\n", md))
        print("成功:", os.path.basename(dst))

if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a.strip()]
    main(args if args else [p for p in DEFAULT_PATHS if p.strip()])
