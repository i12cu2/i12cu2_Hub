# -*- coding: utf-8 -*-
"""
PDF 转 Word（文本 + python-docx）
来源: ToolKnit Desktop 的「PDF 转 Word」工具（toolknit_pdf_to_word）
用法:
    1) 拖放一个或多个文件/文件夹到本脚本图标上
    2) 命令行: python PDF转Word.py 路径1 路径2 ...
    3) 双击运行: 使用下方 DEFAULT_PATHS 兜底路径

行为: 递归收集 PDF, 提取文本按页写入 DOCX, 输出 _word.docx。已存在则跳过。注: 基础文本版, 版式保真有限。
依赖: PyMuPDF, python-docx（自动安装）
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
docx = _ensure('python-docx', 'docx')

# ======== CONFIG 配置区（按需修改） ========
# （无需配置）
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

def main(paths):
    files = [f for f in collect(paths) if not f.endswith('_word.docx')]
    if not files:
        print("[提示] 未找到 PDF 文件"); return
    for src in files:
        dst = os.path.splitext(src)[0] + '_word.docx'
        if os.path.exists(dst):
            print("跳过(已存在):", os.path.basename(dst)); continue
        doc = fitz.open(src)
        d = docx.Document()
        for i, page in enumerate(doc, 1):
            d.add_heading("第 %d 页" % i, level=2)
            for line in page.get_text().splitlines():
                if line.strip():
                    d.add_paragraph(line.strip())
        d.save(dst); doc.close()
        print("转换完成:", os.path.basename(dst))

if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a.strip()]
    main(args if args else [p for p in DEFAULT_PATHS if p.strip()])
