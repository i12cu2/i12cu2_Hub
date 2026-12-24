# -*- coding: utf-8 -*-
"""
图片 -> TXT（Tesseract OCR）
用法: 拖放文件/文件夹到本脚本，或 python 图片OCR转文字.py 路径...
依赖: pytesseract + Pillow + 外部 tesseract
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

pyt = _ensure("pytesseract", "pytesseract")
Image = _ensure("Pillow", "PIL.Image")

# ======== CONFIG 配置区 ========
LANG = "chi_sim+eng"   # OCR 语言
DEFAULT_PATHS = [r""]
# ===============================

SRC_EXTS = ('.jpg','.jpeg','.png','.bmp','.tif','.tiff','.webp')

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
    import shutil
    if not shutil.which("tesseract"):
        print("[依赖] 未找到 tesseract，请安装并加入 PATH"); return
    files = collect(paths)
    if not files: print("[提示] 未找到图片"); return
    for src in files:
        dst = out_path(src, ".txt")
        if os.path.exists(dst): print("跳过:", os.path.basename(dst)); continue
        try:
            import io
            im = Image.open(src)
            txt = pyt.image_to_string(io.BytesIO(im.convert("RGB").tobytes() if False else open(src,"rb").read()), lang=LANG)
            open(dst, "w", encoding="utf-8").write(txt)
            print("成功:", os.path.basename(dst), "(%d 字符)" % len(txt))
        except Exception as e:
            print("失败:", os.path.basename(src), ":", e)

if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a.strip()]
    main(args if args else [p for p in DEFAULT_PATHS if p.strip()])
