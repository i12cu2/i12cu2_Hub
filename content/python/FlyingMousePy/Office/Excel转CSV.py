# -*- coding: utf-8 -*-
"""
XLSX -> CSV（每个工作表一个文件）
用法: 拖放文件/文件夹到本脚本，或 python Excel转CSV.py 路径...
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
ALL_SHEETS = True   # 每个工作表单独输出
DEFAULT_PATHS = [r""]
# ===============================

SRC_EXTS = ('.xlsx','.xlsm')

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
    if not files: print("[提示] 未找到 Excel"); return
    for src in files:
        wb = openpyxl.load_workbook(src, data_only=True)
        names = wb.sheetnames if ALL_SHEETS else [wb.active.title]
        for sn in names:
            ws = wb[sn]
            suffix = ".csv" if len(wb.sheetnames) == 1 else "_%s.csv" % sn
            dst = out_path(src, suffix)
            if os.path.exists(dst): print("跳过:", os.path.basename(dst)); continue
            with open(dst, "w", newline="", encoding="utf-8-sig") as f:
                w = _csv.writer(f)
                for row in ws.iter_rows(values_only=True):
                    w.writerow(["" if v is None else v for v in row])
            print("成功:", os.path.basename(dst))
        wb.close()

if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a.strip()]
    main(args if args else [p for p in DEFAULT_PATHS if p.strip()])
