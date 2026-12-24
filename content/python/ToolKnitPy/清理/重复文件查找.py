# -*- coding: utf-8 -*-
"""
重复文件查找（按大小+SHA256，只读）
来源: ToolKnit Desktop 的「重复文件清理」工具（toolknit_files_duplicates）
用法:
    1) 拖放一个或多个文件/文件夹到本脚本图标上
    2) 命令行: python 重复文件查找.py 路径1 路径2 ...
    3) 双击运行: 使用下方 DEFAULT_PATHS 兜底路径

行为: 递归收集文件, 按大小+SHA256 找字节完全相同的重复文件（只读不删除）。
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
MIN_SIZE = 1024   # 忽略小于该字节数的文件
DEFAULT_PATHS = [r""]   # 双击运行时在此填写默认路径
# =========================================

SRC_EXTS = ('.jpg','.jpeg','.png','.mp4','.mp3','.pdf','.zip','.txt','.docx','.xlsx')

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

import hashlib
def main(paths):
    files = collect(paths)
    if not files:
        print("[提示] 未找到文件"); return
    by_size = {}
    for f in files:
        try:
            sz = os.path.getsize(f)
        except OSError:
            continue
        if sz < MIN_SIZE:
            continue
        by_size.setdefault(sz, []).append(f)
    dup = []
    for sz, group in by_size.items():
        if len(group) < 2:
            continue
        by_hash = {}
        for f in group:
            h = hashlib.sha256()
            try:
                with open(f, 'rb') as fh:
                    for chunk in iter(lambda: fh.read(1024 * 1024), b''):
                        h.update(chunk)
                by_hash.setdefault(h.hexdigest(), []).append(f)
            except OSError:
                pass
        for h, same in by_hash.items():
            if len(same) > 1:
                dup.append(same)
    for group in dup:
        print("重复组 (%d 个):" % len(group))
        for f in group:
            print("   ", f)
    print("共 %d 组重复文件（只读，不删除）" % len(dup))

if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a.strip()]
    main(args if args else [p for p in DEFAULT_PATHS if p.strip()])
