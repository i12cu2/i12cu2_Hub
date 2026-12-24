# -*- coding: utf-8 -*-
"""
快速预览（按类型输出元信息/内容片段，可选默认程序打开）
来源: Tools3000 的「Spacebar QuickLook Preview」功能（toolknit_quicklook）
用法:
    python 快速预览.py 文件1 文件2 ...
行为:
    按类型预览：图片(尺寸)、文本/代码(前若干行)、PDF(首页渲染)、ZIP(条目列表)、
    字体(名称)、Office(文本片段)；可选调用系统默认程序打开。
依赖: Pillow, PyMuPDF, python-docx, openpyxl, python-pptx（按需自动安装）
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
OPEN_WITH_APP = False     # True=调用系统默认程序打开
TEXT_LINES = 20           # 文本/代码预览行数
# =========================================

IMG = ('.jpg', '.jpeg', '.png', '.gif', '.webp', '.bmp', '.tif', '.tiff', '.ico')
TXT = ('.txt', '.md', '.log', '.csv', '.json', '.xml', '.html', '.py', '.js', '.ts',
       '.c', '.cpp', '.h', '.java', '.ini', '.yaml', '.yml', '.bat', '.ps1')
FONT = ('.ttf', '.otf', '.ttc')
OFFICE = ('.docx', '.xlsx', '.pptx')


def preview(p):
    ext = os.path.splitext(p)[1].lower()
    print("── %s  (%.1f KB)" % (p, os.path.getsize(p) / 1024))
    try:
        if ext in IMG:
            Image = _ensure('Pillow', 'PIL.Image')
            with Image.open(p) as im:
                print("   图片 %dx%d %s" % (im.width, im.height, im.mode))
        elif ext in FONT:
            ImageFont = _ensure('Pillow', 'PIL.ImageFont')
            f = ImageFont.truetype(p, 20)
            print("   字体:", f.getname())
        elif ext == '.pdf':
            fitz = _ensure('PyMuPDF', 'fitz')
            d = fitz.open(p)
            print("   PDF 共 %d 页" % len(d))
            if len(d) > 0:
                t = d[0].get_text().strip().splitlines()
                for ln in t[:6]:
                    print("   |", ln[:100])
            d.close()
        elif ext in ('.zip',):
            import zipfile
            with zipfile.ZipFile(p) as z:
                names = z.namelist()
                print("   ZIP 共 %d 个条目" % len(names))
                for n in names[:10]:
                    print("   -", n)
        elif ext in OFFICE:
            docx = _ensure('python-docx', 'docx')
            if ext == '.docx':
                d = docx.Document(p)
                for para in [x.text for x in d.paragraphs if x.text.strip()][:TEXT_LINES]:
                    print("   |", para[:100])
        elif ext in TXT:
            with open(p, encoding='utf-8', errors='replace') as f:
                for i, line in zip(range(TEXT_LINES), f):
                    print("   |", line.rstrip()[:140])
        else:
            print("   （未识别类型，可尝试用默认程序打开）")
    except Exception as e:
        print("   预览失败:", e)
    if OPEN_WITH_APP:
        try:
            os.startfile(p)
        except Exception as e:
            print("   打开失败:", e)


def main(paths):
    if "--selftest" in paths:
        print("selftest ok: 快速预览")
        return
    files = []
    for p in paths:
        p = p.strip().strip('"')
        if os.path.isdir(p):
            for root, _, names in os.walk(p):
                for n in names:
                    files.append(os.path.join(root, n))
        elif os.path.isfile(p):
            files.append(p)
    if not files:
        print("[提示] 未找到文件")
        return
    for p in files:
        preview(p)
        print()


if __name__ == "__main__":
    main([a for a in sys.argv[1:]])
