# -*- coding: utf-8 -*-
"""
DOCX -> Markdown（标题/列表/表格）
用法: 拖放文件/文件夹到本脚本，或 python Word转Markdown.py 路径...
依赖: python-docx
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

docx = _ensure("python-docx", "docx")

# ======== CONFIG 配置区 ========
# 无需配置
DEFAULT_PATHS = [r""]
# ===============================

SRC_EXTS = ('.docx',)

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

def out_path(src, suffix):
    return os.path.splitext(src)[0] + suffix

def main(paths):
    files = collect(paths)
    if not files: print("[提示] 未找到 DOCX"); return
    for src in files:
        dst = out_path(src, ".md")
        if os.path.exists(dst): print("跳过:", os.path.basename(dst)); continue
        d = docx.Document(src); out = []
        for p in d.paragraphs:
            style = (p.style.name or "").lower()
            if "heading 1" in style: out.append("# " + p.text)
            elif "heading 2" in style: out.append("## " + p.text)
            elif "heading 3" in style: out.append("### " + p.text)
            elif "list" in style: out.append("- " + p.text)
            elif p.text.strip(): out.append(p.text)
        for t in d.tables:
            if not t.rows: continue
            out.append("")
            out.append("| " + " | ".join(c.text for c in t.rows[0].cells) + " |")
            out.append("| " + " | ".join("---" for _ in t.rows[0].cells) + " |")
            for row in t.rows[1:]:
                out.append("| " + " | ".join(c.text for c in row.cells) + " |")
        open(dst, "w", encoding="utf-8").write("\n".join(out))
        print("成功:", os.path.basename(dst))

if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a.strip()]
    main(args if args else [p for p in DEFAULT_PATHS if p.strip()])
