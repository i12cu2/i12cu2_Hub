# -*- coding: utf-8 -*-
"""
PPTX 转 PDF（LibreOffice 或 python-pptx 文本）
来源: ToolKnit Desktop 的「PPT 转 PDF」工具（toolknit_ppt_to_pdf）
用法:
    1) 拖放一个或多个文件/文件夹到本脚本图标上
    2) 命令行: python PPT转PDF.py 路径1 路径2 ...
    3) 双击运行: 使用下方 DEFAULT_PATHS 兜底路径

行为: 递归收集 PPTX, 优先 LibreOffice 转 PDF, 否则用 python-pptx 提取文本渲染, 输出 _pdf.pdf。已存在则跳过。
依赖: PyMuPDF, python-pptx（自动安装）；LibreOffice 可选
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

fitz = _ensure('PyMuPDF', 'fitz')
pptx = _ensure('python-pptx', 'pptx')

# ======== CONFIG 配置区（按需修改） ========
USE_LIBREOFFICE = True   # True 优先用 LibreOffice（保真度高），否则用 python-pptx 渲染
DEFAULT_PATHS = [r""]   # 双击运行时在此填写默认路径
# =========================================

SRC_EXTS = ('.pptx',)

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

import shutil, subprocess
def main(paths):
    files = [f for f in collect(paths) if not f.endswith('_pdf.pdf')]
    if not files:
        print("[提示] 未找到 PPTX 文件"); return
    soffice = shutil.which('soffice') or shutil.which('libreoffice')
    for src in files:
        dst = os.path.splitext(src)[0] + '_pdf.pdf'
        if os.path.exists(dst):
            print("跳过(已存在):", os.path.basename(dst)); continue
        if USE_LIBREOFFICE and soffice:
            out_dir = os.path.dirname(src)
            subprocess.run([soffice, '--headless', '--convert-to', 'pdf', '--outdir', out_dir, src],
                           capture_output=True, timeout=180)
            gen = os.path.join(out_dir, os.path.splitext(os.path.basename(src))[0] + '.pdf')
            if os.path.exists(gen):
                os.replace(gen, dst)
                print("转换完成(LibreOffice):", os.path.basename(dst)); continue
        prs = pptx.Presentation(src)
        doc = fitz.open()
        for slide in prs.slides:
            texts = []
            for shape in slide.shapes:
                if shape.has_text_frame and shape.text_frame.text.strip():
                    texts.append(shape.text_frame.text.strip())
            page = doc.new_page(width=842, height=595)
            y = 60
            for t in texts:
                page.insert_text((40, y), t[:100], fontsize=12); y += 20
        doc.save(dst); doc.close()
        print("转换完成(基础文本版):", os.path.basename(dst))

if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a.strip()]
    main(args if args else [p for p in DEFAULT_PATHS if p.strip()])
