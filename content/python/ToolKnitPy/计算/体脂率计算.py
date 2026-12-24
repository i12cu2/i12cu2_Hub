# -*- coding: utf-8 -*-
"""
体脂率计算（成人 BMI 与体脂估算）
来源: ToolKnit Desktop 的「体脂率」工具（toolknit_bmi）
用法:
    命令行: python 体脂率计算.py [参数...]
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
HEIGHT_CM = 170.0
WEIGHT_KG = 65.0
WAIST_CM = 80.0
NECK_CM = 38.0
HIP_CM = 95.0
AGE = 25
SEX = 'M'   # M/F
# =========================================

def main(args):
    h = float(args[0]) if len(args) > 0 else HEIGHT_CM
    w = float(args[1]) if len(args) > 1 else WEIGHT_KG
    bmi = w / ((h / 100) ** 2)
    # 美国海军体脂公式
    if SEX == 'M':
        bf = 495 / (1.0324 - 0.19077 * __import__('math').log10(max(1, WAIST_CM - NECK_CM)) + 0.15456 * __import__('math').log10(h)) - 450
    else:
        bf = 495 / (1.29579 - 0.35004 * __import__('math').log10(max(1, WAIST_CM + HIP_CM - NECK_CM)) + 0.22100 * __import__('math').log10(h)) - 450
    print("BMI: %.1f" % bmi)
    print("体脂率: %.1f%%" % bf)

if __name__ == "__main__":
    main([a for a in sys.argv[1:] if a.strip()])
