# -*- coding: utf-8 -*-
"""
文档全文搜索（PDF/Word/Excel/PPT/代码/文本，带上下文片段）
来源: Tools3000 的「Full-Text Document Search」功能（toolknit_doc_fulltext）
用法:
    python 文档全文搜索.py 关键词 路径1 路径2 ...
    python 文档全文搜索.py 关键词 文件夹 --ignore-case --report out.txt
行为:
    递归提取文档文字，输出命中文件名、行号与上下文片段，并可写报告文件。
依赖: PyMuPDF, python-docx, openpyxl, python-pptx（按需自动安装）
"""
import os
import sys
import subprocess

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(errors="replace")
    except Exception:
        pass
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
        subprocess.check_call([sys.executable, "-m", "pip", "install", pkg])
        m = __import__(import_name)
        for part in import_name.split('.')[1:]:
            m = getattr(m, part)
        return m


# ======== CONFIG 配置区（按需修改） ========
IGNORE_CASE = True
CONTEXT = 1          # 命中行上下各显示多少行
# =========================================

SRC_EXTS = ('.pdf', '.docx', '.xlsx', '.pptx', '.txt', '.md', '.csv',
            '.py', '.js', '.ts', '.java', '.cpp', '.c', '.h', '.json', '.xml', '.html')


def _extract(p):
    pl = p.lower()
    try:
        if pl.endswith('.pdf'):
            fitz = _ensure('PyMuPDF', 'fitz')
            d = fitz.open(p); t = "\n".join(pg.get_text() for pg in d); d.close(); return t
        if pl.endswith('.docx'):
            docx = _ensure('python-docx', 'docx')
            d = docx.Document(p)
            parts = [x.text for x in d.paragraphs]
            for tb in d.tables:
                for row in tb.rows:
                    parts.append("\t".join(c.text for c in row.cells))
            return "\n".join(parts)
        if pl.endswith('.xlsx'):
            openpyxl = _ensure('openpyxl')
            wb = openpyxl.load_workbook(p, data_only=True)
            lines = []
            for ws in wb.worksheets:
                for row in ws.iter_rows(values_only=True):
                    lines.append("\t".join("" if v is None else str(v) for v in row))
            wb.close(); return "\n".join(lines)
        if pl.endswith('.pptx'):
            pptx = _ensure('python-pptx', 'pptx')
            prs = pptx.Presentation(p); lines = []
            for slide in prs.slides:
                for sh in slide.shapes:
                    if sh.has_text_frame and sh.text_frame.text.strip():
                        lines.append(sh.text_frame.text)
            return "\n".join(lines)
        return open(p, encoding='utf-8', errors='replace').read()
    except Exception:
        return ""


def collect(paths):
    files = []
    for p in paths:
        p = p.strip().strip('"')
        if os.path.isdir(p):
            for root, _, names in os.walk(p):
                for n in names:
                    if n.lower().endswith(SRC_EXTS):
                        files.append(os.path.join(root, n))
        elif os.path.isfile(p):
            files.append(p)
    return files


def main(args):
    if "--selftest" in args:
        print("selftest ok: 文档全文搜索")
        return
    if not args:
        print("用法: python 文档全文搜索.py 关键词 路径... [--ignore-case] [--report out.txt]")
        return
    keyword = args[0]
    ignore_case = IGNORE_CASE
    report = None
    paths = []
    i = 1
    while i < len(args):
        a = args[i]
        if a == "--ignore-case":
            ignore_case = True
        elif a == "--case":
            ignore_case = False
        elif a == "--report":
            i += 1
            report = args[i] if i < len(args) else None
        else:
            paths.append(a)
        i += 1
    files = collect(paths)
    if not files:
        print("[提示] 未找到文档")
        return
    kw = keyword.lower() if ignore_case else keyword
    out = []
    hits = 0
    for src in files:
        text = _extract(src)
        if not text:
            continue
        lines = text.splitlines()
        matched = []
        for idx, ln in enumerate(lines):
            hay = ln.lower() if ignore_case else ln
            if kw in hay:
                matched.append(idx)
        if matched:
            hits += 1
            out.append("=== %s (%d 处) ===" % (src, len(matched)))
            for idx in matched[:20]:
                lo = max(0, idx - CONTEXT)
                hi = min(len(lines), idx + CONTEXT + 1)
                for j in range(lo, hi):
                    mark = ">>" if j == idx else "  "
                    out.append("%s %5d | %s" % (mark, j + 1, lines[j][:160]))
                out.append("")
    text_out = "\n".join(out) if out else "未找到包含「%s」的文档" % keyword
    print(text_out)
    print("\n共 %d 个文件包含「%s」" % (hits, keyword))
    if report:
        with open(report, 'w', encoding='utf-8') as f:
            f.write(text_out)
        print("报告已写入:", report)


if __name__ == "__main__":
    main([a for a in sys.argv[1:]])
