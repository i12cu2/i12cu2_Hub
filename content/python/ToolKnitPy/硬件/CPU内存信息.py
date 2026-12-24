# -*- coding: utf-8 -*-
"""
CPU 与内存信息
来源: ToolKnit Desktop 的「CPU 与内存」工具（toolknit_hardware_cpu_memory）
用法:
    命令行: python CPU内存信息.py [参数...]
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

psutil = _ensure('psutil')
import platform as _pf
def _cmd(cmd):
    import subprocess
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=15).stdout
    except Exception as e:
        return "获取失败: %s" % e


# ======== CONFIG 配置区（按需修改） ========
OUTPUT = r'CPU内存.txt'
# =========================================

def main(args):
    out = args[0] if args else OUTPUT
    lines = ["CPU 核心: %s" % psutil.cpu_count(logical=True),
             "CPU 物理核: %s" % psutil.cpu_count(logical=False),
             "CPU 使用率: %.1f%%" % psutil.cpu_percent(interval=1),
             "内存总量: %.1f GB" % (psutil.virtual_memory().total / 1024 ** 3),
             "内存使用: %.1f%%" % psutil.virtual_memory().percent,
             "内存可用: %.1f GB" % (psutil.virtual_memory().available / 1024 ** 3)]
    with open(out, 'w', encoding='utf-8') as f:
        f.write("\n".join(lines))
    print("\n".join(lines))

if __name__ == "__main__":
    main([a for a in sys.argv[1:] if a.strip()])
