# -*- coding: utf-8 -*-
"""
查看 PDF 页数/元数据/加密（输出 TXT）
用法: 拖放文件/文件夹到本脚本，或 python PDF信息.py 路径...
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
# 无需配置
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
        r = PdfReader(src); lines = ["文件: " + os.path.basename(src), "页数: %d" % len(r.pages),
                                     "加密: " + str(r.is_encrypted)]
        for k, v in (r.metadata or {}).items(): lines.append("%s: %s" % (k, v))
        dst = out_path(src, "_信息.txt")
        open(dst, "w", encoding="utf-8").write("\n".join(lines))
        print("\n".join(lines))

if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a.strip()]
    main(args if args else [p for p in DEFAULT_PATHS if p.strip()])
