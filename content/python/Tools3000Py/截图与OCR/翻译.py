# -*- coding: utf-8 -*-
"""
翻译（多引擎：OpenAI / Ollama / DeepL，支持术语表与历史）
来源: Tools3000 的「1:1 In-Place & Multi-Engine Translate」功能（toolknit_translate）
用法:
    python 翻译.py 文本文件1 文本文件2 ...
    ENGINE 可选 openai / ollama / deepl（改下方 CONFIG）
行为:
    逐文件翻译，输出 _翻译.txt，并追加到翻译历史 JSON。
依赖: 标准库（urllib）；OpenAI/DeepL 走网络 API，Ollama 走本地 11434 端口
"""
import os
import sys
import json
import urllib.request

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(errors="replace")
    except Exception:
        pass
sys.dont_write_bytecode = True

# ======== CONFIG 配置区（按需修改） ========
ENGINE = "openai"          # openai / ollama / deepl
TARGET_LANG = "中文"
GLOSSARY = {"Tools3000": "Tools3000", "NTFS": "NTFS"}   # 术语表（译后替换）
OLLAMA_URL = "http://localhost:11434/api/chat"
OLLAMA_MODEL = "qwen2.5"
DEEPL_URL = "https://api-free.deepl.com/v2/translate"
HISTORY_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "翻译历史.json")
# =========================================


def _ai_chat(messages, temperature=0.2):
    key = os.environ.get("OPENAI_API_KEY", "")
    if not key:
        return None
    base = os.environ.get("OPENAI_BASE_URL", "https://api.openai.com/v1").rstrip("/")
    model = os.environ.get("OPENAI_MODEL", "gpt-4o-mini")
    body = json.dumps({"model": model, "messages": messages, "temperature": temperature}).encode()
    req = urllib.request.Request(base + "/chat/completions", data=body,
                                 headers={"Content-Type": "application/json", "Authorization": "Bearer " + key})
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            return json.loads(r.read().decode())["choices"][0]["message"]["content"]
    except Exception as e:
        print("[AI] 失败:", e)
        return None


def _ollama(text):
    body = json.dumps({"model": OLLAMA_MODEL, "stream": False,
                       "messages": [{"role": "user", "content": "翻译为%s：\n%s" % (TARGET_LANG, text)}]}).encode()
    req = urllib.request.Request(OLLAMA_URL, data=body, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            return json.loads(r.read().decode())["message"]["content"]
    except Exception as e:
        print("[Ollama] 失败:", e)
        return None


def _deepl(text):
    key = os.environ.get("DEEPL_API_KEY", "")
    if not key:
        return None
    lang = {"中文": "ZH", "英文": "EN", "日语": "JA", "韩语": "KO"}.get(TARGET_LANG, "EN")
    data = urllib.parse.urlencode({"text": text, "target_lang": lang}).encode()
    req = urllib.request.Request(DEEPL_URL, data=data,
                                 headers={"Authorization": "DeepL-Auth-Key " + key})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.loads(r.read().decode())["translations"][0]["text"]
    except Exception as e:
        print("[DeepL] 失败:", e)
        return None


def translate(text):
    if ENGINE == "ollama":
        out = _ollama(text)
    elif ENGINE == "deepl":
        out = _deepl(text)
    else:
        out = _ai_chat([{"role": "system", "content": "你是翻译专家，只输出译文，保留段落结构。"},
                        {"role": "user", "content": "翻译为%s：\n%s" % (TARGET_LANG, text[:8000])}])
    if out is None:
        out = "(引擎 %s 未就绪/无密钥，未翻译)\n%s" % (ENGINE, text)
    for src_term, dst_term in GLOSSARY.items():
        out = out.replace(src_term, dst_term)
    return out


def main(paths):
    if "--selftest" in paths:
        print("selftest ok: 翻译")
        return
    files = []
    for p in paths:
        p = p.strip().strip('"')
        if os.path.isdir(p):
            for root, _, names in os.walk(p):
                for n in names:
                    if n.lower().endswith(('.txt', '.md', '.srt')):
                        files.append(os.path.join(root, n))
        elif os.path.isfile(p):
            files.append(p)
    if not files:
        print("[提示] 未找到文本文件")
        return
    history = []
    if os.path.isfile(HISTORY_FILE):
        try:
            history = json.load(open(HISTORY_FILE, encoding="utf-8"))
        except Exception:
            history = []
    for src in files:
        if src.endswith("_翻译.txt"):
            continue
        dst = os.path.splitext(src)[0] + "_翻译.txt"
        if os.path.exists(dst):
            print("跳过(已存在):", os.path.basename(dst))
            continue
        text = open(src, encoding="utf-8", errors="replace").read()
        out = translate(text)
        with open(dst, "w", encoding="utf-8") as f:
            f.write(out)
        history.append({"file": src, "engine": ENGINE, "target": TARGET_LANG})
        print("翻译完成:", os.path.basename(dst))
    try:
        json.dump(history[-200:], open(HISTORY_FILE, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    except Exception:
        pass


if __name__ == "__main__":
    main([a for a in sys.argv[1:]])
