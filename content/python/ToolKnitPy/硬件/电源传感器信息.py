# -*- coding: utf-8 -*-
"""
电源与传感器信息
来源: ToolKnit Desktop 的「电源与传感器」工具（toolknit_hardware_power_sensors）
用法:
    命令行: python 电源传感器信息.py [参数...]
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
OUTPUT = r'电源传感器.txt'
# =========================================

def main(args):
    out = args[0] if args else OUTPUT
    lines = []
    try:
        bat = psutil.sensors_battery()
        lines.append("电池: %s" % ("%.0f%% %s" % (bat.percent, "充电中" if bat.power_plugged else "放电中") if bat else "无电池信息"))
    except Exception as e:
        lines.append("电池获取失败: %s" % e)
    lines.append("--- 电源计划 ---")
    lines.append(_cmd(["powercfg", "/getactivescheme"])[:400])
    with open(out, 'w', encoding='utf-8') as f:
        f.write("\n".join(lines))
    print("\n".join(lines))

if __name__ == "__main__":
    main([a for a in sys.argv[1:] if a.strip()])
