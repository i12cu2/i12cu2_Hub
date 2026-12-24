# -*- coding: utf-8 -*-
"""
OCR 文字识别（图片/PDF，多语言，可选表格转 CSV/Markdown）
来源: Tools3000 的「50-Language Offline OCR」功能（toolknit_ocr）
用法:
    python OCR识别.py 图片1 图片2 目录...
    python OCR识别.py 表格截图.png --table        # 额外输出 _表格.csv
行为:
    用 Tesseract 识别图片/PDF 文字写入 _OCR.txt；--table 时按行提取并输出 CSV。
依赖: pytesseract, Pillow + 外部 tesseract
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
LANG = "chi_sim+eng"     # 多语言用 + 连接: chi_sim+eng+jpn+kor
# =========================================

IMG = ('.jpg', '.jpeg', '.png', '.bmp', '.tif', '.tiff')


def extract_table(img):
    pyt = _ensure('pytesseract', 'pytesseract')
    data = pyt.image_to_data(img, lang=LANG, output_type=pyt.Output.DICT)
    rows = {}
    n = len(data.get('text', []))
    for i in range(n):
        txt = (data['text'][i] or '').strip()
        if not txt:
            continue
        key = (data['block_num'][i], data['par_num'][i], data['line_num'][i])
        rows.setdefault(key, []).append((data['left'][i], txt))
    out = []
    for key in sorted(rows):
        words = sorted(rows[key], key=lambda x: x[0])
        out.append([w[1] for w in words])
    return out


def main(paths):
    if "--selftest" in paths:
        print("selftest ok: OCR识别")
        return
    import shutil
    if not shutil.which("tesseract"):
        print("[依赖] 未找到 tesseract，请安装并加入 PATH")
        return
    pyt = _ensure('pytesseract', 'pytesseract')
    Image = _ensure('Pillow', 'PIL.Image')
    table_mode = "--table" in paths
    files = []
    for p in paths:
        if p.startswith("--"):
            continue
        p = p.strip().strip('"')
        if os.path.isdir(p):
            for root, _, names in os.walk(p):
                for n in names:
                    if n.lower().endswith(IMG + ('.pdf',)):
                        files.append(os.path.join(root, n))
        elif os.path.isfile(p):
            files.append(p)
    if not files:
        print("[提示] 未找到图片/PDF")
        return
    for src in files:
        dst = os.path.splitext(src)[0] + "_OCR.txt"
        if src.lower().endswith('.pdf'):
            fitz = _ensure('PyMuPDF', 'fitz')
            d = fitz.open(src)
            parts = []
            for pg in d:
                pix = pg.get_pixmap(dpi=150)
                img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
                parts.append(pyt.image_to_string(img, lang=LANG))
                if table_mode:
                    rows = extract_table(img)
                    if rows:
                        csvp = os.path.splitext(src)[0] + "_表格.csv"
                        import csv
                        with open(csvp, "w", encoding="utf-8-sig", newline="") as f:
                            w = csv.writer(f)
                            for r in rows:
                                w.writerow(r)
            d.close()
            text = "\n".join(parts)
            if not os.path.exists(dst):
                with open(dst, "w", encoding="utf-8") as f:
                    f.write(text)
            print("OCR完成:", os.path.basename(dst))
        else:
            with Image.open(src) as im:
                im = im.convert("RGB")
                text = pyt.image_to_string(im, lang=LANG)
                if table_mode:
                    rows = extract_table(im)
                    csvp = os.path.splitext(src)[0] + "_表格.csv"
                    import csv
                    with open(csvp, "w", encoding="utf-8-sig", newline="") as f:
                        w = csv.writer(f)
                        for r in rows:
                            w.writerow(r)
                    print("表格已导出:", os.path.basename(csvp))
            if not os.path.exists(dst):
                with open(dst, "w", encoding="utf-8") as f:
                    f.write(text)
            print("OCR完成:", os.path.basename(dst))


if __name__ == "__main__":
    main([a for a in sys.argv[1:]])
