# -*- coding: utf-8 -*-
"""
TXT/MD -> PDF（reportlab）
用法:
    1) 拖放文件/文件夹到本脚本图标上
    2) 命令行: python 文本转PDF.py 路径1 路径2 ...
    3) 双击运行: 用 CONFIG 区 DEFAULT_PATHS
依赖: reportlab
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

canvas = _ensure("reportlab", "reportlab.pdfgen.canvas")
pagesize = _ensure("reportlab", "reportlab.lib.pagesizes")

# ======== CONFIG 配置区 ========
FONT_SIZE = 10
LINE_CHARS = 95
DEFAULT_PATHS = [r""]
# ===============================

SRC_EXTS = ('.txt','.md','.markdown','.log')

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
        dst = out_path(src, ".pdf")
        if os.path.exists(dst): print("跳过:", os.path.basename(dst)); continue
        c = canvas.Canvas(dst, pagesize=pagesize.A4)
        W, H = pagesize.A4; y = H - 40
        for line in open(src, encoding="utf-8", errors="replace").read().splitlines():
            for tok in ("# ", "## ", "### ", "**", "__", "`"): line = line.replace(tok, "")
            while len(line) > LINE_CHARS:
                c.drawString(40, y, line[:LINE_CHARS]); line = line[LINE_CHARS:]; y -= 14
                if y < 40: c.showPage(); y = H - 40
            c.drawString(40, y, line); y -= 14
            if y < 40: c.showPage(); y = H - 40
        c.save(); print("成功:", os.path.basename(dst))

if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a.strip()]
    main(args if args else [p for p in DEFAULT_PATHS if p.strip()])
