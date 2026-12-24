# -*- coding: utf-8 -*-
"""
PDF -> 附加快捷附件文件（PyMuPDF）
来源: pdfcraft 工具目录 (catalog.rs) 的 "Attach file"，用 Python 重实现。
用法: 拖放 PDF/文件到本脚本，或命令行 python PDF附加文件.py 路径...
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
ATTACH = r''   # 要附加的文件路径
DESC = 'attachment'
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
    others=collect(paths,('.txt','.zip','.docx','.pdf','.png'))
    pdfs=[f for f in collect(paths,('.pdf',)) if not f.endswith('_附件.pdf')]
    att=ATTACH or (others[0] if others else '')
    if not att or not os.path.isfile(att): print("[提示] 请设置 ATTACH 或拖入附件文件"); return
    for src in pdfs:
        doc=fitz.open(src)
        doc.embfile_add(os.path.basename(att), open(att,'rb').read(), filename=os.path.basename(att), desc=DESC)
        out=os.path.splitext(src)[0]+'_附件.pdf'; doc.save(out); doc.close()
        print("完成: "+os.path.basename(out))

if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a.strip()]
    main(args if args else [p for p in DEFAULT_PATHS if p.strip()])
