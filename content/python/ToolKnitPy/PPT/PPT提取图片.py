# -*- coding: utf-8 -*-
"""
PPTX 提取内嵌图片
来源: ToolKnit Desktop 的「PPT 图片提取」工具（toolknit_ppt_images）
用法:
    1) 拖放一个或多个文件/文件夹到本脚本图标上
    2) 命令行: python PPT提取图片.py 路径1 路径2 ...
    3) 双击运行: 使用下方 DEFAULT_PATHS 兜底路径

行为: 递归收集 PPTX, 解压内嵌媒体图片到 _图片 子目录。已存在则跳过。
依赖: python-pptx（自动安装）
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

pptx = _ensure('python-pptx', 'pptx')

# ======== CONFIG 配置区（按需修改） ========
OUTPUT_DIR_NAME = '_图片'   # 输出子目录后缀
DEFAULT_PATHS = [r""]   # 双击运行时在此填写默认路径
# =========================================

SRC_EXTS = ('.pptx',)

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

import zipfile
def main(paths):
    files = collect(paths)
    if not files:
        print("[提示] 未找到 PPTX 文件"); return
    for src in files:
        out_dir = os.path.splitext(src)[0] + OUTPUT_DIR_NAME
        if os.path.isdir(out_dir) and os.listdir(out_dir):
            print("跳过(已存在):", os.path.basename(out_dir)); continue
        os.makedirs(out_dir, exist_ok=True)
        n = 0
        with zipfile.ZipFile(src) as z:
            for name in z.namelist():
                if name.startswith('ppt/media/') and not name.endswith('/'):
                    data = z.read(name)
                    dst = os.path.join(out_dir, os.path.basename(name))
                    with open(dst, 'wb') as f: f.write(data)
                    n += 1
        print("提取完成: %d 张图片 -> %s" % (n, out_dir))

if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a.strip()]
    main(args if args else [p for p in DEFAULT_PATHS if p.strip()])
