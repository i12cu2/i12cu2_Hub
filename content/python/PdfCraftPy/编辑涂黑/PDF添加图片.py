# -*- coding: utf-8 -*-
"""
PDF -> 在指定页添加图片（PyMuPDF）
来源: pdfcraft 工具目录 (catalog.rs) 的 "Image"，用 Python 重实现。
用法: 拖放 PDF/文件到本脚本，或命令行 python PDF添加图片.py 路径...
依赖: PyMuPDF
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

# ======== CONFIG 配置区 ========
IMAGE = r''   # 要插入的图片路径（也可拖入：第1个PDF + 图片）
X = Y = 72
W = H = 200
PAGE = 1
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

def main(paths):
    imgs=collect(paths,('.png','.jpg','.jpeg','.bmp','.tif','.tiff'))
    pdfs=[f for f in collect(paths,('.pdf',)) if not f.endswith('_加图.pdf')]
    img=IMAGE or (imgs[0] if imgs else '')
    if not img: print("[提示] 请设置 IMAGE 或拖入图片"); return
    for src in pdfs:
        doc=fitz.open(src)
        if 1<=PAGE<=len(doc):
            doc[PAGE-1].insert_image(fitz.Rect(X,Y,X+W,Y+H), filename=img)
        out=os.path.splitext(src)[0]+'_加图.pdf'; doc.save(out); doc.close()
        print("完成: "+os.path.basename(out))

if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a.strip()]
    main(args if args else [p for p in DEFAULT_PATHS if p.strip()])
