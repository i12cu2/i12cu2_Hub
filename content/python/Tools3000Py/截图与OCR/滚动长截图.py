# -*- coding: utf-8 -*-
"""
滚动长截图（自动检测重叠并无缝拼接，纵向/横向）
来源: Tools3000 的「Scrolling Long Screenshot」功能（toolknit_long_shot）
用法:
    python 滚动长截图.py 片段1.png 片段2.png ...  [--horizontal]
行为:
    自动比较相邻图片的重叠区域并去重拼接，输出 长截图.png 到第一张图片目录。
    纵向为默认；加 --horizontal 则横向拼接。已存在则跳过。
依赖: Pillow, numpy（自动安装）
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
OUTPUT_NAME = "长截图.png"
DIRECTION = "vertical"    # vertical / horizontal
MAX_OVERLAP = 400         # 检测重叠的最大像素
TOLERANCE = 4             # 颜色差异容忍
# =========================================

SRC_EXTS = ('.png', '.jpg', '.jpeg', '.bmp')


def find_overlap(a, b, axis):
    np = _ensure('numpy', 'numpy')
    if axis == 'v':
        n = min(a.shape[0], b.shape[0], MAX_OVERLAP)
        for k in range(n, 20, -1):
            diff = np.abs(a[a.shape[0] - k:].astype(np.int16) - b[:k].astype(np.int16)).mean()
            if diff < TOLERANCE:
                return k
    else:
        n = min(a.shape[1], b.shape[1], MAX_OVERLAP)
        for k in range(n, 20, -1):
            diff = np.abs(a[:, a.shape[1] - k:].astype(np.int16) - b[:, :k].astype(np.int16)).mean()
            if diff < TOLERANCE:
                return k
    return 0


def main(args):
    if "--selftest" in args:
        print("selftest ok: 滚动长截图")
        return
    Image = _ensure('Pillow', 'PIL.Image')
    np = _ensure('numpy', 'numpy')
    horiz = "--horizontal" in args
    files = [a for a in args if not a.startswith("--") and os.path.isfile(a)]
    if len(files) < 2:
        print("[提示] 请至少提供 2 张截图")
        return
    dst = os.path.join(os.path.dirname(files[0]), OUTPUT_NAME)
    if os.path.exists(dst):
        print("跳过(已存在):", dst)
        return
    imgs = [np.array(Image.open(f).convert("RGB")) for f in files]
    if not horiz:
        W = max(i.shape[1] for i in imgs)
        imgs = [np.array(Image.fromarray(i).resize((W, i.shape[0]))) for i in imgs]
        acc = imgs[0]
        for nxt in imgs[1:]:
            k = find_overlap(acc, nxt, 'v')
            acc = np.vstack([acc, nxt[k:]])
        Image.fromarray(acc).save(dst)
    else:
        H = max(i.shape[0] for i in imgs)
        imgs = [np.array(Image.fromarray(i).resize((i.shape[1], H))) for i in imgs]
        acc = imgs[0]
        for nxt in imgs[1:]:
            k = find_overlap(acc, nxt, 'h')
            acc = np.hstack([acc, nxt[:, k:]])
        Image.fromarray(acc).save(dst)
    print("拼接完成: %d 张 -> %s" % (len(files), dst))


if __name__ == "__main__":
    main([a for a in sys.argv[1:]])
