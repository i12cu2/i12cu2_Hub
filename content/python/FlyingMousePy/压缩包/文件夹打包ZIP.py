# -*- coding: utf-8 -*-
"""
文件夹/文件 -> ZIP
用法: 拖放文件/文件夹到本脚本，或 python 文件夹打包ZIP.py 路径...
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

import zipfile as _zf

# ======== CONFIG 配置区 ========
OUTPUT_NAME = "打包.zip"
DEFAULT_PATHS = [r""]
# ===============================

SRC_EXTS = ('.zip',)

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
    items = [p.strip().strip('"') for p in paths if p.strip()]
    items = [p for p in items if os.path.exists(p)]
    if not items: print("[提示] 未找到要打包的项目"); return
    first = items[0]
    base = first if os.path.isdir(first) else os.path.dirname(first)
    dst = os.path.join(base, OUTPUT_NAME)
    if os.path.exists(dst): print("跳过:", dst); return
    with _zf.ZipFile(dst, "w", _zf.ZIP_DEFLATED) as z:
        for it in items:
            if os.path.isdir(it):
                for root, _, names in os.walk(it):
                    for n in names:
                        fp = os.path.join(root, n)
                        z.write(fp, os.path.relpath(fp, os.path.dirname(it)))
            else:
                z.write(it, os.path.basename(it))
    print("完成! %d 个项目 -> %s" % (len(items), dst))

if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a.strip()]
    main(args if args else [p for p in DEFAULT_PATHS if p.strip()])
