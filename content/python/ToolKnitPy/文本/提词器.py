# -*- coding: utf-8 -*-
"""
提词器（终端滚动显示文本）
来源: ToolKnit Desktop 的「提词器」工具（toolknit_teleprompter）
用法:
    命令行: python 提词器.py [参数...]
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



# ======== CONFIG 配置区（按需修改） ========
TEXT_FILE = r'稿件.txt'   # 稿件文件
SPEED_SEC = 0.5   # 每行间隔秒数
# =========================================

def main(args):
    src = args[0] if args else TEXT_FILE
    if not os.path.isfile(src):
        print("未找到稿件文件:", src); return
    lines = open(src, encoding='utf-8', errors='replace').read().splitlines()
    print("=== 提词器（Ctrl+C 退出）===")
    for line in lines:
        print("\n" + line)
        time.sleep(SPEED_SEC)

if __name__ == "__main__":
    main([a for a in sys.argv[1:] if a.strip()])
