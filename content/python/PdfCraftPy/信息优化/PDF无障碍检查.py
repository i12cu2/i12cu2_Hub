# -*- coding: utf-8 -*-
"""
PDF -> 基础无障碍检查（标题/语言/图片替代文本，PyMuPDF）
来源: pdfcraft 工具目录 (catalog.rs) 的 "Check for accessibility"，用 Python 重实现。
用法: 拖放 PDF/文件到本脚本，或命令行 python PDF无障碍检查.py 路径...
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
    files=collect(paths)
    if not files: print("[提示] 未找到 PDF"); return
    for src in files:
        doc=fitz.open(src); md=doc.metadata or {}; lines=["文件: "+os.path.basename(src)]
        lines.append("标题: "+(md.get('title') or '(缺失)'))
        lines.append("语言: "+(md.get('language') or '(缺失)'))
        imgs=sum(len(p.get_images(full=True)) for p in doc)
        lines.append("图片数: %d (可检查替代文本)"%imgs)
        out=os.path.splitext(src)[0]+'_无障碍检查.txt'
        open(out,'w',encoding='utf-8').write('\n'.join(lines))
        doc.close(); print("完成: "+os.path.basename(out))

if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a.strip()]
    main(args if args else [p for p in DEFAULT_PATHS if p.strip()])
