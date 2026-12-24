# -*- coding: utf-8 -*-
"""
颜色空间转换（HEX -> RGB/HSL/HSV/CMYK）
来源: ToolKnit Desktop 的「颜色空间对比」工具（toolknit_color_convert）
用法:
    命令行: python 颜色空间转换.py [参数...]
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
HEX = '#2563eb'   # sRGB HEX 颜色
# =========================================

import colorsys
def main(args):
    h = (args[0] if args else HEX).lstrip('#')
    r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    rf, gf, bf = r / 255, g / 255, b / 255
    hh, ss, vv = colorsys.rgb_to_hsv(rf, gf, bf)
    hl, sl, vl = colorsys.rgb_to_hls(rf, gf, bf)
    k = 1 - max(rf, gf, bf)
    if k >= 1: c, m, y, kk = 0, 0, 0, 1
    else:
        c = (1 - rf - k) / (1 - k); m = (1 - gf - k) / (1 - k); y = (1 - bf - k) / (1 - k); kk = k
    print("HEX: #%02X%02X%02X" % (r, g, b))
    print("RGB: (%d, %d, %d)" % (r, g, b))
    print("HSL: (%.1f, %.1f%%, %.1f%%)" % (hl * 360, sl * 100, vl * 100))
    print("HSV: (%.1f, %.1f%%, %.1f%%)" % (hh * 360, ss * 100, vv * 100))
    print("CMYK: (%.0f%%, %.0f%%, %.0f%%, %.0f%%)" % (c * 100, m * 100, y * 100, kk * 100))

if __name__ == "__main__":
    main([a for a in sys.argv[1:] if a.strip()])
