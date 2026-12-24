# -*- coding: utf-8 -*-
"""
PDF -> 提取指定页码范围到新文件（pypdf）
用法:
    1) 拖放一个或多个 PDF/文件夹到本脚本图标上
    2) 命令行: python 提取页面.py 路径1 路径2 ...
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
PAGES = '1,3,5-8'   # 要提取的页码，如 '1,3,5-8'；留空表示提取全部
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


def parse_pages(spec, total):
    if not spec.strip(): return list(range(total))
    result = []
    for part in spec.split(','):
        part = part.strip()
        if '-' in part:
            a, b = part.split('-', 1)
            result.extend(range(int(a) - 1, int(b)))
        elif part.isdigit():
            result.append(int(part) - 1)
    return [i for i in result if 0 <= i < total]

def main(paths):
    files = collect(paths)
    if not files:
        print("[提示] 未找到 PDF 文件"); return
    for src in files:
        reader = PdfReader(src)
        indices = parse_pages(PAGES, len(reader.pages))
        writer = PdfWriter()
        for i in indices: writer.add_page(reader.pages[i])
        out = os.path.splitext(src)[0] + '_提取.pdf'
        with open(out, 'wb') as fh: writer.write(fh)
        print("提取完成: " + os.path.basename(out))

if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a.strip()]
    main(args if args else [p for p in DEFAULT_PATHS if p.strip()])
