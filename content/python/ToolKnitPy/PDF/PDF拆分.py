# -*- coding: utf-8 -*-
"""
PDF 拆分（每页导出为单独 PDF）
来源: ToolKnit Desktop 的「PDF 文件拆分」工具（toolknit_pdf_split）
用法:
    1) 拖放一个或多个文件/文件夹到本脚本图标上
    2) 命令行: python PDF拆分.py 路径1 路径2 ...
    3) 双击运行: 使用下方 DEFAULT_PATHS 兜底路径

行为: 递归收集 PDF, 按每 N 页拆分为多个文件, 输出到源文件同目录。已存在则跳过。
依赖: pypdf（自动安装）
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

_pypdf = _ensure('pypdf')
PdfReader = _pypdf.PdfReader
PdfWriter = _pypdf.PdfWriter

# ======== CONFIG 配置区（按需修改） ========
PAGES_PER_FILE = 1   # 每个输出文件包含的页数
DEFAULT_PATHS = [r""]   # 双击运行时在此填写默认路径
# =========================================

SRC_EXTS = ('.pdf',)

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
    files = collect(paths)
    if not files:
        print("[提示] 未找到 PDF 文件"); return
    for src in files:
        reader = PdfReader(src)
        base = os.path.splitext(src)[0]
        total = len(reader.pages)
        for start in range(0, total, PAGES_PER_FILE):
            w = PdfWriter()
            for i in range(start, min(start + PAGES_PER_FILE, total)):
                w.add_page(reader.pages[i])
            dst = "%s_%d.pdf" % (base, start // PAGES_PER_FILE + 1)
            if os.path.exists(dst):
                print("跳过(已存在):", os.path.basename(dst)); continue
            with open(dst, 'wb') as fh:
                w.write(fh)
        print("拆分完成:", os.path.basename(src), "共 %d 页" % total)

if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a.strip()]
    main(args if args else [p for p in DEFAULT_PATHS if p.strip()])
