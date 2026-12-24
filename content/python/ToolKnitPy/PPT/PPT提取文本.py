# -*- coding: utf-8 -*-
"""
PPTX 提取文本（标题/正文/备注 -> Markdown）
来源: ToolKnit Desktop 的「PPT AI 文本提取」工具（toolknit_ppt_text）
用法:
    1) 拖放一个或多个文件/文件夹到本脚本图标上
    2) 命令行: python PPT提取文本.py 路径1 路径2 ...
    3) 双击运行: 使用下方 DEFAULT_PATHS 兜底路径

行为: 递归收集 PPTX, 提取每页文本和备注写入 Markdown, 输出 _文本.md。已存在则跳过。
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

def main(paths):
    files = [f for f in collect(paths) if not f.endswith('_文本.md')]
    if not files:
        print("[提示] 未找到 PPTX 文件"); return
    for src in files:
        dst = os.path.splitext(src)[0] + '_文本.md'
        if os.path.exists(dst):
            print("跳过(已存在):", os.path.basename(dst)); continue
        prs = pptx.Presentation(src)
        lines = []
        for i, slide in enumerate(prs.slides, 1):
            lines.append("## 第 %d 页" % i)
            for shape in slide.shapes:
                if shape.has_text_frame and shape.text_frame.text.strip():
                    lines.append(shape.text_frame.text.strip())
            if slide.has_notes_slide:
                note = slide.notes_slide.notes_text_frame.text.strip()
                if note:
                    lines.append("> 备注: " + note)
            lines.append("")
        with open(dst, 'w', encoding='utf-8') as f:
            f.write("\n".join(lines))
        print("提取完成:", os.path.basename(dst))

if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a.strip()]
    main(args if args else [p for p in DEFAULT_PATHS if p.strip()])
