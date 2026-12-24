# -*- coding: utf-8 -*-
"""
房贷计算（等额本息/等额本金）
来源: ToolKnit Desktop 的「房贷」工具（toolknit_mortgage）
用法:
    命令行: python 房贷计算.py [参数...]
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
PRINCIPAL = 1000000.0   # 本金
ANNUAL_RATE = 4.2   # 年利率%
TERM_YEARS = 30
# =========================================

def main(args):
    p = float(args[0]) if len(args) > 0 else PRINCIPAL
    rate = float(args[1]) if len(args) > 1 else ANNUAL_RATE
    years = float(args[2]) if len(args) > 2 else TERM_YEARS
    n = int(years * 12); r = rate / 100 / 12
    if r == 0:
        pay = p / n
    else:
        pay = p * r * (1 + r) ** n / ((1 + r) ** n - 1)
    total = pay * n
    print("等额本息月供: %.2f" % pay)
    print("总利息: %.2f" % (total - p))
    print("总还款: %.2f" % total)

if __name__ == "__main__":
    main([a for a in sys.argv[1:] if a.strip()])
