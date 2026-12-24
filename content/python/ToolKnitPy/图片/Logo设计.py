# -*- coding: utf-8 -*-
"""
Logo 设计（AI 生成 SVG）
来源: ToolKnit Desktop 的「Logo 设计」工具（toolknit_logo_design）
用法:
    命令行: python Logo设计.py [参数...]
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
PROMPT = '一个简约的科技公司 Logo，蓝色'   # 设计描述
OUTPUT_PATH = r'logo.svg'
# =========================================

def main(args):
    prompt = args[0] if args else PROMPT
    out = args[1] if len(args) > 1 else OUTPUT_PATH
    if os.path.exists(out):
        print("跳过(已存在):", out); return
    content = _ai_chat([
        {"role": "system", "content": "你是Logo设计师，只输出SVG代码，不要解释。"},
        {"role": "user", "content": "设计Logo：" + prompt},
    ])
    if content is None:
        content = '<svg xmlns="http://www.w3.org/2000/svg" width="200" height="200"><rect width="200" height="200" fill="#2563eb"/><text x="100" y="110" text-anchor="middle" fill="white" font-size="28">LOGO</text></svg>'
    with open(out, 'w', encoding='utf-8') as f:
        f.write(content)
    print("Logo 已生成:", out)

if __name__ == "__main__":
    main([a for a in sys.argv[1:] if a.strip()])
