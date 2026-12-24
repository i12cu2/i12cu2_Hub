# -*- coding: utf-8 -*-
"""
多张图片 -> 合成一个 PDF（Pillow，按文件名排序）
用法:
    1) 拖放多张图片（或含图片的文件夹）到本脚本图标上
    2) 命令行: python 图片转PDF.py 路径1 路径2 ...
    3) 双击运行: 使用下方 DEFAULT_PATHS 兜底路径

行为: 递归收集所有支持的图片, 按路径排序后合成一个 PDF,
       输出到第一个图片所在目录。
依赖: Pillow（缺失时脚本自动 pip 安装）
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
            print("请手动执行: pip install %s" % pkg)
            sys.exit(1)

Image = _ensure("Pillow", "PIL.Image")
ImageOps = _ensure("Pillow", "PIL.ImageOps")

SRC_EXTS = ('.jpg','.jpeg','.png','.webp','.bmp','.tif','.tiff',
            '.gif','.ico','.ppm','.tga','.pcx','.dds','.jp2')
DEFAULT_PATHS = [r""]   # 双击运行时在此填写默认路径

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
    return sorted(set(files))

def main(paths):
    files = collect(paths)
    if not files:
        print("[提示] 未找到可转换的图片文件")
        return
    out_dir = os.path.dirname(files[0])
    dst = os.path.join(out_dir, '图片合并.pdf')
    if os.path.exists(dst):
        print("跳过(已存在): " + dst)
        return
    images = []
    try:
        for f in files:
            with Image.open(f) as im:
                im = ImageOps.exif_transpose(im).convert('RGB')
                images.append(im.copy())
            print("加入: " + os.path.basename(f))
        images[0].save(dst, 'PDF', save_all=True, append_images=images[1:])
        print("\n完成! 合并 %d 张图片 -> %s" % (len(files), dst))
    except Exception as e:
        print("转换失败: " + str(e))

if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a.strip()]
    main(args if args else [p for p in DEFAULT_PATHS if p.strip()])
