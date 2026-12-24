# -*- coding: utf-8 -*-
"""
TAR/GZ/BZ2/XZ -> 解压
用法: 拖放文件/文件夹到本脚本，或 python 解压TAR.py 路径...
依赖: 无（标准库）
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

import tarfile as _tf

# ======== CONFIG 配置区 ========
# 无需配置
DEFAULT_PATHS = [r""]
# ===============================

SRC_EXTS = ('.tar','.gz','.tgz','.bz2','.xz')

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
    if not files: print("[提示] 未找到 TAR 类文件"); return
    for src in files:
        out = out_path(src, "")
        os.makedirs(out, exist_ok=True)
        try:
            with _tf.open(src) as t:
                root = os.path.abspath(out)
                for m in t.getmembers():
                    if os.path.abspath(os.path.join(out, m.name)).startswith(root):
                        t.extract(m, out)
            print("成功解压:", os.path.basename(src))
        except Exception as e:
            print("失败:", os.path.basename(src), ":", e)

if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a.strip()]
    main(args if args else [p for p in DEFAULT_PATHS if p.strip()])
