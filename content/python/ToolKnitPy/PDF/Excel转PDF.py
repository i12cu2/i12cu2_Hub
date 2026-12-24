# -*- coding: utf-8 -*-
"""
Excel 转 PDF（openpyxl + reportlab）
来源: ToolKnit Desktop 的「Excel 转 PDF」工具（toolknit_excel_to_pdf）
用法:
    1) 拖放一个或多个文件/文件夹到本脚本图标上
    2) 命令行: python Excel转PDF.py 路径1 路径2 ...
    3) 双击运行: 使用下方 DEFAULT_PATHS 兜底路径

行为: 递归收集 Excel, 将活动工作表(或指定表)文本按行写入 PDF, 输出 _excel.pdf。已存在则跳过。
依赖: openpyxl, reportlab（自动安装）
"""
import os
import sys
import subprocess

for _s in (sys.stdout, sys.stderr):
    try: _s.reconfigure(errors="replace")
    except Exception: pass
sys.dont_write_bytecode = True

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
            print("[依赖] 安装 %s 失败: %s" % (pkg, e))
            print("请手动执行: pip install %s" % pkg)
            sys.exit(1)

openpyxl = _ensure('openpyxl')
canvas = _ensure('reportlab', 'reportlab.pdfgen.canvas')
pagesize = _ensure('reportlab', 'reportlab.lib.pagesizes')

# ======== CONFIG 配置区（按需修改） ========
SHEET = None   # None=活动工作表；也可填工作表名
DEFAULT_PATHS = [r""]   # 双击运行时在此填写默认路径
# =========================================

SRC_EXTS = ('.xlsx','.xlsm')

def collect(paths):
    files = []
    for p in paths:
        p = p.strip().strip('"')
        if os.path.isdir(p):
            for root, _, names in os.walk(p):
                for n in names:
                    if n.lower().endswith(SRC_EXTS):
                        files.append(os.path.join(root, n))
        elif os.path.isfile(p) and p.lower().endswith(SRC_EXTS):
            files.append(p)
    return files

def main(paths):
    files = [f for f in collect(paths) if not f.endswith('_excel.pdf')]
    if not files:
        print("[提示] 未找到 Excel 文件"); return
    for src in files:
        dst = os.path.splitext(src)[0] + '_excel.pdf'
        if os.path.exists(dst):
            print("跳过(已存在):", os.path.basename(dst)); continue
        wb = openpyxl.load_workbook(src, data_only=True)
        ws = wb[SHEET] if SHEET else wb.active
        c = canvas.Canvas(dst, pagesize=pagesize.A4)
        W, H = pagesize.A4; y = H - 30
        for row in ws.iter_rows(values_only=True):
            line = "\t".join("" if v is None else str(v) for v in row)
            c.drawString(20, y, line[:140]); y -= 14
            if y < 30:
                c.showPage(); y = H - 30
        c.save(); wb.close()
        print("转换完成:", os.path.basename(dst))

if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a.strip()]
    main(args if args else [p for p in DEFAULT_PATHS if p.strip()])
