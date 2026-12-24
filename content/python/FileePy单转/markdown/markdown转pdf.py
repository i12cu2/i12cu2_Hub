# -*- coding: utf-8 -*-
"""
.MARKDOWN -> PDF（TXT/Markdown -> PDF（reportlab））
用法:
    1) 拖放一个或多个 .MARKDOWN 文件/文件夹到本脚本图标上
    2) 命令行: python .markdown转pdf.py 路径1 路径2 ...
    3) 双击运行: 使用下方 DEFAULT_PATHS 兜底路径

行为: 递归收集 .MARKDOWN 文件, 转为同名 .pdf, 输出到各自所在目录。
       若目标文件已存在则跳过(不覆盖)。
依赖: reportlab（自动安装）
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

canvas = _ensure("reportlab", "reportlab.pdfgen.canvas")
pagesize = _ensure("reportlab", "reportlab.lib.pagesizes")

SRC_EXTS = ('.markdown',)
DST_EXT = '.pdf'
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
    return files

def convert_one(src, dst):
    from reportlab.pdfgen import canvas as _c
    from reportlab.lib.pagesizes import A4
    c = _c.Canvas(str(dst), pagesize=A4)
    y = A4[1] - 40
    for line in open(src, encoding='utf-8', errors='replace').read().splitlines():
        for tok in ('# ', '## ', '### ', '**', '__', '`'):
            line = line.replace(tok, '')
        while len(line) > 95:
            c.drawString(40, y, line[:95]); line = line[95:]; y -= 14
            if y < 40: c.showPage(); y = A4[1] - 40
        c.drawString(40, y, line); y -= 14
        if y < 40: c.showPage(); y = A4[1] - 40
    c.save()

def main(paths):
    files = collect(paths)
    if not files:
        print("[提示] 未找到可转换的源文件")
        return
    ok = skip = fail = 0
    for f in files:
        dst = os.path.splitext(f)[0] + DST_EXT
        if os.path.abspath(dst) == os.path.abspath(f):
            skip += 1
            continue
        if os.path.exists(dst):
            print("跳过(已存在): " + os.path.basename(dst))
            skip += 1
            continue
        try:
            convert_one(f, dst)
            ok += 1
            print("成功: " + os.path.basename(f) + " -> " + os.path.basename(dst))
        except Exception as e:
            fail += 1
            print("失败: " + os.path.basename(f) + " : " + str(e))
    print("\n完成! 成功 %d, 跳过 %d, 失败 %d, 共 %d" % (ok, skip, fail, len(files)))

if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a.strip()]
    main(args if args else [p for p in DEFAULT_PATHS if p.strip()])
