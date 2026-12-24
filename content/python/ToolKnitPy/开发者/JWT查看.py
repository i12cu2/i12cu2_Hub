# -*- coding: utf-8 -*-
"""
JWT 解码查看（不验证签名）
来源: ToolKnit Desktop 的「JWT 查看」工具（toolknit_jwt_decode）
用法:
    命令行: python JWT查看.py [参数...]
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
TOKEN = ''   # JWT 字符串
# =========================================

import base64, json
def main(args):
    tok = args[0] if args else TOKEN
    parts = tok.split('.')
    if len(parts) < 2:
        print("不是有效 JWT"); return
    def dec(seg):
        seg += '=' * (-len(seg) % 4)
        return json.loads(base64.urlsafe_b64decode(seg))
    print("Header:", json.dumps(dec(parts[0]), ensure_ascii=False))
    print("Payload:", json.dumps(dec(parts[1]), ensure_ascii=False))

if __name__ == "__main__":
    main([a for a in sys.argv[1:] if a.strip()])
