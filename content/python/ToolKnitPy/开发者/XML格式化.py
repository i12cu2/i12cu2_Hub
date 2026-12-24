# -*- coding: utf-8 -*-
"""
XML 格式化
来源: ToolKnit Desktop 的「XML 工具」工具（toolknit_xml）
用法:
    命令行: python XML格式化.py [参数...]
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
INPUT = r'data.xml'
OUTPUT = r'data_formatted.xml'
# =========================================

import xml.dom.minidom
def main(args):
    src = args[0] if args else INPUT
    dst = args[1] if len(args) > 1 else OUTPUT
    if not os.path.isfile(src):
        print("未找到文件:", src); return
    if os.path.exists(dst):
        print("跳过(已存在):", dst); return
    dom = xml.dom.minidom.parse(src)
    pretty = dom.toprettyxml(indent="  ")
    with open(dst, 'w', encoding='utf-8') as f:
        f.write(pretty)
    print("格式化完成:", dst)

if __name__ == "__main__":
    main([a for a in sys.argv[1:] if a.strip()])
