# -*- coding: utf-8 -*-
"""
文本格式化（大写/小写/去空行/排序等）
来源: ToolKnit Desktop 的「文本格式化」工具（toolknit_text_format）
用法:
    1) 拖放一个或多个文件/文件夹到本脚本图标上
    2) 命令行: python 文本格式化.py 路径1 路径2 ...
    3) 双击运行: 使用下方 DEFAULT_PATHS 兜底路径

行为: 递归收集文本, 按配置的 ACTION 做文本变换, 输出 _格式化 后缀文件。已存在则跳过。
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
ACTION = 'trimLines'   # uppercase/lowercase/titlecase/capitalize/trimSpaces/trimLines/removeEmptyLines/removeDuplicateLines/sortAsc/sortDesc/addLineNumbers/removeLineNumbers/reverseLines/reverseText/toHalfWidth/toFullWidth
DEFAULT_PATHS = [r""]   # 双击运行时在此填写默认路径
# =========================================

SRC_EXTS = ('.txt','.md','.log')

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
        a = ACTION
        if a == 'uppercase': text = text.upper()
        elif a == 'lowercase': text = text.lower()
        elif a == 'titlecase': text = text.title()
        elif a == 'capitalize': text = text.capitalize()
        elif a == 'trimSpaces': text = "\n".join(l.strip() for l in text.splitlines())
        elif a == 'trimLines': text = "\n".join(l.strip() for l in text.splitlines() if l.strip())
        elif a == 'removeEmptyLines': text = "\n".join(l for l in text.splitlines() if l.strip())
        elif a == 'removeDuplicateLines':
            seen = set(); out = []
            for l in text.splitlines():
                if l not in seen: seen.add(l); out.append(l)
            text = "\n".join(out)
        elif a == 'sortAsc': text = "\n".join(sorted(text.splitlines()))
        elif a == 'sortDesc': text = "\n".join(sorted(text.splitlines(), reverse=True))
        elif a == 'addLineNumbers': text = "\n".join("%d. %s" % (i+1, l) for i, l in enumerate(text.splitlines()))
        elif a == 'removeLineNumbers':
            import re
            text = "\n".join(re.sub(r'^\d+[\.\)]?\s*', '', l) for l in text.splitlines())
        elif a == 'reverseLines': text = "\n".join(reversed(text.splitlines()))
        elif a == 'reverseText': text = text[::-1]
        elif a == 'toHalfWidth':
            text = "".join(chr(ord(c) - 0xFEE0) if 0xFF01 <= ord(c) <= 0xFF5E else (' ' if ord(c) == 0x3000 else c) for c in text)
        elif a == 'toFullWidth':
            text = "".join(chr(ord(c) + 0xFEE0) if 0x21 <= ord(c) <= 0x7E else (' ' if c == ' ' else c) for c in text)
        dst = os.path.splitext(src)[0] + '_格式化' + os.path.splitext(src)[1]
        if os.path.exists(dst):
            print("跳过(已存在):", os.path.basename(dst)); continue
        with open(dst, 'w', encoding='utf-8') as f:
            f.write(text)
        print("格式化完成:", os.path.basename(dst))

if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a.strip()]
    main(args if args else [p for p in DEFAULT_PATHS if p.strip()])
