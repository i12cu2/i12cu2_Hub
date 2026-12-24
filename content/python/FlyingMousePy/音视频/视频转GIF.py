# -*- coding: utf-8 -*-
"""
视频 -> GIF（12fps/480px，ffmpeg）
用法: 拖放文件/文件夹到本脚本，或 python 视频转GIF.py 路径...
依赖: ffmpeg（外部）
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

import shutil
def _ffmpeg():
    p = shutil.which("ffmpeg")
    if not p:
        print("[依赖] 未找到 ffmpeg，请安装并加入 PATH"); sys.exit(1)
    return p
FFMPEG = _ffmpeg()

# ======== CONFIG 配置区 ========
FPS = 12
WIDTH = 480
DEFAULT_PATHS = [r""]
# ===============================

SRC_EXTS = ('.mp4','.mov','.mkv','.webm','.avi','.m4v','.wmv','.flv','.mts','.m2ts','.ts')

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
    import subprocess
    files = [f for f in collect(paths) if not f.lower().endswith(".gif")]
    if not files: print("[提示] 未找到视频"); return
    for src in files:
        dst = out_path(src, ".gif")
        if os.path.exists(dst): print("跳过:", os.path.basename(dst)); continue
        vf = "fps=%d,scale=%d:-1:flags=lanczos" % (FPS, WIDTH)
        subprocess.run([FFMPEG,"-y","-i",src,"-vf",vf,dst],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        print("成功:", os.path.basename(dst))

if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a.strip()]
    main(args if args else [p for p in DEFAULT_PATHS if p.strip()])
