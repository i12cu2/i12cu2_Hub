# -*- coding: utf-8 -*-
"""
图片 -> 多尺寸 ICO（16~256px，保留透明，Pillow）
用法:
    1) 拖放文件/文件夹到本脚本图标上
    2) 命令行: python 图片转ICO多尺寸.py 路径1 路径2 ...
    3) 双击运行: 用 CONFIG 区 DEFAULT_PATHS
依赖: Pillow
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

Image = _ensure("Pillow", "PIL.Image")
ImageOps = _ensure("Pillow", "PIL.ImageOps")

# ======== CONFIG 配置区 ========
SIZES = [(16,16),(24,24),(32,32),(48,48),(64,64),(128,128),(256,256)]   # 目标尺寸
DEFAULT_PATHS = [r""]
# ===============================

SRC_EXTS = ('.jpg','.jpeg','.jfif','.jpe','.png','.webp','.gif','.avif','.tif','.tiff','.bmp','.heic','.heif','.ico','.tga','.svg','.jp2','.j2k','.jxl','.qoi','.ppm')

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
    files = collect(paths)
    if not files: print("[提示] 未找到图片"); return
    for src in files:
        dst = out_path(src, ".ico")
        if os.path.exists(dst): print("跳过:", os.path.basename(dst)); continue
        with Image.open(src) as im:
            im = ImageOps.exif_transpose(im)
            if im.mode not in ("RGBA","LA"): im = im.convert("RGBA")
            im.save(dst, "ICO", sizes=SIZES)
        print("成功:", os.path.basename(dst), "(多尺寸)")

if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a.strip()]
    main(args if args else [p for p in DEFAULT_PATHS if p.strip()])
