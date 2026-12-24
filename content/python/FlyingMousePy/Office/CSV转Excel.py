# -*- coding: utf-8 -*-
"""
CSV/TSV -> XLSX
用法: 拖放文件/文件夹到本脚本，或 python CSV转Excel.py 路径...
依赖: openpyxl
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

openpyxl = _ensure("openpyxl", "openpyxl")
import csv as _csv

# ======== CONFIG 配置区 ========
# 无需配置
DEFAULT_PATHS = [r""]
# ===============================

SRC_EXTS = ('.csv','.tsv')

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
    if not files: print("[提示] 未找到 CSV"); return
    for src in files:
        dst = out_path(src, ".xlsx")
        if os.path.exists(dst): print("跳过:", os.path.basename(dst)); continue
        delim = "\t" if src.lower().endswith(".tsv") else ","
        wb = openpyxl.Workbook(); ws = wb.active
        with open(src, newline="", encoding="utf-8-sig", errors="replace") as f:
            for row in _csv.reader(f, delimiter=delim): ws.append(row)
        wb.save(dst); print("成功:", os.path.basename(dst))

if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a.strip()]
    main(args if args else [p for p in DEFAULT_PATHS if p.strip()])
