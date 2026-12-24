# -*- coding: utf-8 -*-
"""
PDF 解密（pypdf）
来源: ToolKnit Desktop 的「PDF 解密」工具（toolknit_pdf_decrypt）
用法:
    1) 拖放一个或多个文件/文件夹到本脚本图标上
    2) 命令行: python PDF解密.py 路径1 路径2 ...
    3) 双击运行: 使用下方 DEFAULT_PATHS 兜底路径

行为: 递归收集 PDF, 用配置密码解密, 输出 _解密.pdf。已存在则跳过。
依赖: pypdf（自动安装）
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

_pypdf = _ensure('pypdf')
PdfReader = _pypdf.PdfReader
PdfWriter = _pypdf.PdfWriter

# ======== CONFIG 配置区（按需修改） ========
PASSWORD = '12345678'   # 原打开密码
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
    files = [f for f in collect(paths) if not f.endswith('_解密.pdf')]
    if not files:
        print("[提示] 未找到 PDF 文件"); return
    for src in files:
        dst = os.path.splitext(src)[0] + '_解密.pdf'
        if os.path.exists(dst):
            print("跳过(已存在):", os.path.basename(dst)); continue
        try:
            reader = PdfReader(src)
            if reader.is_encrypted:
                reader.decrypt(PASSWORD)
            writer = PdfWriter()
            for page in reader.pages:
                writer.add_page(page)
            with open(dst, 'wb') as fh:
                writer.write(fh)
            print("解密完成:", os.path.basename(dst))
        except Exception as e:
            print("失败:", os.path.basename(src), ":", e)

if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a.strip()]
    main(args if args else [p for p in DEFAULT_PATHS if p.strip()])
