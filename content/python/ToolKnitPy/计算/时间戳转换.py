# -*- coding: utf-8 -*-
"""
时间戳转换（Unix <-> ISO/UTC）
来源: ToolKnit Desktop 的「时间戳」工具（toolknit_timestamp）
用法:
    命令行: python 时间戳转换.py [参数...]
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
TIMESTAMP = 1700000000   # Unix 时间戳（秒）
# =========================================

from datetime import datetime, timezone
def main(args):
    ts = float(args[0]) if args else TIMESTAMP
    dt = datetime.fromtimestamp(ts, tz=timezone.utc)
    print("Unix: %s" % ts)
    print("UTC: %s" % dt.isoformat())
    print("本地: %s" % datetime.fromtimestamp(ts).isoformat())
    if len(args) > 1:
        try:
            d2 = datetime.fromisoformat(args[1])
            print("输入时间 -> Unix: %d" % int(d2.timestamp()))
        except Exception:
            pass

if __name__ == "__main__":
    main([a for a in sys.argv[1:] if a.strip()])
