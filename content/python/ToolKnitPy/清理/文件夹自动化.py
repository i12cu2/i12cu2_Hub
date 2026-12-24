# -*- coding: utf-8 -*-
"""
文件夹自动化（按扩展名分类到子目录）
来源: ToolKnit Desktop 的「文件夹自动化」工具（toolknit_folder_auto）
用法:
    1) 拖放一个或多个文件/文件夹到本脚本图标上
    2) 命令行: python 文件夹自动化.py 路径1 路径2 ...
    3) 双击运行: 使用下方 DEFAULT_PATHS 兜底路径

行为: 递归收集文件, 按扩展名移动到同目录下的分类子文件夹。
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
TARGET_DIR = r'.'   # 要整理的目录
DEFAULT_PATHS = [r""]   # 双击运行时在此填写默认路径
# =========================================

SRC_EXTS = ('.jpg','.jpeg','.png','.mp4','.mp3','.pdf','.txt','.docx','.xlsx','.zip')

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
    moved = 0
    for src in files:
        ext = os.path.splitext(src)[1].lstrip('.').lower()
        sub = os.path.join(os.path.dirname(src), ext.upper() if ext else 'OTHER')
        os.makedirs(sub, exist_ok=True)
        dst = os.path.join(sub, os.path.basename(src))
        if os.path.exists(dst):
            continue
        os.rename(src, dst)
        moved += 1
    print("已按扩展名分类 %d 个文件" % moved)

if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a.strip()]
    main(args if args else [p for p in DEFAULT_PATHS if p.strip()])
