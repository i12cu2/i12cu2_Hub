# -*- coding: utf-8 -*-
"""
PDF -> 设置页面标签样式（pypdf，罗马/阿拉伯数字）
来源: pdfcraft 工具目录 (catalog.rs) 的 "Page labels" 功能，用 Python 重实现。
用法:
    1) 拖放 PDF/文件/文件夹到本脚本图标上
    2) 命令行: python PDF设置页面标签.py 路径1 路径2 ...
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
LABEL_PREFIX = 'Page '   # 标签前缀
STYLE = '/D'   # /D 阿拉伯 /r 小写罗马 /R 大写罗马 /a /A 字母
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
    files=[f for f in collect(paths) if not f.endswith('_标签.pdf')]
    if not files: print("[提示] 未找到 PDF"); return
    for src in files:
        r=PdfReader(src); w=PdfWriter(); w.append(r)
        try: w.set_page_label(0, LABEL_PREFIX, STYLE)
        except Exception as e: print("  标签设置提示:",e)
        out=os.path.splitext(src)[0]+'_标签.pdf'
        with open(out,'wb') as fh: w.write(fh)
        print("标签完成: "+os.path.basename(out))

if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a.strip()]
    main(args if args else [p for p in DEFAULT_PATHS if p.strip()])
