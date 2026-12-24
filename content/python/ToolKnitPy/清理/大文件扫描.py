# -*- coding: utf-8 -*-
"""
大文件扫描（按大小排序，只读）
来源: ToolKnit Desktop 的「AI 大文件清理」工具（toolknit_files_large）
用法:
    1) 拖放一个或多个文件/文件夹到本脚本图标上
    2) 命令行: python 大文件扫描.py 路径1 路径2 ...
    3) 双击运行: 使用下方 DEFAULT_PATHS 兜底路径

行为: 递归收集文件, 列出超过阈值的大文件（只读不删除）。
依赖: （标准库）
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
MIN_SIZE_MB = 100   # 最小大小（MB）
DEFAULT_PATHS = [r""]   # 双击运行时在此填写默认路径
# =========================================

SRC_EXTS = ('.mp4','.mkv','.avi','.zip','.7z','.rar','.iso','.exe','.dll','.pdf','.psd')

def collect(paths):
    files = []
    for p in paths:
        p = p.strip().strip('"')
        if os.path.isdir(p):
            for root, _, names in os.walk(p):
                for n in names:
                    if n.lower().endswith(SRC_EXTS):
                        files.append(os.path.join(root, n))
        elif os.path.isfile(p) and p.lower().endswith(SRC_EXTS):
            files.append(p)
    return files

def main(paths):
    files = collect(paths)
    if not files:
        print("[提示] 未找到文件"); return
    limit = MIN_SIZE_MB * 1024 * 1024
    big = []
    for f in files:
        try:
            sz = os.path.getsize(f)
            if sz >= limit:
                big.append((sz, f))
        except OSError:
            pass
    big.sort(reverse=True)
    for sz, f in big:
        print("%8.1f MB  %s" % (sz / 1024 / 1024, f))
    print("共 %d 个大文件 (>= %d MB)" % (len(big), MIN_SIZE_MB))

if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a.strip()]
    main(args if args else [p for p in DEFAULT_PATHS if p.strip()])
