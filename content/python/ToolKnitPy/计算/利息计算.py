# -*- coding: utf-8 -*-
"""
利息计算（单利/复利/定投）
来源: ToolKnit Desktop 的「利息」工具（toolknit_interest）
用法:
    命令行: python 利息计算.py [参数...]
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
PRINCIPAL = 10000.0
RATE = 3.5   # 年利率%
YEARS = 3
MODE = 'compound'   # simple / compound / recurring
# =========================================

def main(args):
    p = float(args[0]) if len(args) > 0 else PRINCIPAL
    rate = float(args[1]) / 100 if len(args) > 1 else RATE / 100
    years = float(args[2]) if len(args) > 2 else YEARS
    if MODE == 'simple':
        total = p * (1 + rate * years)
    elif MODE == 'recurring':
        total = p * (((1 + rate) ** years - 1) / rate) if rate else p * years
    else:
        total = p * (1 + rate) ** years
    print("本金: %.2f  利率: %.2f%%  年数: %g" % (p, rate * 100, years))
    print("利息: %.2f" % (total - p))
    print("本息合计: %.2f" % total)

if __name__ == "__main__":
    main([a for a in sys.argv[1:] if a.strip()])
