# -*- coding: utf-8 -*-
"""
PDF -> 按每 N 页拆分
用法: 拖放文件/文件夹到本脚本，或 python PDF拆分.py 路径...
依赖: pypdf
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

_pypdf = _ensure("pypdf")
PdfReader = _pypdf.PdfReader
PdfWriter = _pypdf.PdfWriter

# ======== CONFIG 配置区 ========
EVERY_N = 1   # 每 N 页一个文件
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

def out_path(src, suffix):
    return os.path.splitext(src)[0] + suffix

def main(paths):
    files = collect(paths)
    if not files: print("[提示] 未找到 PDF"); return
    for src in files:
        r = PdfReader(src); base = os.path.splitext(src)[0]
        for start in range(0, len(r.pages), EVERY_N):
            w = PdfWriter()
            for i in range(start, min(start+EVERY_N, len(r.pages))): w.add_page(r.pages[i])
            dst = "%s_%d.pdf" % (base, start//EVERY_N + 1)
            with open(dst, "wb") as fh: w.write(fh)
        print("成功:", os.path.basename(src))

if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a.strip()]
    main(args if args else [p for p in DEFAULT_PATHS if p.strip()])
