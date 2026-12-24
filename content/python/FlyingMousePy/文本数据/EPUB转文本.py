# -*- coding: utf-8 -*-
"""
EPUB -> TXT/Markdown（ebooklib）
用法:
    1) 拖放文件/文件夹到本脚本图标上
    2) 命令行: python EPUB转文本.py 路径1 路径2 ...
    3) 双击运行: 用 CONFIG 区 DEFAULT_PATHS
依赖: ebooklib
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

import re as _re, html as _h

# ======== CONFIG 配置区 ========
OUTPUT_MD = False   # True 输出 Markdown（保留标题层级）
DEFAULT_PATHS = [r""]
# ===============================

SRC_EXTS = ('.epub',)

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
    if not files: print("[提示] 未找到 EPUB"); return
    from ebooklib import epub
    for src in files:
        dst = out_path(src, ".md" if OUTPUT_MD else ".txt")
        if os.path.exists(dst): print("跳过:", os.path.basename(dst)); continue
        book = epub.read_epub(src)
        parts = []
        for item in book.get_items():
            if item.get_type() != 9: continue
            raw = item.get_content().decode("utf-8", errors="replace")
            raw = _re.sub(r"(?is)<(script|style).*?</\1>", "", raw)
            if OUTPUT_MD:
                raw = _re.sub(r"(?i)<h1[^>]*>(.*?)</h1>", r"# \1", raw)
                raw = _re.sub(r"(?i)<h2[^>]*>(.*?)</h2>", r"## \1", raw)
                raw = _re.sub(r"(?i)<h3[^>]*>(.*?)</h3>", r"### \1", raw)
            raw = _re.sub(r"<[^>]+>", " ", raw)
            parts.append(_h.unescape(raw).strip())
        txt = "\n\n".join(p for p in parts if p)
        txt = _re.sub(r"\n{3,}", "\n\n", txt)
        open(dst, "w", encoding="utf-8").write(txt)
        print("成功:", os.path.basename(dst))

if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a.strip()]
    main(args if args else [p for p in DEFAULT_PATHS if p.strip()])
