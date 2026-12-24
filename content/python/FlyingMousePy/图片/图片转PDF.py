# -*- coding: utf-8 -*-
"""
多张图片 -> 合成一个 PDF（Pillow，按文件名排序）
用法:
    1) 拖放文件/文件夹到本脚本图标上
    2) 命令行: python 图片转PDF.py 路径1 路径2 ...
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
OUTPUT_NAME = "图片合并.pdf"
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
    files = sorted(set(collect(paths)))
    if not files: print("[提示] 未找到图片"); return
    dst = os.path.join(os.path.dirname(files[0]), OUTPUT_NAME)
    if os.path.exists(dst): print("跳过(已存在):", dst); return
    imgs = []
    for f in files:
        with Image.open(f) as im:
            imgs.append(ImageOps.exif_transpose(im).convert("RGB").copy())
        print("加入:", os.path.basename(f))
    imgs[0].save(dst, "PDF", save_all=True, append_images=imgs[1:])
    print("完成! %d 张图片 -> %s" % (len(files), dst))

if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a.strip()]
    main(args if args else [p for p in DEFAULT_PATHS if p.strip()])
