# -*- coding: utf-8 -*-
"""
PDF 新建空白文件（reportlab）
来源: ToolKnit Desktop 的「PDF 编辑器（新建空白 PDF）」工具（toolknit_pdf_create）
用法:
    命令行: python PDF新建空白.py [参数...]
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

canvas = _ensure('reportlab', 'reportlab.pdfgen.canvas')
pagesize = _ensure('reportlab', 'reportlab.lib.pagesizes')

# ======== CONFIG 配置区（按需修改） ========
OUTPUT_PATH = r'空白.pdf'   # 输出路径
PAGES = 1
PAGE_SIZE = 'A4'   # A4 或 Letter
LANDSCAPE = False
# =========================================

def main(args):
    dst = args[0] if args else OUTPUT_PATH
    if os.path.exists(dst):
        print("跳过(已存在):", dst); return
    size = pagesize.A4 if PAGE_SIZE.upper() == 'A4' else pagesize.letter
    if LANDSCAPE:
        size = (size[1], size[0])
    c = canvas.Canvas(dst, pagesize=size)
    for _ in range(max(1, PAGES)):
        c.showPage()
    c.save()
    print("已创建空白 PDF:", dst, "共 %d 页" % max(1, PAGES))

if __name__ == "__main__":
    main([a for a in sys.argv[1:] if a.strip()])
