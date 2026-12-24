# -*- coding: utf-8 -*-
"""
扫描版 PDF -> 添加可搜索文字层（Tesseract OCR）
用法:
    1) 拖放一个或多个 PDF/文件夹到本脚本图标上
    2) 命令行: python 图片PDF转文字PDF.py 路径1 路径2 ...
    3) 双击运行: 使用下方 CONFIG 配置区的 DEFAULT_PATHS
依赖: PyMuPDF, pytesseract, Pillow + 外部 tesseract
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
pyt = _ensure("pytesseract", "pytesseract")


# ============ CONFIG 配置区（按需修改） ============
LANG = 'chi_sim+eng'   # OCR 语言
DPI = 200              # 渲染分辨率
SAVE_TXT_TOO = True    # 同时导出同名 TXT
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
    import shutil, io
    if not shutil.which('tesseract'):
        print("[依赖] 未找到 tesseract 程序，请安装并加入 PATH"); return
    files = [f for f in collect(paths) if not f.endswith('_OCR.pdf')]
    if not files:
        print("[提示] 未找到 PDF 文件"); return
    for src in files:
        doc = fitz.open(src); new = fitz.open(); all_text = []; zoom = DPI / 72
        for page in doc:
            pix = page.get_pixmap(matrix=fitz.Matrix(zoom, zoom))
            txt = pyt.image_to_string(io.BytesIO(pix.tobytes("png")), lang=LANG)
            all_text.append(txt)
            np = new.new_page(width=page.rect.width, height=page.rect.height)
            np.insert_image(np.rect, pixmap=pix)
            np.insert_text((10, 30), txt, fontsize=1, color=(1, 1, 1), render_mode=3)
        out = os.path.splitext(src)[0] + '_OCR.pdf'
        new.save(out); new.close(); doc.close()
        if SAVE_TXT_TOO:
            with open(os.path.splitext(src)[0] + '_OCR.txt', 'w', encoding='utf-8') as f:
                f.write("\n\n".join(all_text))
        print("OCR完成: " + os.path.basename(out))

if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a.strip()]
    main(args if args else [p for p in DEFAULT_PATHS if p.strip()])
