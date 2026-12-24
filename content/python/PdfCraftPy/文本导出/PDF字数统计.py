# -*- coding: utf-8 -*-
"""
PDF -> 统计字数/页数（输出 TXT）
来源: pdfcraft 工具目录 (catalog.rs) 的 "Word count" 功能，用 Python 重实现。
用法:
    1) 拖放 PDF/文件/文件夹到本脚本图标上
    2) 命令行: python PDF字数统计.py 路径1 路径2 ...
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

import re
def main(paths):
    files=collect(paths)
    if not files: print("[提示] 未找到 PDF"); return
    for src in files:
        doc=fitz.open(src); text=''.join(p.get_text() for p in doc)
        han=len(re.findall(r'[\u4e00-\u9fff]',text)); words=len(re.findall(r'\b\w+\b',text))
        lines=["文件: "+os.path.basename(src),"页数: %d"%len(doc),"汉字数: %d"%han,"西文词数: %d"%words,"总字符: %d"%len(text)]
        out=os.path.splitext(src)[0]+'_字数.txt'; open(out,'w',encoding='utf-8').write('\n'.join(lines))
        doc.close(); print("统计完成: "+os.path.basename(out))

if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a.strip()]
    main(args if args else [p for p in DEFAULT_PATHS if p.strip()])
