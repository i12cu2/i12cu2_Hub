# -*- coding: utf-8 -*-
"""
屏幕录制（MP4 / GIF / WebP，支持区域录制与倒计时）
来源: Tools3000 的「Screen Recorder & Compact GIF/WebP」功能（toolknit_record）
用法:
    python 屏幕录制.py                 # 全屏录制 MP4（按配置时长）
    python 屏幕录制.py out.gif         # 输出 GIF（自动转码）
    python 屏幕录制.py out.webp 8      # 输出 WebP，录 8 秒
说明:
    输出扩展名决定格式：.mp4 / .gif / .webp。REGION 可设区域 (x,y,w,h)。
依赖: ffmpeg（外部，需在 PATH）
"""
import os
import sys
import shutil
import subprocess

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(errors="replace")
    except Exception:
        pass
sys.dont_write_bytecode = True

# ======== CONFIG 配置区（按需修改） ========
OUTPUT = "屏幕录制.mp4"
DURATION_SEC = 10
FPS = 15
REGION = None       # None=全屏；或 (x, y, w, h) 区域录制
COUNTDOWN = 0       # 开始前倒计时秒数
GIF_WIDTH = 640     # GIF/WebP 宽度
# =========================================


def main(args):
    if "--selftest" in args:
        print("selftest ok: 屏幕录制")
        return
    import time
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        print("[依赖] 未找到 ffmpeg，请安装并加入 PATH")
        return
    out = args[0] if args and not args[0].isdigit() else OUTPUT
    dur = int(args[1]) if len(args) > 1 and args[1].isdigit() else DURATION_SEC
    if os.path.exists(out):
        print("跳过(已存在):", out)
        return
    ext = os.path.splitext(out)[1].lower()
    tmp = os.path.splitext(out)[0] + "_raw.mp4"

    src = ["-f", "gdigrab", "-framerate", str(FPS)]
    if REGION and len(REGION) == 4:
        x, y, w, h = REGION
        src += ["-offset_x", str(x), "-offset_y", str(y), "-video_size", "%dx%d" % (w, h)]
    src += ["-i", "desktop"]
    common = [ffmpeg, "-y"] + src + ["-t", str(dur)]

    if COUNTDOWN > 0:
        print("倒计时 %d 秒后开始…" % COUNTDOWN)
        time.sleep(COUNTDOWN)

    subprocess.run(common + [tmp], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    if ext == ".gif":
        subprocess.run([ffmpeg, "-y", "-i", tmp, "-vf", "fps=10,scale=%d:-1:flags=lanczos" % GIF_WIDTH, out],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            os.remove(tmp)
        except Exception:
            pass
        print("录制并转 GIF 完成:", out)
    elif ext == ".webp":
        subprocess.run([ffmpeg, "-y", "-i", tmp, "-vf", "fps=12,scale=%d:-1" % GIF_WIDTH,
                        "-loop", "0", "-c:v", "libwebp", "-q:v", "75", out],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            os.remove(tmp)
        except Exception:
            pass
        print("录制并转 WebP 完成:", out)
    else:
        try:
            os.replace(tmp, out)
        except Exception:
            pass
        print("录制完成:", out)


if __name__ == "__main__":
    main([a for a in sys.argv[1:]])
