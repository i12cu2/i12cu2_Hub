# -*- coding: utf-8 -*-
"""
音视频转文字（Whisper 本地转写）
来源: ToolKnit Desktop 的「音视频提取文字」工具（toolknit_transcribe）
用法:
    1) 拖放一个或多个文件/文件夹到本脚本图标上
    2) 命令行: python 音视频转文字.py 路径1 路径2 ...
    3) 双击运行: 使用下方 DEFAULT_PATHS 兜底路径

行为: 递归收集音视频, 用 Whisper 本地转写为 TXT, 输出到同目录。已存在则跳过。
依赖: openai-whisper 或 faster-whisper（自动安装）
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

whisper = _ensure('whisper', 'whisper')

# ======== CONFIG 配置区（按需修改） ========
MODEL = 'base'   # base / small / medium
LANG = 'zh'   # 语言，None=自动
DEFAULT_PATHS = [r""]   # 双击运行时在此填写默认路径
# =========================================

SRC_EXTS = ('.mp3','.wav','.flac','.m4a','.mp4','.mov','.mkv','.webm','.avi')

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
        print("[提示] 未找到音视频文件"); return
    model = whisper.load_model(MODEL)
    for src in files:
        dst = os.path.splitext(src)[0] + '_转写.txt'
        if os.path.exists(dst):
            print("跳过(已存在):", os.path.basename(dst)); continue
        result = model.transcribe(src, language=LANG)
        with open(dst, 'w', encoding='utf-8') as f:
            f.write(result.get('text', ''))
        print("转写完成:", os.path.basename(dst))

if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a.strip()]
    main(args if args else [p for p in DEFAULT_PATHS if p.strip()])
