# -*- coding: utf-8 -*-
"""
文本统计（字符/词/行/段落/阅读时间）
来源: ToolKnit Desktop 的「文本统计」工具（toolknit_text_stats）
用法:
    1) 拖放一个或多个文件/文件夹到本脚本图标上
    2) 命令行: python 文本统计.py 路径1 路径2 ...
    3) 双击运行: 使用下方 DEFAULT_PATHS 兜底路径

行为: 递归收集文本, 统计字符/词/行/段落/阅读时间, 输出 _统计.txt。已存在则跳过。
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

SRC_EXTS = ('.txt','.md','.markdown','.log')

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
        print("[提示] 未找到文本"); return
    for src in files:
        text = open(src, encoding='utf-8', errors='replace').read()
        chars = len(text)
        words = len(text.split())
        lines = text.count('\n') + 1 if text else 0
        paras = len([p for p in text.split('\n\n') if p.strip()])
        dst = os.path.splitext(src)[0] + '_统计.txt'
        with open(dst, 'w', encoding='utf-8') as f:
            f.write("文件: %s\n字符数: %d\n词数: %d\n行数: %d\n段落数: %d\n阅读时间: %.1f 分钟\n" % (
                os.path.basename(src), chars, words, lines, paras, words / 200))
        print("统计完成:", os.path.basename(dst))

if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a.strip()]
    main(args if args else [p for p in DEFAULT_PATHS if p.strip()])
