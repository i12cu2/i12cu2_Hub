# -*- coding: utf-8 -*-
"""
系统清理（临时文件扫描，只读）
来源: ToolKnit Desktop 的「C 盘清理」工具（toolknit_system_cleanup）
用法:
    命令行: python 系统清理.py [参数...]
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
TEMP_DIRS = [os.environ.get('TEMP', ''), r'C:\Windows\Temp']
OUTPUT = r'清理建议.txt'
# =========================================

def main(args):
    out = args[0] if args else OUTPUT
    lines = []
    total = 0
    for d in TEMP_DIRS:
        if not d or not os.path.isdir(d):
            continue
        for dp, dirs, files in os.walk(d):
            for n in files:
                try:
                    p = os.path.join(dp, n)
                    sz = os.path.getsize(p)
                    total += sz
                    if len(lines) < 500:
                        lines.append("%8.1f KB  %s" % (sz / 1024, p))
                except OSError:
                    pass
    with open(out, 'w', encoding='utf-8') as f:
        f.write("临时文件总大小: %.1f MB\n\n" % (total / 1024 / 1024))
        f.write("\n".join(lines))
    print("扫描完成: 临时文件 %.1f MB（只读，不删除）-> %s" % (total / 1024 / 1024, out))

if __name__ == "__main__":
    main([a for a in sys.argv[1:] if a.strip()])
