# -*- coding: utf-8 -*-
"""
PDF 每页 -> OCR 文本（Tesseract）
用法: 拖放文件/文件夹到本脚本，或 python PDF图片OCR.py 路径...
依赖: PyMuPDF, pytesseract + 外部 tesseract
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

fitz = _ensure("PyMuPDF", "fitz")
pyt = _ensure("pytesseract", "pytesseract")

# ======== CONFIG 配置区 ========
LANG = "chi_sim+eng"
DPI = 200
DEFAULT_PATHS = [r""]
# ===============================

SRC_EXTS = ('.pdf',)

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
    import shutil, io
    if not shutil.which("tesseract"):
        print("[依赖] 未找到 tesseract，请安装并加入 PATH"); return
    files = collect(paths)
    if not files: print("[提示] 未找到 PDF"); return
    for src in files:
        dst = out_path(src, "_OCR.txt")
        if os.path.exists(dst): print("跳过:", os.path.basename(dst)); continue
        doc = fitz.open(src); parts = []; zoom = DPI / 72
        for i, page in enumerate(doc, 1):
            pix = page.get_pixmap(matrix=fitz.Matrix(zoom, zoom))
            txt = pyt.image_to_string(io.BytesIO(pix.tobytes("png")), lang=LANG)
            parts.append("=== 第 %d 页 ===\n%s" % (i, txt))
        open(dst, "w", encoding="utf-8").write("\n\n".join(parts))
        doc.close(); print("成功:", os.path.basename(dst))

if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a.strip()]
    main(args if args else [p for p in DEFAULT_PATHS if p.strip()])
