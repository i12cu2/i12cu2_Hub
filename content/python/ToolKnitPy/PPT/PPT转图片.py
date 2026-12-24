# -*- coding: utf-8 -*-
"""
PPTX 转图片（每页一张 PNG）
来源: ToolKnit Desktop 的「PPT 转图片」工具（toolknit_ppt_to_image）
用法:
    1) 拖放一个或多个文件/文件夹到本脚本图标上
    2) 命令行: python PPT转图片.py 路径1 路径2 ...
    3) 双击运行: 使用下方 DEFAULT_PATHS 兜底路径

行为: 递归收集 PPTX, 优先 LibreOffice 渲染为 PDF 后转 PNG, 否则用 python-pptx 文本渲染, 输出 第N页.png。已存在则跳过。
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
DPI = 150
USE_LIBREOFFICE = True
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
    files = collect(paths)
    if not files:
        print("[提示] 未找到 PPTX 文件"); return
    soffice = shutil.which('soffice') or shutil.which('libreoffice')
    for src in files:
        base = os.path.splitext(src)[0]
        pdf = base + '_tmp_render.pdf'
        if USE_LIBREOFFICE and soffice:
            out_dir = os.path.dirname(src)
            subprocess.run([soffice, '--headless', '--convert-to', 'pdf', '--outdir', out_dir, src],
                           capture_output=True, timeout=180)
            gen = os.path.join(out_dir, os.path.splitext(os.path.basename(src))[0] + '.pdf')
            if os.path.exists(gen):
                os.replace(gen, pdf)
        if os.path.exists(pdf):
            doc = fitz.open(pdf); zoom = DPI / 72
            for i, page in enumerate(doc, 1):
                dst = "%s_第%d页.png" % (base, i)
                if os.path.exists(dst): continue
                page.get_pixmap(matrix=fitz.Matrix(zoom, zoom)).save(dst)
            doc.close(); os.remove(pdf)
            print("转换完成:", os.path.basename(src)); continue
        # 兜底：用 python-pptx 提取文本生成图片
        prs = pptx.Presentation(src)
        from PIL import Image, ImageDraw
        for i, slide in enumerate(prs.slides, 1):
            dst = "%s_第%d页.png" % (base, i)
            if os.path.exists(dst): continue
            texts = [s.text_frame.text for s in slide.shapes if s.has_text_frame and s.text_frame.text.strip()]
            img = Image.new('RGB', (1280, 720), 'white'); d = ImageDraw.Draw(img)
            y = 40
            for t in texts:
                d.text((40, y), t[:80], fill='black'); y += 24
            img.save(dst)
        print("转换完成(基础版):", os.path.basename(src))

if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a.strip()]
    main(args if args else [p for p in DEFAULT_PATHS if p.strip()])
