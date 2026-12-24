# -*- coding: utf-8 -*-
"""
图片智能颜色替换（Pillow）
来源: ToolKnit Desktop 的「图片智能颜色替换」工具（toolknit_image_color_replace）
用法:
    1) 拖放一个或多个文件/文件夹到本脚本图标上
    2) 命令行: python 图片颜色替换.py 路径1 路径2 ...
    3) 双击运行: 使用下方 DEFAULT_PATHS 兜底路径

行为: 递归收集图片, 将指定颜色(容差内)替换为目标颜色, 输出 _换色.png。已存在则跳过。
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
SRC_COLOR = (255, 0, 0)   # 源颜色 RGB
DST_COLOR = (0, 128, 255)   # 目标颜色 RGB
TOLERANCE = 40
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

import numpy as np
def main(paths):
    files = [f for f in collect(paths) if not f.endswith('_换色.png')]
    if not files:
        print("[提示] 未找到图片"); return
    for src in files:
        dst = os.path.splitext(src)[0] + '_换色.png'
        if os.path.exists(dst):
            print("跳过(已存在):", os.path.basename(dst)); continue
        with Image.open(src) as im:
            im = im.convert('RGBA')
            arr = np.array(im)
            r, g, b = arr[:, :, 0].astype(int), arr[:, :, 1].astype(int), arr[:, :, 2].astype(int)
            sr, sg, sb = SRC_COLOR
            mask = (abs(r - sr) <= TOLERANCE) & (abs(g - sg) <= TOLERANCE) & (abs(b - sb) <= TOLERANCE)
            arr[mask, 0] = DST_COLOR[0]; arr[mask, 1] = DST_COLOR[1]; arr[mask, 2] = DST_COLOR[2]
            Image.fromarray(arr).save(dst, 'PNG')
        print("替换完成:", os.path.basename(dst))

if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a.strip()]
    main(args if args else [p for p in DEFAULT_PATHS if p.strip()])
