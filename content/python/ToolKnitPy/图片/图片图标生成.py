# -*- coding: utf-8 -*-
"""
图片图标生成（多尺寸 ICO + PNG，Pillow）
来源: ToolKnit Desktop 的「图标生成器」工具（toolknit_image_icons）
用法:
    1) 拖放一个或多个文件/文件夹到本脚本图标上
    2) 命令行: python 图片图标生成.py 路径1 路径2 ...
    3) 双击运行: 使用下方 DEFAULT_PATHS 兜底路径

行为: 递归收集图片, 生成多尺寸 PNG 和 favicon.ico 到 _图标 目录。已存在则跳过。
依赖: Pillow（自动安装）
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

Image = _ensure('Pillow', 'PIL.Image')

# ======== CONFIG 配置区（按需修改） ========
SIZES = [(16,16),(32,32),(48,48),(64,64),(128,128),(256,256)]
OUTPUT_DIR_NAME = '_图标'
DEFAULT_PATHS = [r""]   # 双击运行时在此填写默认路径
# =========================================

SRC_EXTS = ('.jpg','.jpeg','.png','.webp','.bmp')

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
        print("[提示] 未找到图片"); return
    for src in files:
        out_dir = os.path.splitext(src)[0] + OUTPUT_DIR_NAME
        if os.path.isdir(out_dir) and os.listdir(out_dir):
            print("跳过(已存在):", os.path.basename(out_dir)); continue
        os.makedirs(out_dir, exist_ok=True)
        with Image.open(src) as im:
            im = im.convert('RGBA')
            for w, h in SIZES:
                im.resize((w, h), Image.LANCZOS).save(os.path.join(out_dir, 'icon_%dx%d.png' % (w, h)))
            im.save(os.path.join(out_dir, 'favicon.ico'), sizes=SIZES)
        print("图标生成完成:", out_dir)

if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a.strip()]
    main(args if args else [p for p in DEFAULT_PATHS if p.strip()])
