# -*- coding: utf-8 -*-
"""
PDF 转 Markdown（PyMuPDF 提取 + 可选 AI 整理）
来源: ToolKnit Desktop 的「PDF 转 Markdown」工具（toolknit_pdf_ai_markdown）
用法:
    1) 拖放一个或多个文件/文件夹到本脚本图标上
    2) 命令行: python PDF转Markdown.py 路径1 路径2 ...
    3) 双击运行: 使用下方 DEFAULT_PATHS 兜底路径

行为: 递归收集 PDF, 提取文本写入 Markdown（可选 AI 整理）, 输出 _md.md。已存在则跳过。
依赖: PyMuPDF（自动安装）+ AI 环境变量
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

fitz = _ensure('PyMuPDF', 'fitz')
def _ai_chat(messages, temperature=0.3):
    """调用 OpenAI 兼容接口。环境变量: OPENAI_API_KEY / OPENAI_BASE_URL / OPENAI_MODEL"""
    import json as _json
    import urllib.request as _ur
    key = os.environ.get("OPENAI_API_KEY", "")
    if not key:
        return None
    base = os.environ.get("OPENAI_BASE_URL", "https://api.openai.com/v1").rstrip("/")
    model = os.environ.get("OPENAI_MODEL", "gpt-4o-mini")
    body = _json.dumps({"model": model, "messages": messages, "temperature": temperature}).encode("utf-8")
    req = _ur.Request(base + "/chat/completions", data=body,
                      headers={"Content-Type": "application/json", "Authorization": "Bearer " + key})
    try:
        with _ur.urlopen(req, timeout=120) as resp:
            data = _json.loads(resp.read().decode("utf-8"))
        return data["choices"][0]["message"]["content"]
    except Exception as e:
        print("[AI] 调用失败: %s" % e)
        return None


# ======== CONFIG 配置区（按需修改） ========
USE_AI = False   # True 时用 AI 整理为阅读指南
DEFAULT_PATHS = [r""]   # 双击运行时在此填写默认路径
# =========================================

SRC_EXTS = ('.pdf',)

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
    files = [f for f in collect(paths) if not f.endswith('_md.md')]
    if not files:
        print("[提示] 未找到 PDF 文件"); return
    for src in files:
        dst = os.path.splitext(src)[0] + '_md.md'
        if os.path.exists(dst):
            print("跳过(已存在):", os.path.basename(dst)); continue
        doc = fitz.open(src)
        parts = []
        for page in doc:
            parts.append(page.get_text())
        doc.close()
        text = "\n\n".join(parts)
        if USE_AI:
            c = _ai_chat([{"role": "system", "content": "把以下PDF文本整理为结构化Markdown"},
                          {"role": "user", "content": text[:8000]}])
            if c:
                text = c
        with open(dst, 'w', encoding='utf-8') as f:
            f.write(text)
        print("转换完成:", os.path.basename(dst))

if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a.strip()]
    main(args if args else [p for p in DEFAULT_PATHS if p.strip()])
