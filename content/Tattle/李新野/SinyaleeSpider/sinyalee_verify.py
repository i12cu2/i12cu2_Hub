# -*- coding: utf-8 -*-
"""
Sinyalee 归档校验脚本
=====================

检查归档是否满足规范, 有问题时给出明确报告并以非 0 退出码结束 (便于 CI/批处理):

  1. 目录与文件名: SinyaleeBlogs/<年>/<年>.<月>.<日><标题> (<分类>).txt
     月、日必须补零; 文件名不得含 Windows 非法字符; 文件必须在其日期对应的年份目录里
  2. 文件头: 必须依次含 标题 / 链接 / 分类 / 日期 四个字段和一条 ===== 分隔线,
     且正文不重复文件头 (即头与分隔线只出现一次)
  3. 内容: 标题非空; 链接含 ?p=<数字>; 日期可解析; 正文非必填
  4. 唯一性: 同一文章 ID 不得出现在多个文件; 同一路径不得重复
  5. 索引一致性:
     - manifest.json 的 path 必须指向真实存在的文件, filename/date/categories 与文件一致
     - 时间线.md 每条记录都指向存在的文件, 且覆盖全部文章
  7. 单一项目结构: 若存在旧的 分类归档/ 目录会给出提示(非错误), 可手动删除
  8. 汇总: 文章数、年份分布、分类分布、非文章文件

用法:
  python sinyalee_verify.py
  python sinyalee_verify.py --snapshot-dir 更新至2026.11.18
  python sinyalee_verify.py --quiet          # 只输出汇总与错误
"""
import argparse
import json
import os
import re
import sys
from collections import Counter

ARCHIVE_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BLOG_DIR = os.path.join(ARCHIVE_ROOT, "SinyaleeBlogs")
DEFAULT_SNAPSHOT = "更新至2026.11.18"
SEP = "=" * 50
NAME_RE = re.compile(r"^(?P<year>\d{4})\.(?P<month>\d{2})\.(?P<day>\d{2})(?P<title>.+) \((?P<cats>.*)\)\.txt$")
_BAD_CHARS = re.compile(r'[<>:"/\\|?*\x00-\x1f]')

problems = []   # (level, where, message)


def add(level, where, message):
    problems.append((level, where, message))


def parse_header(text):
    """返回 (fields, body, sep_count)。"""
    seps = [m.start() for m in re.finditer(r"^={10,}\s*$", text, re.M)]
    if seps:
        first = seps[0]
        head = text[:first]
        body = text[first:].split("\n", 1)[1] if "\n" in text[first:] else ""
    else:
        head, body = text, ""
    fields = {}
    for line in head.splitlines():
        if ":" in line:
            k, v = line.split(":", 1)
            fields.setdefault(k.strip(), v.strip())
        elif "：" in line:
            k, v = line.split("：", 1)
            fields.setdefault(k.strip(), v.strip())
    return fields, body, len(seps)


def parse_cn_date(text):
    m = re.match(r"^(\d{4})年(\d{1,2})月(\d{1,2})日", (text or "").strip())
    if not m:
        return None
    return "%04d-%02d-%02d" % tuple(int(x) for x in m.groups())


def scan():
    articles = []     # 文章记录
    others = []       # 非文章文件
    if not os.path.isdir(BLOG_DIR):
        add("ERROR", BLOG_DIR, "SinyaleeBlogs 目录不存在")
        return articles, others
    for dirpath, dirnames, filenames in os.walk(BLOG_DIR):
        for fn in sorted(filenames):
            full = os.path.join(dirpath, fn)
            rel = os.path.relpath(full, ARCHIVE_ROOT).replace(os.sep, "/")
            if not fn.lower().endswith(".txt"):
                add("WARN", rel, "非 txt 文件, 未纳入归档校验")
                continue
            try:
                text = open(full, encoding="utf-8", errors="ignore").read()
            except OSError as e:
                add("ERROR", rel, f"无法读取: {e}")
                continue
            fields, body, seps = parse_header(text)
            url = fields.get("链接", "")
            pm = re.search(r"[?&]p=(\d+)", url)
            if not pm:
                others.append((rel, url or "（无链接）"))
                continue
            rec = {
                "rel": rel,
                "full": full,
                "path": rel,
                "filename": fn,
                "title": fields.get("标题", ""),
                "url": url,
                "post_id": pm.group(1),
                "categories": [c.strip() for c in fields.get("分类", "").split(",") if c.strip()],
                "date_header": fields.get("日期", ""),
                "date": parse_cn_date(fields.get("日期", "")),
                "body": body,
                "seps": seps,
            }
            articles.append(rec)
    return articles, others


