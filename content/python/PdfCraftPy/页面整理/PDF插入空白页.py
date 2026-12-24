# -*- coding: utf-8 -*-
"""
PDF -> 在指定位置插入空白页（pypdf + reportlab）
用法:
    1) 拖放一个或多个 PDF/文件夹到本脚本图标上
    2) 命令行: python PDF插入空白页.py 路径1 路径2 ...
    3) 双击运行: 使用下方 CONFIG 配置区的 DEFAULT_PATHS
依赖: pypdf, reportlab（自动安装）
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
            print("[依赖] 安装 %s 失败: %s" % (pkg, e))
            sys.exit(1)

_pypdf = _ensure("pypdf")
PdfReader = _pypdf.PdfReader
PdfWriter = _pypdf.PdfWriter
canvas = _ensure("reportlab", "reportlab.pdfgen.canvas")
pagesize = _ensure("reportlab", "reportlab.lib.pagesizes")


# ============ CONFIG 配置区（按需修改） ============
POSITION = 0   # 插入位置（0=最前，从0开始）
DEFAULT_PATHS = [r""]   # 双击运行时在此填写默认路径
# =================================================

SRC_EXTS = ('.pdf',)


def collect(paths, exts=None):
    exts = exts or SRC_EXTS
    files = []
    for p in paths:
        p = p.strip().strip('"')
        if os.path.isdir(p):
            for root, _, names in os.walk(p):
                for n in names:
                    if n.lower().endswith(exts):
                        files.append(os.path.join(root, n))
        elif os.path.isfile(p) and p.lower().endswith(exts):
            files.append(p)
    return files


def main(paths):
    files = collect(paths)
    if not files:
        print("[提示] 未找到 PDF 文件"); return
    import io
    for src in files:
        reader = PdfReader(src); writer = PdfWriter()
        blank = io.BytesIO()
        c = canvas.Canvas(blank, pagesize=pagesize.A4); c.showPage(); c.save(); blank.seek(0)
        bpage = PdfReader(blank).pages[0]
        pages = list(reader.pages)
        for i in range(len(pages) + 1):
            if i == POSITION: writer.add_page(bpage)
            if i < len(pages): writer.add_page(pages[i])
        out = os.path.splitext(src)[0] + '_插页.pdf'
        with open(out, 'wb') as fh: writer.write(fh)
        print("插页完成: " + os.path.basename(out))

if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a.strip()]
    main(args if args else [p for p in DEFAULT_PATHS if p.strip()])
