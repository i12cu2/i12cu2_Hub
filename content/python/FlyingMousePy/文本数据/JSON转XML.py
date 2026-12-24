# -*- coding: utf-8 -*-
"""
JSON -> XML（对象转元素，数组转重复元素）
用法:
    1) 拖放文件/文件夹到本脚本图标上
    2) 命令行: python JSON转XML.py 路径1 路径2 ...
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
ROOT_NAME = "root"   # 根元素名
DEFAULT_PATHS = [r""]
# ===============================

SRC_EXTS = ('.json',)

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

def _build(parent, name, value):
    if isinstance(value, dict):
        el = ET.SubElement(parent, str(name))
        for k, v in value.items():
            _build(el, k.lstrip("@"), v)
        return el
    if isinstance(value, list):
        for v in value: _build(parent, name, v)
        return None
    el = ET.SubElement(parent, str(name)); el.text = str(value)
    return el

def main(paths):
    files = collect(paths)
    if not files: print("[提示] 未找到 JSON"); return
    for src in files:
        dst = out_path(src, ".xml")
        if os.path.exists(dst): print("跳过:", os.path.basename(dst)); continue
        try:
            data = _json.load(open(src, encoding="utf-8"))
            root = ET.Element(ROOT_NAME)
            if isinstance(data, dict):
                for k, v in data.items(): _build(root, k, v)
            elif isinstance(data, list):
                for v in data: _build(root, "item", v)
            else:
                root.text = str(data)
            ET.ElementTree(root).write(dst, encoding="utf-8", xml_declaration=True)
            print("成功:", os.path.basename(dst))
        except Exception as e:
            print("失败:", os.path.basename(src), ":", e)

if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a.strip()]
    main(args if args else [p for p in DEFAULT_PATHS if p.strip()])
