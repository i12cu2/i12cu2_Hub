# -*- coding: utf-8 -*-
"""
快速截图（Pillow ImageGrab）
来源: ToolKnit Desktop 的「快速截图」工具（toolknit_quick_screenshot）
用法:
    命令行: python 快速截图.py [参数...]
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

ImageGrab = _ensure('Pillow', 'PIL.ImageGrab')

# ======== CONFIG 配置区（按需修改） ========
OUTPUT_PATH = r'screenshot.png'
# =========================================

def main(args):
    dst = args[0] if args else OUTPUT_PATH
    if os.path.exists(dst):
        print("跳过(已存在):", dst); return
    im = ImageGrab.grab()
    im.save(dst)
    print("截图已保存:", dst)

if __name__ == "__main__":
    main([a for a in sys.argv[1:] if a.strip()])
