# -*- coding: utf-8 -*-
"""
图片 OCR 提取文字（pytesseract）
来源: ToolKnit Desktop 的「图片 OCR 改字」工具（toolknit_image_ocr）
用法:
    1) 拖放一个或多个文件/文件夹到本脚本图标上
    2) 命令行: python 图片OCR改字.py 路径1 路径2 ...
    3) 双击运行: 使用下方 DEFAULT_PATHS 兜底路径

行为: 递归收集图片, 用 Tesseract OCR 识别文字写入 TXT, 输出到同目录。已存在则跳过。
依赖: pytesseract, Pillow + 外部 tesseract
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

pyt = _ensure('pytesseract', 'pytesseract')
Image = _ensure('Pillow', 'PIL.Image')

# ======== CONFIG 配置区（按需修改） ========
LANG = 'chi_sim+eng'
DEFAULT_PATHS = [r""]   # 双击运行时在此填写默认路径
# =========================================

SRC_EXTS = ('.jpg','.jpeg','.png','.bmp','.tif','.tiff')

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
    import shutil
    if not shutil.which('tesseract'):
        print("[依赖] 未找到 tesseract，请安装并加入 PATH"); return
    files = collect(paths)
    if not files:
        print("[提示] 未找到图片"); return
    for src in files:
        dst = os.path.splitext(src)[0] + '_OCR.txt'
        if os.path.exists(dst):
            print("跳过(已存在):", os.path.basename(dst)); continue
        text = pyt.image_to_string(str(src), lang=LANG)
        with open(dst, 'w', encoding='utf-8') as f:
            f.write(text)
        print("OCR完成:", os.path.basename(dst))

if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a.strip()]
    main(args if args else [p for p in DEFAULT_PATHS if p.strip()])
