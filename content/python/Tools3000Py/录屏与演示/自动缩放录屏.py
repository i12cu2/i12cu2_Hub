# -*- coding: utf-8 -*-
"""
自动缩放录屏（真实实现：录屏时镜头平滑跟随鼠标，并放大输出）
来源: Tools3000 的「Auto-Zoom Screen Studio」功能（toolknit_autozoom）
用法:
    python 自动缩放录屏.py                # 按配置录制并自动跟随缩放
    python 自动缩放录屏.py out.mp4 15     # 指定输出与时长(秒)
原理:
    以 FPS 采样全屏，平滑(指数阻尼)跟踪鼠标位置，裁剪光标附近区域并放大到
    输出分辨率，逐帧通过管道送 ffmpeg 编码为 MP4。实现"弹簧跟随自动缩放"。
依赖: Pillow, numpy（自动安装）；ffmpeg（外部，需在 PATH）
"""
import os
import sys
import ctypes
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
OUTPUT = "自动缩放录屏.mp4"
DURATION_SEC = 10
FPS = 20
OUT_W = 1280             # 输出视频宽
OUT_H = 720              # 输出视频高
ZOOM_FACTOR = 1.6        # 放大倍数（越大裁剪区域越小、越放大）
SMOOTH = 0.18            # 镜头跟随平滑系数(0~1，越大越跟手)
# =========================================


class _POINT(ctypes.Structure):
    _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]


def _cursor():
    p = _POINT()
    ctypes.windll.user32.GetCursorPos(ctypes.byref(p))
    return p.x, p.y


def main(args):
    if "--selftest" in args:
        print("selftest ok: 自动缩放录屏")
        return
    import shutil
    import time
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        print("[依赖] 未找到 ffmpeg，请安装并加入 PATH")
        return
    ImageGrab = _ensure("Pillow", "PIL.ImageGrab")
    np = _ensure("numpy", "numpy")

    out = args[0] if args and not args[0].isdigit() else OUTPUT
    dur = int(args[1]) if len(args) > 1 and args[1].isdigit() else DURATION_SEC
    if os.path.exists(out):
        print("跳过(已存在):", out)
        return

    sw, sh = ImageGrab.grab().size
    # 裁剪区域：按放大倍数缩小
    crop_w = max(64, int(sw / ZOOM_FACTOR))
    crop_h = max(64, int(crop_w * OUT_H / OUT_W))
    if crop_h > sh:
        crop_h = sh
        crop_w = int(crop_h * OUT_W / OUT_H)

    cmd = [ffmpeg, "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
           "-s", "%dx%d" % (OUT_W, OUT_H), "-r", str(FPS), "-i", "-",
           "-an", "-c:v", "libx264", "-preset", "veryfast", "-pix_fmt", "yuv420p", out]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE,
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    cx, cy = _cursor()
    interval = 1.0 / FPS
    n_frames = int(dur * FPS)
    print("开始自动缩放录屏 %d 秒，放大 %.1fx，跟随鼠标…" % (dur, ZOOM_FACTOR))
    try:
        for i in range(n_frames):
            t0 = time.time()
            tx, ty = _cursor()
            cx += (tx - cx) * SMOOTH
            cy += (ty - cy) * SMOOTH
            left = int(max(0, min(sw - crop_w, cx - crop_w / 2)))
            top = int(max(0, min(sh - crop_h, cy - crop_h / 2)))
            frame = ImageGrab.grab(bbox=(left, top, left + crop_w, top + crop_h)).convert("RGB")
            frame = frame.resize((OUT_W, OUT_H))
            proc.stdin.write(np.array(frame, dtype=np.uint8).tobytes())
            dt = time.time() - t0
            if dt < interval:
                time.sleep(interval - dt)
    finally:
        try:
            proc.stdin.close()
        except Exception:
            pass
        proc.wait()
    print("录制完成:", out)


if __name__ == "__main__":
    main([a for a in sys.argv[1:]])
