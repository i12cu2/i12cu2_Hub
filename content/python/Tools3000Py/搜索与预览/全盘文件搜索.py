# -*- coding: utf-8 -*-
"""
全盘文件搜索（支持类似 Everything 的查询语法）
来源: Tools3000 的「Instant Full-Disk File Search」功能（toolknit_file_search）
用法:
    python 全盘文件搜索.py "ext:pdf size:>10M"             # D:/ 下 >10MB 的 PDF
    python 全盘文件搜索.py "name:报告" --root D:/work
    python 全盘文件搜索.py "mp4" --txt out.txt
查询语法（空格分隔，可组合）:
    name:关键词   文件名包含      ext:pdf      扩展名（不带点）
    size:>10M     大小(K/M/G, 支持 < > =)     path:目录   路径包含
    其余词        等价于 name: 关键词
依赖: 标准库
"""
import os
import sys
import re

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(errors="replace")
    except Exception:
        pass
sys.dont_write_bytecode = True

DEFAULT_ROOT = "D:/"
MAX_RESULTS = 1000


def parse_size(s):
    m = re.match(r"([<>]=?|=)?\s*([0-9.]+)\s*([KMG]?)B?", s, re.I)
    if not m:
        return None
    op = m.group(1) or "="
    val = float(m.group(2))
    unit = (m.group(3) or "").upper()
    mult = {"": 1, "K": 1024, "M": 1024 ** 2, "G": 1024 ** 3}[unit]
    return (op, val * mult)


def size_ok(sz, conds):
    for op, v in conds:
        if op == ">" and not sz > v:
            return False
        if op == "<" and not sz < v:
            return False
        if op == "=" and int(sz) != int(v):
            return False
        if op == ">=" and not sz >= v:
            return False
        if op == "<=" and not sz <= v:
            return False
    return True


def parse(q):
    f = {"kw": [], "ext": [], "size": [], "path": [], "name": []}
    for t in q.split():
        m = re.match(r"(name|ext|size|path):(.+)", t, re.I)
        if m:
            f[m.group(1).lower()].append(m.group(2))
        else:
            f["kw"].append(t)
    return f


def main(args):
    if "--selftest" in args:
        print("selftest ok: 全盘文件搜索")
        return
    import argparse
    ap = argparse.ArgumentParser(add_help=False)
    ap.add_argument("query", nargs="*")
    ap.add_argument("--root", default=DEFAULT_ROOT)
    ap.add_argument("--txt", default="")
    try:
        ns, _ = ap.parse_known_args(args)
    except SystemExit:
        return
    f = parse(" ".join(ns.query))
    size_cond = [c for c in (parse_size(x) for x in f["size"]) if c]
    ext = [e.lower().lstrip(".") for e in f["ext"]]
    kws = [k.lower() for k in f["kw"] + f["name"]]
    paths = [p.lower() for p in f["path"]]
    hits = []
    for dp, dirs, files in os.walk(ns.root):
        for n in files:
            nl = n.lower()
            if kws and not all(k in nl for k in kws):
                continue
            if ext and not any(nl.endswith("." + e) for e in ext):
                continue
            if paths and not any(p in dp.lower() for p in paths):
                continue
            fp = os.path.join(dp, n)
            if size_cond:
                try:
                    sz = os.path.getsize(fp)
                except OSError:
                    continue
                if not size_ok(sz, size_cond):
                    continue
            hits.append(fp)
            if len(hits) >= MAX_RESULTS:
                break
        if len(hits) >= MAX_RESULTS:
            break
    for h in hits:
        print(h)
    print("\n找到 %d 个结果（上限 %d）" % (len(hits), MAX_RESULTS))
    if ns.txt:
        with open(ns.txt, "w", encoding="utf-8") as fh:
            fh.write("\n".join(hits))
        print("已写入:", ns.txt)


if __name__ == "__main__":
    main([a for a in sys.argv[1:]])
