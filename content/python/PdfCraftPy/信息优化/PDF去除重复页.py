# -*- coding: utf-8 -*-
"""
PDF -> 删除内容重复/空白页（PyMuPDF 图像哈希）
用法:
    1) 拖放一个或多个 PDF/文件夹到本脚本图标上
    2) 命令行: python PDF去除重复页.py 路径1 路径2 ...
    3) 双击运行: 使用下方 CONFIG 配置区的 DEFAULT_PATHS
依赖: PyMuPDF（自动安装）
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
            print("[依赖] 安装 %s 失败: %s" % (pkg, e))
            sys.exit(1)

fitz = _ensure("PyMuPDF", "fitz")


# ============ CONFIG 配置区（按需修改） ============
# 无需配置：按页内容哈希去重
DEFAULT_PATHS = [r""]   # 双击运行时在此填写默认路径
# =================================================

SRC_EXTS = ('.pdf',)


def collect(paths, exts=None):
    exts = exts or SRC_EXTS
    files = []
    for p in paths:
        p = p.strip().strip('"')
        if os.path.isdir(p):
            for root, _, names in os.walk(p):
                for n in names:
                    if n.lower().endswith(exts):
                        files.append(os.path.join(root, n))
        elif os.path.isfile(p) and p.lower().endswith(exts):
            files.append(p)
    return files


import hashlib
def main(paths):
    files = [f for f in collect(paths) if not f.endswith('_去重.pdf')]
    if not files:
        print("[提示] 未找到 PDF 文件"); return
    for src in files:
        doc = fitz.open(src); new = fitz.open(); seen = set(); removed = 0
        for page in doc:
            pix = page.get_pixmap(matrix=fitz.Matrix(0.5, 0.5))
            h = hashlib.md5(pix.samples).hexdigest()
            if h in seen:
                removed += 1; continue
            seen.add(h); new.insert_pdf(doc, from_page=page.number, to_page=page.number)
        out = os.path.splitext(src)[0] + '_去重.pdf'
        new.save(out); new.close(); doc.close()
        print("去重完成: " + os.path.basename(out) + " (删除 %d 页)" % removed)

if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a.strip()]
    main(args if args else [p for p in DEFAULT_PATHS if p.strip()])
