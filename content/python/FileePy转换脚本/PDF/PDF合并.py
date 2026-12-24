# -*- coding: utf-8 -*-
"""
多个 PDF -> 合并成一个 PDF（pypdf，按文件名排序）
用法:
    1) 拖放多个 PDF（或含 PDF 的文件夹）到本脚本图标上
    2) 命令行: python PDF合并.py 路径1 路径2 ...
    3) 双击运行: 使用下方 DEFAULT_PATHS 兜底路径

行为: 递归收集所有 PDF, 按路径排序后合并为一个 合并.pdf,
       输出到第一个 PDF 所在目录。
依赖: pypdf（缺失时脚本自动 pip 安装）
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
            print("请手动执行: pip install %s" % pkg)
            sys.exit(1)

PDF = _ensure("pypdf", "pypdf")

SRC_EXTS = ('.pdf',)
DEFAULT_PATHS = [r""]   # 双击运行时在此填写默认路径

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
    return sorted(set(files))

def main(paths):
    files = collect(paths)
    if not files:
        print("[提示] 未找到可合并的 PDF 文件")
        return
    out_dir = os.path.dirname(files[0])
    dst = os.path.join(out_dir, '合并.pdf')
    try:
        writer = PDF.PdfWriter()
        for f in files:
            writer.append(str(f))
            print("加入: " + os.path.basename(f))
        with open(dst, 'wb') as fh:
            writer.write(fh)
        print("\n完成! 合并 %d 个 PDF -> %s" % (len(files), dst))
    except Exception as e:
        print("合并失败: " + str(e))

if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a.strip()]
    main(args if args else [p for p in DEFAULT_PATHS if p.strip()])
