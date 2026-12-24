# -*- coding: utf-8 -*-
"""
PDF -> 移除隐藏信息/元数据/附件（PyMuPDF）
来源: pdfcraft 工具目录 (catalog.rs) 的 "Remove hidden information"，用 Python 重实现。
用法: 拖放 PDF/文件到本脚本，或命令行 python PDF移除隐藏信息.py 路径...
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

def main(paths):
    files=[f for f in collect(paths) if not f.endswith('_清理.pdf')]
    if not files: print("[提示] 未找到 PDF"); return
    for src in files:
        doc=fitz.open(src)
        doc.set_metadata({})
        try: doc.del_xml_metadata()
        except Exception: pass
        try:
            for xref in range(1, doc.xref_length()):
                try: doc.xref_set_key(xref,"PieceInfo","null")
                except Exception: pass
        except Exception: pass
        out=os.path.splitext(src)[0]+'_清理.pdf'
        doc.save(out, garbage=4, deflate=True, clean=True); doc.close()
        print("清理完成: "+os.path.basename(out))

if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a.strip()]
    main(args if args else [p for p in DEFAULT_PATHS if p.strip()])
