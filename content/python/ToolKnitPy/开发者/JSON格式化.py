# -*- coding: utf-8 -*-
"""
JSON 格式化/压缩
来源: ToolKnit Desktop 的「JSON 格式化」工具（toolknit_json）
用法:
    命令行: python JSON格式化.py [参数...]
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
INPUT = r'data.json'
OUTPUT = r'data_formatted.json'
INDENT = 2   # 2/4 或 None=压缩
# =========================================

import json
def main(args):
    src = args[0] if args else INPUT
    dst = args[1] if len(args) > 1 else OUTPUT
    if not os.path.isfile(src):
        print("未找到文件:", src); return
    if os.path.exists(dst):
        print("跳过(已存在):", dst); return
    data = json.load(open(src, encoding='utf-8'))
    with open(dst, 'w', encoding='utf-8') as f:
        if INDENT:
            json.dump(data, f, ensure_ascii=False, indent=INDENT)
        else:
            json.dump(data, f, ensure_ascii=False, separators=(',', ':'))
    print("格式化完成:", dst)

if __name__ == "__main__":
    main([a for a in sys.argv[1:] if a.strip()])