def check_files(articles):
    for rec in articles:
        rel, fn = rec["rel"], rec["filename"]
        m = NAME_RE.match(fn)
        if not m:
            add("ERROR", rel, "文件名不符合 <年>.<月>.<日><标题> (<分类>).txt")
        else:
            if m.group("month") != "%02d" % int(m.group("month")) or m.group("day") != "%02d" % int(m.group("day")):
                add("ERROR", rel, "月份或日期未补零")
            parent = os.path.basename(os.path.dirname(rec["full"]))
            if parent != m.group("year"):
                add("ERROR", rel, f"文件所在年份目录为 {parent}, 与文件名年份 {m.group('year')} 不一致")
            if rec["date"] and m.group(0)[:10].replace(".", "-") != rec["date"]:
                add("WARN", rel, f"文件名日期 {m.group(0)[:10]} 与文件头日期 {rec['date']} 不一致")
        if _BAD_CHARS.search(fn):
            add("ERROR", rel, "文件名含 Windows 非法字符")
        # 文件头
        for key in ("标题", "链接", "分类", "日期"):
            if key not in (rec["title"] and "标题" or "", ) and key not in open(rec["full"], encoding="utf-8", errors="ignore").read()[:400]:
                add("ERROR", rel, f"文件头缺少「{key}:」字段")
        if rec["seps"] != 1:
            add("ERROR", rel, f"分隔线应恰好 1 条, 实际 {rec['seps']} 条 (可能文件头被重复写入)")
        if not rec["title"]:
            add("ERROR", rel, "标题为空")
        if not rec["date"]:
            add("ERROR", rel, f"日期无法解析: {rec['date_header']!r}")
        head = open(rec["full"], encoding="utf-8", errors="ignore").read(400)
        if head.count("标题:") != 1:
            add("ERROR", rel, "文件头出现多个「标题:」, 疑似重复拼接")


def check_unique(articles):
    by_id = {}
    for rec in articles:
        by_id.setdefault(rec["post_id"], []).append(rec)
    for pid, recs in by_id.items():
        if len(recs) > 1:
            add("ERROR", "?p=" + pid, "同一文章存在多个文件: " + ", ".join(r["rel"] for r in recs))
    paths = Counter(r["rel"] for r in articles)
    for p, n in paths.items():
        if n > 1:
            add("ERROR", p, f"路径重复 {n} 次")


def check_manifest(articles, snapshot_dir):
    mp = os.path.join(snapshot_dir, "manifest.json")
    if not os.path.exists(mp):
        add("ERROR", mp, "manifest.json 不存在")
        return
    try:
        man = json.load(open(mp, encoding="utf-8"))
    except Exception as e:  # noqa: BLE001
        add("ERROR", mp, f"manifest.json 解析失败: {e}")
        return
    posts = man.get("posts", [])
    if man.get("total") != len(posts):
        add("ERROR", mp, f"total={man.get('total')} 与 posts 数量 {len(posts)} 不一致")
    if len(posts) != len(articles):
        add("ERROR", mp, f"manifest 有 {len(posts)} 篇, 磁盘上有 {len(articles)} 篇")
    by_id = {r["post_id"]: r for r in articles}
    for p in posts:
        pid = str(p.get("post_id"))
        path = p.get("path", "")
        full = os.path.join(ARCHIVE_ROOT, path.replace("/", os.sep))
        if not path or not os.path.exists(full):
            add("ERROR", mp, f"post {pid} 的 path 指向不存在的文件: {path}")
            continue
        rec = by_id.get(pid)
        if not rec:
            add("ERROR", mp, f"post {pid} 在磁盘上找不到对应文章")
            continue
        if rec["path"] != path:
            add("ERROR", mp, f"post {pid} path 不一致: manifest={path} 实际={rec['path']}")
        if p.get("filename") != rec["filename"]:
            add("ERROR", mp, f"post {pid} filename 不一致")
        if p.get("date") and p["date"] != rec["filename"][:10]:
            add("ERROR", mp, f"post {pid} date 字段与文件名日期不一致")
        if p.get("categories") and list(p["categories"]) != rec["categories"]:
            add("ERROR", mp, f"post {pid} 分类不一致: manifest={p['categories']} 文件={rec['categories']}")


