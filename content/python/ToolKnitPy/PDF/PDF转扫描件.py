# -*- coding: utf-8 -*-
"""
PDF 转扫描件（图像化，PyMuPDF）
来源: ToolKnit Desktop 的「PDF 转扫描件」工具（toolknit_pdf_to_scan）
用法:
    1) 拖放一个或多个文件/文件夹到本脚本图标上
    2) 命令行: python PDF转扫描件.py 路径1 路径2 ...
    3) 双击运行: 使用下方 DEFAULT_PATHS 兜底路径

行为: 递归收集 PDF, 每页渲染为图像后重新合成 PDF（不可搜索）, 输出 _扫描件.pdf。已存在则跳过。
依赖: PyMuPDF, Pillow（自动安装）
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
Image = _ensure('Pillow', 'PIL.Image')

# ======== CONFIG 配置区（按需修改） ========
DPI = 150
GRAYSCALE = True   # True 灰度扫描感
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

import io
def main(paths):
    files = [f for f in collect(paths) if not f.endswith('_扫描件.pdf')]
    if not files:
        print("[提示] 未找到 PDF 文件"); return
    for src in files:
        dst = os.path.splitext(src)[0] + '_扫描件.pdf'
        if os.path.exists(dst):
            print("跳过(已存在):", os.path.basename(dst)); continue
        doc = fitz.open(src); new = fitz.open(); zoom = DPI / 72
        for page in doc:
            pix = page.get_pixmap(matrix=fitz.Matrix(zoom, zoom))
            im = Image.open(io.BytesIO(pix.tobytes('png')))
            if GRAYSCALE:
                im = im.convert('L')
            buf = io.BytesIO(); im.save(buf, format='PNG')
            np = new.new_page(width=page.rect.width, height=page.rect.height)
            np.insert_image(np.rect, stream=buf.getvalue())
        new.save(dst); new.close(); doc.close()
        print("转换完成:", os.path.basename(dst))

if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a.strip()]
    main(args if args else [p for p in DEFAULT_PATHS if p.strip()])
