# -*- coding: utf-8 -*-
"""
PDF -> 列出 AcroForm 表单字段（pypdf，输出 TXT）
来源: pdfcraft 工具目录 (catalog.rs) 的 "Field list"，用 Python 重实现。
用法: 拖放 PDF/文件到本脚本，或命令行 python PDF表单字段列表.py 路径...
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
        r=PdfReader(src); lines=["文件: "+os.path.basename(src)]
        try:
            flds=r.get_fields() or {}
            for name,f in flds.items(): lines.append("%s : %s = %s"%(name,f.get('/FT'),f.get('/V')))
        except Exception as e: lines.append("读取失败:"+str(e))
        out=os.path.splitext(src)[0]+'_表单字段.txt'
        open(out,'w',encoding='utf-8').write('\n'.join(lines))
        print("完成: "+os.path.basename(out))

if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a.strip()]
    main(args if args else [p for p in DEFAULT_PATHS if p.strip()])
