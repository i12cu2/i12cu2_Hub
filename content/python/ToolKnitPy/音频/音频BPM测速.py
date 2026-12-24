# -*- coding: utf-8 -*-
"""
音频 BPM 节拍测速（librosa）
来源: ToolKnit Desktop 的「BPM 节拍测速」工具（toolknit_audio_bpm）
用法:
    1) 拖放一个或多个文件/文件夹到本脚本图标上
    2) 命令行: python 音频BPM测速.py 路径1 路径2 ...
    3) 双击运行: 使用下方 DEFAULT_PATHS 兜底路径

行为: 递归收集音频, 分析前 120 秒的 BPM 并写入 _BPM.txt。
依赖: librosa, numpy（自动安装）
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

librosa = _ensure('librosa', 'librosa')
np = _ensure('numpy', 'numpy')

# ======== CONFIG 配置区（按需修改） ========
# （无需配置）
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
    files = collect(paths)
    if not files:
        print("[提示] 未找到音频"); return
    for src in files:
        y, sr = librosa.load(src, sr=22050, duration=120)
        tempo, _ = librosa.beat.beat_track(y=y, sr=sr)
        bpm = float(tempo[0]) if hasattr(tempo, '__len__') else float(tempo)
        dst = os.path.splitext(src)[0] + '_BPM.txt'
        with open(dst, 'w', encoding='utf-8') as f:
            f.write("%s\nBPM: %.1f\n" % (os.path.basename(src), bpm))
        print("BPM:", round(bpm, 1), "->", os.path.basename(dst))

if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a.strip()]
    main(args if args else [p for p in DEFAULT_PATHS if p.strip()])
