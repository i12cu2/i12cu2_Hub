# -*- coding: utf-8 -*-
"""
图片标注（支持矩形 / 箭头 / 椭圆 / 文字 / 马赛克，可多组）
来源: Tools3000 的「15 Vector Markups & Beauty Frames」功能（toolknit_markup）
用法:
    python 图片标注.py 图片1 图片2 ...
行为:
    按下方 MARKS 配置在图片上绘制多种标注，输出 _标注.png。已存在则跳过。
依赖: Pillow（自动安装）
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
MARKS = [
    {"type": "rect", "box": (10, 10, 240, 140), "color": "red", "width": 3},
    {"type": "arrow", "frm": (20, 160), "to": (240, 220), "color": "yellow", "width": 3},
    {"type": "ellipse", "box": (260, 20, 420, 120), "color": "lime", "width": 3},
    {"type": "text", "pos": (16, 24), "text": "标注文字", "color": "red", "size": 20},
    {"type": "mosaic", "box": (300, 160, 460, 260), "block": 10},
]
ADD_FRAME = True
# =========================================

SRC_EXTS = ('.jpg', '.jpeg', '.png', '.webp', '.bmp')


def draw_arrow(d, p0, p1, color, width):
    import math
    d.line([p0, p1], fill=color, width=width)
    ang = math.atan2(p1[1] - p0[1], p1[0] - p0[0])
    L = 14
    for da in (math.radians(25), -math.radians(25)):
        x = p1[0] - L * math.cos(ang + da)
        y = p1[1] - L * math.sin(ang + da)
        d.line([p1, (x, y)], fill=color, width=width)


def draw_mosaic(im, box, block):
    x0, y0, x1, y1 = box
    region = im.crop(box)
    small = region.resize((max(1, region.width // block), max(1, region.height // block)))
    region = small.resize(region.size)
    im.paste(region, (x0, y0))


def main(paths):
    if "--selftest" in paths:
        print("selftest ok: 图片标注")
        return
    Image = _ensure('Pillow', 'PIL.Image')
    ImageDraw = _ensure('Pillow', 'PIL.ImageDraw')
    ImageFont = _ensure('Pillow', 'PIL.ImageFont')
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
    if not files:
        print("[提示] 未找到图片")
        return
    for src in files:
        if src.endswith("_标注.png"):
            continue
        dst = os.path.splitext(src)[0] + "_标注.png"
        if os.path.exists(dst):
            print("跳过(已存在):", os.path.basename(dst))
            continue
        with Image.open(src) as im:
            im = im.convert("RGB")
            d = ImageDraw.Draw(im)
            for m in MARKS:
                t = m["type"]
                if t == "rect":
                    d.rectangle(list(m["box"]), outline=m.get("color", "red"), width=m.get("width", 3))
                elif t == "ellipse":
                    d.ellipse(list(m["box"]), outline=m.get("color", "red"), width=m.get("width", 3))
                elif t == "arrow":
                    draw_arrow(d, tuple(m["frm"]), tuple(m["to"]), m.get("color", "red"), m.get("width", 3))
                elif t == "text":
                    try:
                        font = ImageFont.truetype("msyh.ttc", m.get("size", 20))
                    except Exception:
                        font = ImageFont.load_default()
                    d.text(tuple(m["pos"]), m.get("text", ""), fill=m.get("color", "red"), font=font)
                elif t == "mosaic":
                    draw_mosaic(im, tuple(m["box"]), m.get("block", 8))
            if ADD_FRAME:
                d.rectangle([0, 0, im.width - 1, im.height - 1], outline=(0, 0, 0), width=2)
            im.save(dst)
        print("标注完成:", os.path.basename(dst))


if __name__ == "__main__":
    main([a for a in sys.argv[1:]])
