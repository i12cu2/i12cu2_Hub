# -*- coding: utf-8 -*-
"""
PDF -> XLSX（智能表格提取，按行块划分）
用法: 拖放文件/文件夹到本脚本，或 python PDF转XLSX.py 路径...
依赖: PyMuPDF, openpyxl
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

fitz = _ensure("PyMuPDF", "fitz")
openpyxl = _ensure("openpyxl", "openpyxl")

# ======== CONFIG 配置区 ========
ROW_TOLERANCE = 3   # 同一行 y 坐标容差(px)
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
        dst = out_path(src, ".xlsx")
        if os.path.exists(dst): print("跳过:", os.path.basename(dst)); continue
        doc = fitz.open(src)
        wb = openpyxl.Workbook()
        wb.remove(wb.active)   # 移除默认表，按页建表
        for pno, page in enumerate(doc, 1):
            words = page.get_text("words")
            if not words: continue
            rows = []
            for w in sorted(words, key=lambda x: (round(x[1]), x[0])):
                y0, text = w[1], w[4]
                if rows and abs(rows[-1][0] - y0) <= ROW_TOLERANCE:
                    rows[-1][1].append(text)
                else:
                    rows.append([y0, [text]])
            ws = wb.create_sheet("Page%d" % pno)
            for r, (_y, cells) in enumerate(rows, 1):
                for c, txt in enumerate(cells, 1):
                    ws.cell(row=r, column=c, value=txt)
        if not wb.sheetnames:
            wb.create_sheet("Empty")
        wb.save(dst)
        doc.close()
        print("成功:", os.path.basename(dst))

if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a.strip()]
    main(args if args else [p for p in DEFAULT_PATHS if p.strip()])
