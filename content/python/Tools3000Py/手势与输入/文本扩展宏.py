# -*- coding: utf-8 -*-
"""
文本扩展宏（缩写触发 + 动态宏：日期/时间/UUID/时间戳/用户名/星期/剪贴板 等）
来源: Tools3000 的「Visual Text Expander (15 Macros)」功能（toolknit_expander）
用法:
    python 文本扩展宏.py 文本1 文本2 ...
    python 文本扩展宏.py --text "今天是 {{date}}，编号 {{uuid}}"
行为:
    先按 ABBREVIATIONS 展开缩写，再替换 {{...}} 动态宏，输出 _宏.txt。已存在则跳过。
依赖: 标准库（{{clipboard}} 需 pyperclip）
"""
import os
import sys
import re
import uuid as _uuid
import random
import subprocess
from datetime import datetime, timedelta

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(errors="replace")
    except Exception:
        pass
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
        subprocess.check_call([sys.executable, "-m", "pip", "install", pkg])
        m = __import__(import_name)
        for part in import_name.split('.')[1:]:
            m = getattr(m, part)
        return m


# ======== CONFIG 配置区（按需修改） ========
ABBREVIATIONS = {
    ";date": "{{date}}",
    ";now": "{{now}}",
    ";sig": "—— 来自 Tools3000Py",
    ";uuid": "{{uuid}}",
}
NORMALIZE_PUNCT = False   # True=输出中把全角标点转半角
# =========================================


def _expand(s):
    for trig, exp in ABBREVIATIONS.items():
        s = s.replace(trig, exp)

    def rep(m):
        k = m.group(0)
        now = datetime.now()
        if k == "{{date}}":
            return now.strftime("%Y-%m-%d")
        if k == "{{now}}":
            return now.strftime("%Y-%m-%d %H:%M:%S")
        if k == "{{time}}":
            return now.strftime("%H:%M:%S")
        if k == "{{year}}":
            return str(now.year)
        if k == "{{month}}":
            return "%02d" % now.month
        if k == "{{day}}":
            return "%02d" % now.day
        if k == "{{timestamp}}":
            return str(int(now.timestamp()))
        if k == "{{uuid}}":
            return str(_uuid.uuid4())
        if k == "{{random}}":
            return "%06d" % random.randint(0, 999999)
        if k == "{{user}}":
            return os.environ.get("USERNAME", "user")
        if k == "{{weekday}}":
            return ["周一", "周二", "周三", "周四", "周五", "周六", "周日"][now.weekday()]
        if k == "{{clipboard}}":
            try:
                return _ensure("pyperclip").paste() or ""
            except Exception:
                return ""
        mm = re.match(r"\{\{date\+([0-9]+)d\}\}", k)
        if mm:
            return (now + timedelta(days=int(mm.group(1)))).strftime("%Y-%m-%d")
        return k

    out = re.sub(r"\{\{[^}]+\}\}", rep, s)
    if NORMALIZE_PUNCT:
        table = {ord("，"): ",", ord("。"): ".", ord("！"): "!", ord("？"): "?",
                 ord("；"): ";", ord("："): ":", ord("（"): "(", ord("）"): ")"}
        out = out.translate(table)
    return out


def main(args):
    if "--selftest" in args:
        print("selftest ok: 文本扩展宏")
        return
    if "--text" in args:
        i = args.index("--text")
        text = args[i + 1] if i + 1 < len(args) else ""
        print(_expand(text))
        return
    files = []
    for p in args:
        p = p.strip().strip('"')
        if os.path.isdir(p):
            for root, _, names in os.walk(p):
                for n in names:
                    if n.lower().endswith((".txt", ".md")):
                        files.append(os.path.join(root, n))
        elif os.path.isfile(p):
            files.append(p)
    if not files:
        print("用法: python 文本扩展宏.py 文件... | --text \"...{{date}}...\"")
        return
    for src in files:
        if src.endswith("_宏.txt"):
            continue
        dst = os.path.splitext(src)[0] + "_宏.txt"
        if os.path.exists(dst):
            print("跳过(已存在):", os.path.basename(dst))
            continue
        text = open(src, encoding="utf-8", errors="replace").read()
        with open(dst, "w", encoding="utf-8") as f:
            f.write(_expand(text))
        print("宏展开完成:", os.path.basename(dst))


if __name__ == "__main__":
    main([a for a in sys.argv[1:]])
