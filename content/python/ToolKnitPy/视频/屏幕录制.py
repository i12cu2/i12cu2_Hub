# -*- coding: utf-8 -*-
"""
屏幕录制（ffmpeg gdigrab）
来源: ToolKnit Desktop 的「屏幕录制」工具（toolknit_screen_record）
用法:
    1) 拖放一个或多个文件/文件夹到本脚本图标上
    2) 命令行: python 屏幕录制.py 路径1 路径2 ...
    3) 双击运行: 使用下方 DEFAULT_PATHS 兜底路径

行为: 用 ffmpeg gdigrab 录制屏幕指定时长。输出到配置路径。已存在则跳过。
依赖: ffmpeg（外部）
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

def _ffmpeg():
    import shutil
    p = shutil.which('ffmpeg')
    if not p:
        print("[依赖] 未找到 ffmpeg，请安装并加入 PATH"); sys.exit(1)
    return p
FFMPEG = _ffmpeg()


# ======== CONFIG 配置区（按需修改） ========
DURATION_SEC = 10   # 录制时长（秒）
OUTPUT_PATH = r'屏幕录制.mp4'
FPS = 15
DEFAULT_PATHS = [r""]   # 双击运行时在此填写默认路径
# =========================================

SRC_EXTS = ('.mp4',)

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
    import subprocess
    dst = OUTPUT_PATH
    if os.path.exists(dst):
        print("跳过(已存在):", dst); return
    subprocess.run([FFMPEG, '-y', '-f', 'gdigrab', '-framerate', str(FPS),
                    '-i', 'desktop', '-t', str(DURATION_SEC), dst],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    print("录制完成:", dst)

if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a.strip()]
    main(args if args else [p for p in DEFAULT_PATHS if p.strip()])
