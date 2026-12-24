# -*- coding: utf-8 -*-
"""
PDF 敏感信息遮盖（PyMuPDF 涂黑）
来源: ToolKnit Desktop 的「PDF 敏感信息遮盖」工具（toolknit_pdf_redact）
用法:
    1) 拖放一个或多个文件/文件夹到本脚本图标上
    2) 命令行: python PDF敏感信息遮盖.py 路径1 路径2 ...
    3) 双击运行: 使用下方 DEFAULT_PATHS 兜底路径

行为: 递归收集 PDF, 按关键词/正则匹配区域涂黑, 输出 _遮盖.pdf。已存在则跳过。
依赖: PyMuPDF（自动安装）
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

fitz = _ensure('PyMuPDF', 'fitz')

# ======== CONFIG 配置区（按需修改） ========
KEYWORDS = ['机密', '身份证', '手机号']   # 要涂黑的关键词
REGEX = r'\d{11}|\d{18}'   # 正则匹配（留空禁用）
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

import re
def main(paths):
    files = [f for f in collect(paths) if not f.endswith('_遮盖.pdf')]
    if not files:
        print("[提示] 未找到 PDF 文件"); return
    pattern = re.compile(REGEX) if REGEX else None
    for src in files:
        dst = os.path.splitext(src)[0] + '_遮盖.pdf'
        if os.path.exists(dst):
            print("跳过(已存在):", os.path.basename(dst)); continue
        doc = fitz.open(src)
        for page in doc:
            for kw in KEYWORDS:
                for rect in page.search_for(kw):
                    page.add_redact_annot(rect, fill=(0, 0, 0))
            if pattern:
                for w in page.get_text("words"):
                    if pattern.fullmatch(w[4]):
                        page.add_redact_annot(fitz.Rect(w[:4]), fill=(0, 0, 0))
            page.apply_redactions()
        doc.save(dst); doc.close()
        print("遮盖完成:", os.path.basename(dst))

if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a.strip()]
    main(args if args else [p for p in DEFAULT_PATHS if p.strip()])
