# -*- coding: utf-8 -*-
"""
XLSX -> JSON（每个工作表一个数组）
用法: 拖放文件/文件夹到本脚本，或 python Excel转JSON.py 路径...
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
import json as _json

# ======== CONFIG 配置区 ========
INDENT = 2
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
        dst = out_path(src, ".json")
        if os.path.exists(dst): print("跳过:", os.path.basename(dst)); continue
        wb = openpyxl.load_workbook(src, data_only=True); data = {}
        for sn in wb.sheetnames:
            ws = wb[sn]; rows = list(ws.iter_rows(values_only=True))
            if not rows: data[sn] = []; continue
            header = [str(h) if h is not None else "col%d" % (i+1) for i, h in enumerate(rows[0])]
            data[sn] = [dict(zip(header, r)) for r in rows[1:]]
        open(dst, "w", encoding="utf-8").write(_json.dumps(data, ensure_ascii=False, indent=INDENT, default=str))
        wb.close(); print("成功:", os.path.basename(dst))

if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a.strip()]
    main(args if args else [p for p in DEFAULT_PATHS if p.strip()])
