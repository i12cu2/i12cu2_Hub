# -*- coding: utf-8 -*-
"""
TXT/MD -> EPUB（ebooklib，按章节拆分）
用法:
    1) 拖放文件/文件夹到本脚本图标上
    2) 命令行: python 文本转EPUB.py 路径1 路径2 ...
    3) 双击运行: 用 CONFIG 区 DEFAULT_PATHS
依赖: ebooklib, Pillow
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

import html as _h
epub = _ensure("ebooklib", "ebooklib.epub")

# ======== CONFIG 配置区 ========
BOOK_LANG = "zh"
DEFAULT_PATHS = [r""]
# ===============================

SRC_EXTS = ('.txt','.md','.markdown')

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
    if not files: print("[提示] 未找到文本"); return
    for src in files:
        dst = out_path(src, ".epub")
        if os.path.exists(dst): print("跳过:", os.path.basename(dst)); continue
        title = os.path.splitext(os.path.basename(src))[0]
        chapters = []; cur_title = "正文"; cur = []
        for line in open(src, encoding="utf-8", errors="replace").read().splitlines():
            if line.startswith("# ") and cur:
                chapters.append((cur_title, cur)); cur_title = line[2:].strip() or "章节"; cur = []
            elif line.startswith("# "):
                cur_title = line[2:].strip() or "章节"
            else:
                cur.append(line)
        if cur or not chapters: chapters.append((cur_title, cur))
        book = epub.EpubBook(); book.set_identifier("fm-" + title)
        book.set_title(title); book.set_language(BOOK_LANG)
        items = []
        for i, (ct, lines) in enumerate(chapters):
            body = "<br/>".join(_h.escape(l) for l in lines)
            ch = epub.EpubHtml(title=ct, file_name="ch%d.xhtml" % (i+1), lang=BOOK_LANG)
            ch.content = "<html><body><h1>%s</h1><p>%s</p></body></html>" % (_h.escape(ct), body)
            book.add_item(ch); items.append(ch)
        book.toc = tuple(items)
        book.add_item(epub.EpubNcx()); book.add_item(epub.EpubNav())
        book.spine = ["nav"] + items
        epub.write_epub(dst, book)
        print("成功:", os.path.basename(dst), "(%d 章)" % len(items))

if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a.strip()]
    main(args if args else [p for p in DEFAULT_PATHS if p.strip()])
