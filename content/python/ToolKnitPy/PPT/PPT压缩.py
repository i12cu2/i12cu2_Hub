# -*- coding: utf-8 -*-
"""
PPTX 压缩（去重媒体 + 重新打包）
来源: ToolKnit Desktop 的「PPT 压缩」工具（toolknit_ppt_compress）
用法:
    1) 拖放一个或多个文件/文件夹到本脚本图标上
    2) 命令行: python PPT压缩.py 路径1 路径2 ...
    3) 双击运行: 使用下方 DEFAULT_PATHS 兜底路径

行为: 递归收集 PPTX, 去重媒体文件后重新打包, 输出 _压缩.pptx。已存在则跳过。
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
# （无需配置）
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

import zipfile, hashlib
def main(paths):
    files = [f for f in collect(paths) if not f.endswith('_压缩.pptx')]
    if not files:
        print("[提示] 未找到 PPTX 文件"); return
    for src in files:
        dst = os.path.splitext(src)[0] + '_压缩.pptx'
        if os.path.exists(dst):
            print("跳过(已存在):", os.path.basename(dst)); continue
        seen = set(); new_items = []
        with zipfile.ZipFile(src) as z:
            for item in z.infolist():
                data = z.read(item.filename)
                if item.filename.startswith('ppt/media/'):
                    h = hashlib.sha256(data).digest()
                    if h in seen:
                        continue
                    seen.add(h)
                new_items.append((item.filename, data))
        with zipfile.ZipFile(dst, 'w', zipfile.ZIP_DEFLATED) as z:
            for name, data in new_items:
                z.writestr(name, data)
        print("压缩完成:", os.path.basename(dst))

if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a.strip()]
    main(args if args else [p for p in DEFAULT_PATHS if p.strip()])
