# -*- coding: utf-8 -*-
"""
PDF 提取文本（PyMuPDF）
来源: ToolKnit Desktop 的「PDF 文本提取」工具（toolknit_pdf_text）
用法:
    1) 拖放一个或多个文件/文件夹到本脚本图标上
    2) 命令行: python PDF提取文本.py 路径1 路径2 ...
    3) 双击运行: 使用下方 DEFAULT_PATHS 兜底路径

行为: 递归收集 PDF, 提取文本写入 TXT/MD, 输出到同目录。已存在则跳过。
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
OUTPUT_MD = False   # True 输出 Markdown 风格文本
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
    files = collect(paths)
    if not files:
        print("[提示] 未找到 PDF 文件"); return
    for src in files:
        ext = '.md' if OUTPUT_MD else '.txt'
        dst = os.path.splitext(src)[0] + '_文本' + ext
        if os.path.exists(dst):
            print("跳过(已存在):", os.path.basename(dst)); continue
        doc = fitz.open(src)
        parts = []
        for page in doc:
            parts.append(page.get_text())
        text = "\n\n".join(parts)
        with open(dst, 'w', encoding='utf-8') as f:
            f.write(text)
        doc.close()
        print("提取完成:", os.path.basename(dst))

if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a.strip()]
    main(args if args else [p for p in DEFAULT_PATHS if p.strip()])
