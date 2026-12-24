# -*- coding: utf-8 -*-
"""
PDF -> 扫描页增强（去噪二值化，PyMuPDF+Pillow）
来源: pdfcraft 工具目录 (catalog.rs) 的 "Enhance scanned file"，用 Python 重实现。
用法: 拖放 PDF/文件到本脚本，或命令行 python PDF扫描增强.py 路径...
依赖: PyMuPDF, Pillow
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
Image=_ensure("Pillow","PIL.Image")


# ======== CONFIG 配置区 ========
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

import io
def main(paths):
    files=[f for f in collect(paths) if not f.endswith('_增强.pdf')]
    if not files: print("[提示] 未找到 PDF"); return
    for src in files:
        doc=fitz.open(src); new=fitz.open(); zoom=DPI/72
        for page in doc:
            pix=page.get_pixmap(matrix=fitz.Matrix(zoom,zoom))
            im=Image.open(io.BytesIO(pix.tobytes('png'))).convert('L')
            bw=im.point(lambda p: 255 if p>160 else 0)
            buf=io.BytesIO(); bw.save(buf,format='PNG')
            np=new.new_page(width=page.rect.width,height=page.rect.height)
            np.insert_image(np.rect,stream=buf.getvalue())
        out=os.path.splitext(src)[0]+'_增强.pdf'; new.save(out); new.close(); doc.close()
        print("增强完成: "+os.path.basename(out))

if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a.strip()]
    main(args if args else [p for p in DEFAULT_PATHS if p.strip()])
