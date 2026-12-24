# -*- coding: utf-8 -*-
"""
Base64 编码/解码
来源: ToolKnit Desktop 的「Base64」工具（toolknit_base64）
用法:
    命令行: python Base64编解码.py [参数...]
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
INPUT = r'file.txt'
ACTION = 'encode'   # encode / decode
OUTPUT = r'file.b64'
# =========================================

import base64
def main(args):
    src = args[0] if args else INPUT
    dst = args[1] if len(args) > 1 else OUTPUT
    if not os.path.isfile(src):
        print("未找到文件:", src); return
    if os.path.exists(dst):
        print("跳过(已存在):", dst); return
    data = open(src, 'rb').read()
    if ACTION == 'decode':
        out = base64.b64decode(data)
    else:
        out = base64.b64encode(data)
    with open(dst, 'wb') as f:
        f.write(out)
    print("完成:", dst)

if __name__ == "__main__":
    main([a for a in sys.argv[1:] if a.strip()])
