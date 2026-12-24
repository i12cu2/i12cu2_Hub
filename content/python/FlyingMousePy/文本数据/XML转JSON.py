# -*- coding: utf-8 -*-
"""
XML -> JSON（属性加 @，重复子元素转数组）
用法:
    1) 拖放文件/文件夹到本脚本图标上
    2) 命令行: python XML转JSON.py 路径1 路径2 ...
    3) 双击运行: 用 CONFIG 区 DEFAULT_PATHS
依赖: 无（标准库）
"""
import os
import sys
import subprocess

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
            print("[依赖] 安装 %s 失败: %s" % (pkg, e)); sys.exit(1)

import json as _json

# ======== CONFIG 配置区 ========
INDENT = 2
DEFAULT_PATHS = [r""]
# ===============================

SRC_EXTS = ('.xml',)

def collect(paths, exts=None):
    exts = exts or SRC_EXTS
    files = []
    for p in paths:
        p = p.strip().strip('"')
        if os.path.isdir(p):
            for root, _, names in os.walk(p):
                for n in names:
                    if n.lower().endswith(exts): files.append(os.path.join(root, n))
        elif os.path.isfile(p) and p.lower().endswith(exts):
            files.append(p)
    return files

def out_path(src, suffix):
    return os.path.splitext(src)[0] + suffix

import xml.etree.ElementTree as ET

def _conv(el):
    children = list(el)
    if not children:
        return (el.text or "").strip()
    out = {}
    for k, v in el.attrib.items(): out["@" + k] = v
    for ch in children:
        v = _conv(ch)
        if ch.tag in out:
            if not isinstance(out[ch.tag], list): out[ch.tag] = [out[ch.tag]]
            out[ch.tag].append(v)
        else:
            out[ch.tag] = v
    if el.text and el.text.strip(): out["#text"] = el.text.strip()
    return out

def main(paths):
    files = collect(paths)
    if not files: print("[提示] 未找到 XML"); return
    for src in files:
        dst = out_path(src, ".json")
        if os.path.exists(dst): print("跳过:", os.path.basename(dst)); continue
        try:
            root = ET.parse(src).getroot()
            data = {root.tag: _conv(root)}
            open(dst, "w", encoding="utf-8").write(_json.dumps(data, ensure_ascii=False, indent=INDENT))
            print("成功:", os.path.basename(dst))
        except Exception as e:
            print("失败:", os.path.basename(src), ":", e)

if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a.strip()]
    main(args if args else [p for p in DEFAULT_PATHS if p.strip()])
