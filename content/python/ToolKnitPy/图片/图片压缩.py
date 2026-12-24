# -*- coding: utf-8 -*-
"""
图片压缩（Pillow）
来源: ToolKnit Desktop 的「图片压缩」工具（toolknit_image_compress）
用法:
    1) 拖放一个或多个文件/文件夹到本脚本图标上
    2) 命令行: python 图片压缩.py 路径1 路径2 ...
    3) 双击运行: 使用下方 DEFAULT_PATHS 兜底路径

行为: 递归收集图片, 按质量参数压缩, 输出 _压缩 后缀文件。已存在则跳过。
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
QUALITY = 75   # JPEG/WebP 质量 (1-100)
PNG_OPTIMIZE = True
DEFAULT_PATHS = [r""]   # 双击运行时在此填写默认路径
# =========================================

SRC_EXTS = ('.jpg','.jpeg','.png','.webp')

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
    files = [f for f in collect(paths) if not f.endswith('_压缩' + os.path.splitext(f)[1])]
    if not files:
        print("[提示] 未找到图片"); return
    for src in files:
        ext = os.path.splitext(src)[1]
        dst = os.path.splitext(src)[0] + '_压缩' + ext
        if os.path.exists(dst):
            print("跳过(已存在):", os.path.basename(dst)); continue
        with Image.open(src) as im:
            if ext.lower() in ('.jpg', '.jpeg'):
                im.convert('RGB').save(dst, 'JPEG', quality=QUALITY, optimize=True)
            elif ext.lower() == '.webp':
                im.save(dst, 'WEBP', quality=QUALITY)
            else:
                im.save(dst, 'PNG', optimize=PNG_OPTIMIZE)
        old = os.path.getsize(src); new = os.path.getsize(dst)
        print("压缩完成:", os.path.basename(dst), "%d -> %d KB" % (old // 1024, new // 1024))

if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a.strip()]
    main(args if args else [p for p in DEFAULT_PATHS if p.strip()])
