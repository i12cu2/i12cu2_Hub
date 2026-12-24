# -*- coding: utf-8 -*-
"""
图片配色提取（Pillow 量化取主色）
来源: ToolKnit Desktop 的「配色提取」工具（toolknit_color_extract）
用法:
    1) 拖放一个或多个文件/文件夹到本脚本图标上
    2) 命令行: python 配色提取.py 路径1 路径2 ...
    3) 双击运行: 使用下方 DEFAULT_PATHS 兜底路径

行为: 递归收集图片, 量化提取主色写入 _配色.txt。已存在则跳过。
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
COLORS = 8   # 提取主色数量
DEFAULT_PATHS = [r""]   # 双击运行时在此填写默认路径
# =========================================

SRC_EXTS = ('.png','.jpg','.jpeg','.webp')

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
        with Image.open(src) as im:
            im = im.convert('RGB')
            q = im.quantize(colors=COLORS)
            palette = q.getpalette()
            counts = sorted(q.getcolors(), reverse=True)
            lines = ["文件: %s" % os.path.basename(src)]
            for cnt, idx in counts:
                r, g, b = palette[idx*3], palette[idx*3+1], palette[idx*3+2]
                lines.append("#%02X%02X%02X  RGB(%d,%d,%d)  像素数:%d" % (r, g, b, r, g, b, cnt))
        dst = os.path.splitext(src)[0] + '_配色.txt'
        with open(dst, 'w', encoding='utf-8') as f:
            f.write("\n".join(lines))
        print("配色提取完成:", os.path.basename(dst))

if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a.strip()]
    main(args if args else [p for p in DEFAULT_PATHS if p.strip()])
