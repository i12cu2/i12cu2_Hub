# -*- coding: utf-8 -*-
"""
Markdown 转 HTML（markdown-it 风格，标准库简化版）
来源: ToolKnit Desktop 的「Markdown 编辑器」工具（toolknit_markdown_html）
用法:
    命令行: python Markdown转HTML.py [参数...]
    无参数运行时使用下方 CONFIG 配置区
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

md = _ensure('markdown', 'markdown')

# ======== CONFIG 配置区（按需修改） ========
INPUT = r'doc.md'
OUTPUT = r'doc.html'
# =========================================

def main(args):
    src = args[0] if args else INPUT
    dst = args[1] if len(args) > 1 else OUTPUT
    if not os.path.isfile(src):
        print("未找到文件:", src); return
    if os.path.exists(dst):
        print("跳过(已存在):", dst); return
    text = open(src, encoding='utf-8', errors='replace').read()
    html = md.markdown(text, extensions=['tables', 'fenced_code'])
    page = "<!DOCTYPE html><html><head><meta charset='utf-8'></head><body>\n" + html + "\n</body></html>"
    with open(dst, 'w', encoding='utf-8') as f:
        f.write(page)
    print("转换完成:", dst)

if __name__ == "__main__":
    main([a for a in sys.argv[1:] if a.strip()])
