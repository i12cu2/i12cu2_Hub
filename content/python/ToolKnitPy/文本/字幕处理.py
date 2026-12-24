# -*- coding: utf-8 -*-
"""
字幕处理（SRT/VTT/ASS 互转，pysubs2）
来源: ToolKnit Desktop 的「字幕工作台」工具（toolknit_subtitle）
用法:
    命令行: python 字幕处理.py [参数...]
    无参数运行时使用下方 CONFIG 配置区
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

sub = _ensure('pysubs2', 'pysubs2')

# ======== CONFIG 配置区（按需修改） ========
TARGET = 'srt'   # srt / vtt / ass / txt
# =========================================

def main(args):
    if not args:
        print("用法: python 字幕处理.py 字幕文件..."); return
    for src in args:
        if not os.path.isfile(src):
            continue
        dst = os.path.splitext(src)[0] + '.' + TARGET
        if os.path.exists(dst):
            print("跳过(已存在):", os.path.basename(dst)); continue
        if TARGET == 'txt':
            subs = sub.load(src)
            with open(dst, 'w', encoding='utf-8') as f:
                f.write("\n".join(e.plaintext for e in subs))
        else:
            sub.load(src).save(dst, format_=TARGET)
        print("字幕转换完成:", os.path.basename(dst))

if __name__ == "__main__":
    main([a for a in sys.argv[1:] if a.strip()])
