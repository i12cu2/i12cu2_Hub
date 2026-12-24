# -*- coding: utf-8 -*-
"""
PDF -> 用另一个 PDF 的第 N 页替换指定页
来源: pdfcraft 工具目录 (catalog.rs) 的 "Replace pages" 功能，用 Python 重实现。
用法:
    1) 拖放 PDF/文件/文件夹到本脚本图标上
    2) 命令行: python PDF替换页面.py 路径1 路径2 ...
    3) 双击运行: 用 CONFIG 区 DEFAULT_PATHS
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

# ======== CONFIG 配置区（按需修改） ========
REPLACER = r''   # 用作替换来源的 PDF 路径（拖 2 个 PDF 时第2个为来源）
TARGET_PAGE = 0   # 被替换页(0起)
SOURCE_PAGE = 0   # 来源页(0起)
DEFAULT_PATHS = [r""]
# =========================================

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

def main(paths):
    files=sorted(set(collect(paths)))
    if len(files)<2 and not REPLACER: print("[提示] 请拖入2个PDF，或设置 REPLACER"); return
    target=files[0]; source=REPLACER or files[1]
    r=PdfReader(target); repl=PdfReader(source); w=PdfWriter()
    for i,page in enumerate(r.pages):
        w.add_page(repl.pages[SOURCE_PAGE] if i==TARGET_PAGE else page)
    out=os.path.splitext(target)[0]+'_替换.pdf'
    with open(out,'wb') as fh: w.write(fh)
    print("替换完成: "+os.path.basename(out))

if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a.strip()]
    main(args if args else [p for p in DEFAULT_PATHS if p.strip()])
