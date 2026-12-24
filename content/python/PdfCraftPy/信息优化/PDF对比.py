# -*- coding: utf-8 -*-
"""
对比两个 PDF 是否相同（页数+逐页文本，输出报告）
用法:
    1) 拖放一个或多个 PDF/文件夹到本脚本图标上
    2) 命令行: python PDF对比.py 路径1 路径2 ...
    3) 双击运行: 使用下方 CONFIG 配置区的 DEFAULT_PATHS
依赖: pypdf（自动安装）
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

_pypdf = _ensure("pypdf")
PdfReader = _pypdf.PdfReader
PdfWriter = _pypdf.PdfWriter


# ============ CONFIG 配置区（按需修改） ============
# 无需配置：拖入偶数个 PDF，按文件名排序后两两对比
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


def main(paths):
    files = sorted(set(collect(paths)))
    if len(files) < 2:
        print("[提示] 请拖入至少 2 个 PDF 进行对比"); return
    report = []
    for i in range(0, len(files) - 1, 2):
        a, b = files[i], files[i + 1]
        ra, rb = PdfReader(a), PdfReader(b)
        len_ok = len(ra.pages) == len(rb.pages)
        diffs = []
        for p in range(min(len(ra.pages), len(rb.pages))):
            ta = ra.pages[p].extract_text() or ""
            tb = rb.pages[p].extract_text() or ""
            if ta != tb: diffs.append(p + 1)
        line = "%s vs %s\n  页数: %d vs %d (%s)\n  文本不同页: %s" % (
            os.path.basename(a), os.path.basename(b),
            len(ra.pages), len(rb.pages), "一致" if len_ok else "不同",
            diffs if diffs else "无")
        report.append(line); print(line)
    out = os.path.join(os.path.dirname(files[0]), 'PDF对比报告.txt')
    with open(out, 'w', encoding='utf-8') as f: f.write("\n\n".join(report))

if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a.strip()]
    main(args if args else [p for p in DEFAULT_PATHS if p.strip()])