def check_no_category_archive(snapshot_dir):
    """单一项目结构: 分类副本已并入年份目录, 若仍存在分类归档则提示(非错误)。"""
    cat_root = os.path.join(snapshot_dir, "分类归档")
    if os.path.isdir(cat_root):
        n = sum(len([f for f in fs if f.endswith(".txt")]) for _d, _s, fs in os.walk(cat_root))
        add("WARN", cat_root, f"检测到旧的分类归档目录 ({n} 个副本), 与年份目录重复, 可手动删除")


def check_timeline(articles):
    tp = os.path.join(ARCHIVE_ROOT, "时间线.md")
    if not os.path.exists(tp):
        add("WARN", tp, "时间线.md 不存在")
        return
    text = open(tp, encoding="utf-8", errors="ignore").read()
    links = []
    for line in text.splitlines():
        if not line.startswith("- "):
            continue
        # 规范格式: [标题](<路径>)，路径中含空格/括号时以尖括号包裹
        m = re.search(r"\]\(<([^>\n]+)>\)", line)
        if m:
            links.append(m.group(1).strip())
            continue
        # 旧格式兼容: [标题](路径)，取 "]( ... ) (" 之前的最后一段
        m = re.search(r"\]\((.+?)\) \((?:[^()]*)\)$", line)
        if m:
            links.append(m.group(1).strip())
    linked = set()
    for link in links:
        full = os.path.join(ARCHIVE_ROOT, link.replace("/", os.sep))
        if not os.path.exists(full):
            add("ERROR", tp, f"时间线链接指向不存在的文件: {link}")
        linked.add(link)
    disk = set(r["path"] for r in articles)
    missing = disk - linked
    if missing:
        add("ERROR", tp, f"时间线缺少 {len(missing)} 篇文章, 例如: {sorted(missing)[:3]}")
    stray = linked - disk
    if stray:
        add("ERROR", tp, f"时间线包含 {len(stray)} 个不存在的文章链接, 例如: {sorted(stray)[:3]}")
    years = re.findall(r"^## (\d{4}) \((\d+)\)", text, re.M)
    if years:
        total = sum(int(n) for _, n in years)
        if total != len(articles):
            add("ERROR", tp, f"时间线年份计数合计 {total}, 磁盘文章 {len(articles)}")


def main():
    ap = argparse.ArgumentParser(description="Sinyalee 归档校验")
    ap.add_argument("--snapshot-dir", default=DEFAULT_SNAPSHOT)
    ap.add_argument("--quiet", action="store_true", help="只输出汇总与错误")
    args = ap.parse_args()

    snapshot_dir = (args.snapshot_dir if os.path.isabs(args.snapshot_dir)
                    else os.path.join(ARCHIVE_ROOT, args.snapshot_dir))

    articles, others = scan()
    check_files(articles)
    check_unique(articles)
    if os.path.isdir(snapshot_dir):
        check_manifest(articles, snapshot_dir)
        check_no_category_archive(snapshot_dir)
    else:
        add("WARN", snapshot_dir, "快照目录不存在, 跳过 manifest 校验")
    check_timeline(articles)

    errors = [p for p in problems if p[0] == "ERROR"]
    warns = [p for p in problems if p[0] == "WARN"]

    print("=" * 60)
    print("Sinyalee 归档校验报告")
    print("=" * 60)
    print(f"文章总数: {len(articles)}")
    years = Counter(r["filename"][:4] for r in articles if len(r["filename"]) >= 4)
    print("年份分布: " + ", ".join(f"{y}:{n}" for y, n in sorted(years.items())))
    cats = Counter(c for r in articles for c in r["categories"])
    print("分类分布: " + ", ".join(f"{c}:{n}" for c, n in cats.most_common()))
    print(f"非文章文件: {len(others)}")
    for rel, url in others:
        if not args.quiet:
            print(f"  - {rel}  ({url})")
    print(f"错误: {len(errors)}   警告: {len(warns)}")
    if errors:
        print("\n[错误]")
        for level, where, msg in errors[:200]:
            print(f"  - {where}: {msg}")
        if len(errors) > 200:
            print(f"  ... 另有 {len(errors) - 200} 条")
    if warns and not args.quiet:
        print("\n[警告]")
        for level, where, msg in warns[:100]:
            print(f"  - {where}: {msg}")
    print("\n结论: " + ("通过" if not errors else "未通过"))
    sys.exit(0 if not errors else 1)


if __name__ == "__main__":
    main()
