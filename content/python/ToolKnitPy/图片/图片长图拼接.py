# -*- coding: utf-8 -*-
"""
图片长图拼接（纵向/横向拼接，Pillow）
来源: ToolKnit Desktop 的「图片长图拼接」工具（toolknit_image_stitch）
用法:
    1) 拖放一个或多个文件/文件夹到本脚本图标上
    2) 命令行: python 图片长图拼接.py 路径1 路径2 ...
    3) 双击运行: 使用下方 DEFAULT_PATHS 兜底路径

行为: 递归收集图片, 按配置方向拼接为一张长图, 输出到第一张图片目录。已存在则跳过。
依赖: Pillow（自动安装）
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

Image = _ensure('Pillow', 'PIL.Image')

# ======== CONFIG 配置区（按需修改） ========
DIRECTION = 'vertical'   # vertical 纵向 / horizontal 横向
OUTPUT_NAME = '拼接长图.png'
DEFAULT_PATHS = [r""]   # 双击运行时在此填写默认路径
# =========================================

SRC_EXTS = ('.jpg','.jpeg','.png','.webp','.bmp')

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
    files = sorted(set(collect(paths)))
    if len(files) < 2:
        print("[提示] 至少需要 2 张图片"); return
    dst = os.path.join(os.path.dirname(files[0]), OUTPUT_NAME)
    if os.path.exists(dst):
        print("跳过(已存在):", dst); return
    imgs = []
    for f in files:
        with Image.open(f) as im:
            imgs.append(im.convert('RGB').copy())
    if DIRECTION == 'horizontal':
        w = sum(i.width for i in imgs); h = max(i.height for i in imgs)
        out = Image.new('RGB', (w, h), 'white'); x = 0
        for i in imgs:
            out.paste(i, (x, 0)); x += i.width
    else:
        w = max(i.width for i in imgs); h = sum(i.height for i in imgs)
        out = Image.new('RGB', (w, h), 'white'); y = 0
        for i in imgs:
            out.paste(i, (0, y)); y += i.height
    out.save(dst)
    print("拼接完成: %d 张 -> %s" % (len(files), dst))

if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a.strip()]
    main(args if args else [p for p in DEFAULT_PATHS if p.strip()])
