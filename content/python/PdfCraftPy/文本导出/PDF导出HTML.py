# -*- coding: utf-8 -*-
"""
PDF -> HTML（保留文本块位置，PyMuPDF）
来源: pdfcraft 工具目录 (catalog.rs) 的 "HTML web page" 功能，用 Python 重实现。
用法:
    1) 拖放 PDF/文件/文件夹到本脚本图标上
    2) 命令行: python PDF导出HTML.py 路径1 路径2 ...
    3) 双击运行: 用 CONFIG 区 DEFAULT_PATHS
依赖: PyMuPDF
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

# ======== CONFIG 配置区（按需修改） ========
# 无需配置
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

import html as _h
def main(paths):
    files=[f for f in collect(paths) if not f.endswith('_网页.html')]
    if not files: print("[提示] 未找到 PDF"); return
    for src in files:
        doc=fitz.open(src); parts=["<!DOCTYPE html><html><head><meta charset='utf-8'><style>body{font-family:sans-serif}.pg{position:relative;height:1000px;border:1px solid #ccc;margin:10px}.blk{position:absolute}</style></head><body>"]
        for page in doc:
            parts.append('<div class="pg">')
            for b in page.get_text('blocks'):
                parts.append('<div class="blk" style="left:%dpx;top:%dpx">%s</div>'%(b[0],b[1],_h.escape(b[4].strip().replace('\n','<br>'))))
            parts.append('</div>')
        parts.append('</body></html>')
        out=os.path.splitext(src)[0]+'_网页.html'
        open(out,'w',encoding='utf-8').write('\n'.join(parts)); doc.close()
        print("导出完成: "+os.path.basename(out))

if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a.strip()]
    main(args if args else [p for p in DEFAULT_PATHS if p.strip()])
