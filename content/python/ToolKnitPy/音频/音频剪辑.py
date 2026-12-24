# -*- coding: utf-8 -*-
"""
音频剪辑（ffmpeg 截取）
来源: ToolKnit Desktop 的「音频剪辑」工具（toolknit_audio_clip）
用法:
    1) 拖放一个或多个文件/文件夹到本脚本图标上
    2) 命令行: python 音频剪辑.py 路径1 路径2 ...
    3) 双击运行: 使用下方 DEFAULT_PATHS 兜底路径

行为: 递归收集音频, 截取配置时间段, 输出 _剪辑 后缀文件。已存在则跳过。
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
START = 0   # 起始秒
END = 30   # 结束秒
DEFAULT_PATHS = [r""]   # 双击运行时在此填写默认路径
# =========================================

SRC_EXTS = ('.mp3','.wav','.flac','.m4a','.aac','.ogg')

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
    files = collect(paths)
    if not files:
        print("[提示] 未找到音频"); return
    for src in files:
        ext = os.path.splitext(src)[1]
        dst = os.path.splitext(src)[0] + '_剪辑' + ext
        if os.path.exists(dst):
            print("跳过(已存在):", os.path.basename(dst)); continue
        subprocess.run([FFMPEG, '-y', '-i', src, '-ss', str(START), '-to', str(END), dst],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        print("剪辑完成:", os.path.basename(dst))

if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a.strip()]
    main(args if args else [p for p in DEFAULT_PATHS if p.strip()])
