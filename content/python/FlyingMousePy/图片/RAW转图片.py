# -*- coding: utf-8 -*-
"""
相机 RAW -> PNG/JPG（rawpy）
用法:
    1) 拖放文件/文件夹到本脚本图标上
    2) 命令行: python RAW转图片.py 路径1 路径2 ...
    3) 双击运行: 用 CONFIG 区 DEFAULT_PATHS
依赖: rawpy, Pillow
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

import numpy as np
rawpy = _ensure("rawpy", "rawpy")
Image = _ensure("Pillow", "PIL.Image")

# ======== CONFIG 配置区 ========
OUTPUT_FORMAT = "PNG"
DEFAULT_PATHS = [r""]
# ===============================

SRC_EXTS = ('.cr2','.cr3','.crw','.nef','.arw','.dng','.raf','.rw2','.orf','.pef','.srw','.3fr','.erf','.fff','.iiq','.kdc','.mef','.mrw','.x3f')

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
    if not files: print("[提示] 未找到 RAW"); return
    for src in files:
        ext = ".png" if OUTPUT_FORMAT == "PNG" else ".jpg"
        dst = out_path(src, ext)
        if os.path.exists(dst): print("跳过:", os.path.basename(dst)); continue
        try:
            with rawpy.imread(src) as raw:
                rgb = raw.postprocess()
            im = Image.fromarray(rgb)
            im.save(dst, OUTPUT_FORMAT)
            print("成功:", os.path.basename(dst))
        except Exception as e:
            print("失败:", os.path.basename(src), ":", e)

if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a.strip()]
    main(args if args else [p for p in DEFAULT_PATHS if p.strip()])
