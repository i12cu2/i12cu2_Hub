# -*- coding: utf-8 -*-
"""
PDF -> 每页添加文字水印（PyMuPDF）
用法:
    1) 拖放一个或多个 PDF/文件夹到本脚本图标上
    2) 命令行: python PDF加水印.py 路径1 路径2 ...
    3) 双击运行: 使用下方 CONFIG 配置区的 DEFAULT_PATHS
依赖: PyMuPDF（自动安装）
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

fitz = _ensure("PyMuPDF", "fitz")


# ============ CONFIG 配置区（按需修改） ============
WATERMARK_TEXT = 'DRAFT'   # 水印文字
FONT_SIZE = 60
COLOR = (0.8, 0.8, 0.8)    # RGB 0~1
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
    files = [f for f in collect(paths) if not f.endswith('_水印.pdf')]
    if not files:
        print("[提示] 未找到 PDF 文件"); return
    for src in files:
        doc = fitz.open(src)
        for page in doc:
            r = page.rect
            # 用 morph 做 45 度旋转（insert_text 的 rotate 只支持 90 的倍数）
            pivot = fitz.Point(r.width * 0.3, r.height / 2)
            morph = (pivot, fitz.Matrix(45))
            page.insert_text(pivot, WATERMARK_TEXT,
                             fontsize=FONT_SIZE, color=COLOR, morph=morph, overlay=True)
        out = os.path.splitext(src)[0] + '_水印.pdf'
        doc.save(out); doc.close(); print("水印完成: " + os.path.basename(out))

if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a.strip()]
    main(args if args else [p for p in DEFAULT_PATHS if p.strip()])
