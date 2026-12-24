# -*- coding: utf-8 -*-
"""
文件/文本哈希（MD5/SHA1/SHA256）
来源: ToolKnit Desktop 的「Hash & Crypto」工具（toolknit_hash）
用法:
    命令行: python 哈希计算.py [参数...]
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
INPUT = r'file.bin'   # 文件路径
ALGO = 'sha256'   # md5 / sha1 / sha256 / sha512
# =========================================

import hashlib
def main(args):
    src = args[0] if args else INPUT
    if not os.path.isfile(src):
        print("未找到文件:", src); return
    h = hashlib.new(ALGO)
    with open(src, 'rb') as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b''):
            h.update(chunk)
    print("%s(%s) = %s" % (ALGO, src, h.hexdigest()))

if __name__ == "__main__":
    main([a for a in sys.argv[1:] if a.strip()])
