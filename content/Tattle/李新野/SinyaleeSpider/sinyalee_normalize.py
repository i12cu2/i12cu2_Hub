# -*- coding: utf-8 -*-
"""
Sinyalee 归档规范化与重命名脚本
================================

用途:
  把 SinyaleeBlogs 下的文章统一为规范结构 (可重复运行, 幂等):

  1. 目录:   SinyaleeBlogs/<年>/<年>.<月>.<日><标题> (<分类1, 分类2>).txt
             (月、日补零, 如 2026.01.12标题 (杂谈集).txt)
  2. 文件头: 标题 / 链接 / 分类 / 日期 四行 + "=" * 50 分隔线 + 正文
  3. 日期与分类优先取自快照目录的 manifest.json (按文章 ID 匹配),
     manifest 缺失时回退到文件头里的 日期/分类 字段。
  4. 同步重建:
     - 归档根目录/时间线.md
     - <快照目录>/manifest.json
     (单一项目结构: 分类信息写在文件名与文件头, 不再生成分类归档副本)

不会处理 (保持不动):
  - 链接为 ?cat=... 的旧分类列表页 (如 "146.分类： 尚能饭否.txt")
  - 无 标题/链接 文件头的非文章文本
  - 无法确定日期的文件 (跳过并打印告警)

用法:
  python sinyalee_normalize.py                 # 规范化文章 + 重建索引
  python sinyalee_normalize.py --dry-run       # 只显示将要发生的改动, 不写文件
  python sinyalee_normalize.py --index-only    # 不动文章文件, 只重建索引
  python sinyalee_normalize.py --no-index      # 只规范化文章文件
  python sinyalee_normalize.py --snapshot-dir 更新至2026.11.18
"""
import argparse
import json
import os
import re
import sys

# ----------------------------------------------------------------------------
# 路径与常量 (ARCHIVE_ROOT = 本脚本所在 SinyaleeSpider 的上一级)
# ----------------------------------------------------------------------------
ARCHIVE_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BLOG_DIR = os.path.join(ARCHIVE_ROOT, "SinyaleeBlogs")
DEFAULT_SNAPSHOT = "更新至2026.11.18"
SEP = "=" * 50

_ILLEGAL = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
_SEP_RE = re.compile(r"^={10,}\s*$", re.M)

_NAME_SCHEME = "SinyaleeBlogs/<年>/<年>.<月>.<日><标题> (<分类1, 分类2>).txt"
_NOTES = ("单一项目结构: SinyaleeBlogs 为唯一文章正文目录, 按年份分文件夹; "
          "分类信息保存在文件名与文件头的「分类:」字段, 不另存分类副本。")


# ----------------------------------------------------------------------------
# 基础工具
# ----------------------------------------------------------------------------
def sanitize(name: str, max_len: int = 120) -> str:
    """Windows 文件名安全化: 非法字符替换为 _, 去首尾空白/点, 限制长度。"""
    name = (name or "").replace("&#8212;", "—").replace("&#183;", "·")
    name = name.replace("\r", " ").replace("\n", " ")
    name = _ILLEGAL.sub("_", name).strip().strip(".")
    if len(name) > max_len:
        name = name[:max_len].rstrip(" .")
    return name or "untitled"


def parse_article_file(path: str):
    """解析一个归档 txt。返回 dict 或 None (非文章/格式不符)。"""
    try:
        text = open(path, encoding="utf-8", errors="ignore").read()
    except OSError:
        return None
    m = _SEP_RE.search(text)
    if m:
        head, body = text[:m.start()], text[m.end():]
        if body.startswith("\r\n"):
            body = body[2:]
        elif body.startswith("\n"):
            body = body[1:]
        has_sep = True
    else:
        head, body, has_sep = text, "", False

    fields = {}
    for line in head.splitlines():
        if ":" in line:
            k, v = line.split(":", 1)
            fields.setdefault(k.strip(), v.strip())
        elif "：" in line:
            k, v = line.split("：", 1)
            fields.setdefault(k.strip(), v.strip())

    url = fields.get("链接", "")
    pm = re.search(r"[?&]p=(\d+)", url)
    if not pm:
        return None
    title = fields.get("标题", "").strip()
    raw_cats = fields.get("分类", "")
    cats = [c.strip() for c in re.split(r",", raw_cats) if c.strip()]
    return {
        "path": path,
        "title": title,
        "url": url,
        "post_id": pm.group(1),
        "header_categories": cats,
        "date_header": fields.get("日期", "").strip(),
        "body": body.rstrip("\n"),
        "has_separator": has_sep,
    }


def parse_date(text: str):
    """把 2026年11月18日 / 2026-11-18T.. / 2026.11.18 解析为 (YYYY-MM-DD, 中文显示)。"""
    text = (text or "").strip()
    m = (re.match(r"^(\d{4})年(\d{1,2})月(\d{1,2})日", text)
         or re.match(r"^(\d{4})-(\d{1,2})-(\d{1,2})", text)
         or re.match(r"^(\d{4})\.(\d{1,2})\.(\d{1,2})", text))
    if not m:
        return None, None
    y, mo, d = (int(x) for x in m.groups())
    iso = f"{y:04d}-{mo:02d}-{d:02d}"
    display = f"{y}年{mo}月{d}日"
    return iso, display


def scan_articles():
    """遍历 SinyaleeBlogs, 返回文章记录列表 (按 post_id 去重)。"""
    found = []
    if not os.path.isdir(BLOG_DIR):
        return found
    for dirpath, _dirnames, filenames in os.walk(BLOG_DIR):
        for fn in sorted(filenames):
            if not fn.lower().endswith(".txt"):
                continue
            full = os.path.join(dirpath, fn)
            rec = parse_article_file(full)
            if rec:
                rec["rel"] = os.path.relpath(full, ARCHIVE_ROOT).replace(os.sep, "/")
                found.append(rec)
    # 同一文章 ID 多份文件时只保留第一份, 其余仅告警, 不删除
    seen = {}
    uniq = []
    for rec in found:
        pid = rec["post_id"]
        if pid in seen:
            print(f"[告警] 同一文章 ?p={pid} 存在多个文件, 保留 {seen[pid]['rel']}, "
                  f"忽略 {rec['rel']}", file=sys.stderr)
            continue
        seen[pid] = rec
        uniq.append(rec)
    return uniq


def load_manifest(snapshot_dir: str):
    p = os.path.join(snapshot_dir, "manifest.json")
    if not os.path.exists(p):
        return None
    try:
        return json.load(open(p, encoding="utf-8"))
    except Exception as e:  # noqa: BLE001
        print(f"[告警] manifest.json 读取失败: {e}", file=sys.stderr)
        return None


# ----------------------------------------------------------------------------
# 规范化文章文件
# ----------------------------------------------------------------------------
def normalize_articles(snapshot_dir: str, dry_run: bool):
    man = load_manifest(snapshot_dir) or {}
    old_posts = {str(p.get("post_id")): p for p in man.get("posts", [])}
    articles = scan_articles()

    plan = []   # (rec, target_rel, target_abs, content, needs_write)
    skipped = []
    for rec in articles:
        pid = rec["post_id"]
        old = old_posts.get(pid, {})
        title = rec["title"] or old.get("title", "")

        # 日期: manifest 优先 -> 文件头日期
        date_iso = old.get("date_iso", "")
        if date_iso:
            iso, display = parse_date(date_iso)
        else:
            iso = display = None
            if rec["date_header"]:
                iso, display = parse_date(rec["date_header"])
            if not iso:
                iso, display = parse_date(file_name_date(rec["rel"]))
        if not iso:
            skipped.append((rec["rel"], "无法确定日期"))
            continue
        if not display:
            display = old.get("date_display") or f"{int(iso[:4])}年{int(iso[5:7])}月{int(iso[8:10])}日"

        # 分类: manifest 优先 -> 文件头
        cats = old.get("categories") or rec["header_categories"]
        seen_c = []
        for c in cats:
            if c and c not in seen_c:
                seen_c.append(c)
        cats = seen_c

        date_dot = iso.replace("-", ".")
        year = iso[:4]
        fn = f"{date_dot}{sanitize(title)} ({sanitize(', '.join(cats), 200)}).txt"
        target_rel = f"SinyaleeBlogs/{year}/{fn}"
        target_abs = os.path.join(ARCHIVE_ROOT, "SinyaleeBlogs", year, fn)

        content = (
            f"标题: {title}\n"
            f"链接: {rec['url']}\n"
            f"分类: {', '.join(cats)}\n"
            f"日期: {display}\n"
            + SEP + "\n"
            + rec["body"] + "\n"
        )
        current = None
        try:
            current = open(target_abs, encoding="utf-8").read()
        except OSError:
            pass
        needs_write = (current != content)
        rec.update({
            "title": title,
            "categories": cats,
            "date_iso": old.get("date_iso") or (iso + "T00:00:00"),
            "date_display": display,
            "year": year,
            "date": date_dot,
            "filename": fn,
            "path": target_rel,
            "body": rec["body"],
        })
        plan.append((rec, target_rel, target_abs, content, needs_write))

    # 目标文件名冲突: 日期+标题+分类完全相同但文章 ID 不同 -> 追加 [post_id]
    by_target = {}
    for item in plan:
        by_target.setdefault(item[1], []).append(item)
    for target_rel, items in by_target.items():
        if len(items) > 1:
            for item in items:
                rec = item[0]
                base = rec["filename"][:-4]
                fn = f"{base} [{rec['post_id']}].txt"
                rec["filename"] = fn
                rec["path"] = f"SinyaleeBlogs/{rec['year']}/{fn}"

    moved = 0
    written = 0
    for rec, _rel, _abs, content, needs_write in plan:
        target_rel = rec["path"]
        target_abs = os.path.join(ARCHIVE_ROOT, target_rel)
        old_abs = rec["path_old"] = os.path.join(ARCHIVE_ROOT, rec["rel"])
        is_move = os.path.abspath(old_abs) != os.path.abspath(target_abs)
        if dry_run:
            if is_move or needs_write:
                print(f"[dry-run] {rec['rel']} -> {target_rel}{' (更新内容)' if needs_write else ''}")
            continue
        os.makedirs(os.path.dirname(target_abs), exist_ok=True)
        if needs_write:
            with open(target_abs, "w", encoding="utf-8", newline="\n") as f:
                f.write(content)
            written += 1
        if is_move and os.path.exists(old_abs):
            os.remove(old_abs)
            moved += 1

    if dry_run:
        print(f"[dry-run] 文章 {len(plan)} 篇, 跳过 {len(skipped)} 篇")
        for rel, why in skipped:
            print(f"[dry-run] 跳过 {rel}: {why}")
        return plan, skipped, man
    print(f"文章规范化: {len(plan)} 篇, 写入/更新 {written} 个文件, 移动/改名 {moved} 个; 跳过 {len(skipped)} 个")
    for rel, why in skipped:
        print(f"  [跳过] {rel}: {why}")
    return plan, skipped, man


def file_name_date(rel: str):
    """从已规范化的文件名里取日期 (YYYY.MM.DD 开头)。"""
    base = os.path.basename(rel)
    m = re.match(r"^(\d{4})\.(\d{2})\.(\d{2})", base)
    return m.group(0) if m else ""


# ----------------------------------------------------------------------------
# 时间线 / manifest (单一项目结构: 不再生成分类归档副本)
# ----------------------------------------------------------------------------
def cleanup_category_archive(snapshot_dir: str):
    """单一项目结构下分类副本已并入年份目录, 若存在旧的 分类归档/ 则提示。"""
    cat_root = os.path.join(snapshot_dir, "分类归档")
    if os.path.isdir(cat_root):
        print(f"[提示] 检测到旧的分类归档目录: {cat_root}")
        print("       按单一项目结构它已不再生成, 内容与年份目录重复, 可手动删除。")


def _md_escape(text: str) -> str:
    return text.replace("\\", "\\\\").replace("[", "\\[").replace("]", "\\]")


def write_timeline(records, source_url: str):
    lines = ["# 李新野博客时间线", "", f"来源: {source_url}", f"共 {len(records)} 篇", ""]
    by_year = {}
    for rec in records:
        by_year.setdefault(rec["year"], []).append(rec)
    for year in sorted(by_year, key=lambda y: int(y) if y.isdigit() else 0, reverse=True):
        items = sorted(by_year[year], key=lambda r: (r["date_iso"], int(r["post_id"])), reverse=True)
        lines.append(f"## {year} ({len(items)})")
        lines.append("")
        for rec in items:
            iso = rec.get("date_iso", "")[:10]
            md = f"{iso[5:7]}月{iso[8:10]}日" if len(iso) >= 10 else ""
            cats = ", ".join(rec["categories"])
            lines.append(f"- {md} ： [{_md_escape(rec['title'])}](<{rec['path']}>) ({cats})")
        lines.append("")
    out = os.path.join(ARCHIVE_ROOT, "时间线.md")
    with open(out, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines) + "\n")
    print(f"时间线: {out} ({len(records)} 篇)")


def write_manifest(records, snapshot_dir: str, old_manifest):
    old_manifest = old_manifest or {}
    old_posts = {str(p.get("post_id")): p for p in old_manifest.get("posts", [])}
    posts = []
    for rec in sorted(records, key=lambda r: (r["date_iso"], int(r["post_id"]))):
        old = dict(old_posts.get(rec["post_id"], {}))
        old.update({
            "post_id": rec["post_id"],
            "title": rec["title"],
            "url": rec["url"],
            "categories": rec["categories"],
            "filename": rec["filename"],
            "path": rec["path"],
            "year": rec["year"],
            "date": rec["date"],
            "date_iso": rec["date_iso"],
            "date_display": rec["date_display"],
            "body_chars": len(rec["body"].strip()),
        })
        old.setdefault("is_new", False)
        posts.append(old)

    man = dict(old_manifest)
    man.update({
        "source": old_manifest.get("source") or "https://sinyalee.com/blog/?page_id=183",
        "total": len(posts),
        "new_count": sum(1 for p in posts if p.get("is_new")),
        "name_scheme": _NAME_SCHEME,
        "notes": _NOTES,
        "posts": posts,
    })
    man.setdefault("crawled_at", "")
    man.setdefault("failures", [])
    out = os.path.join(snapshot_dir, "manifest.json")
    with open(out, "w", encoding="utf-8", newline="\n") as f:
        json.dump(man, f, ensure_ascii=False, indent=2)
    print(f"manifest: {out} ({len(posts)} 篇)")


# ----------------------------------------------------------------------------
# 主流程
# ----------------------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser(description="Sinyalee 归档规范化与重命名")
    ap.add_argument("--snapshot-dir", default=DEFAULT_SNAPSHOT,
                    help=f"快照目录名 (默认 {DEFAULT_SNAPSHOT})")
    ap.add_argument("--dry-run", action="store_true", help="只显示改动, 不写文件")
    ap.add_argument("--index-only", action="store_true", help="不规范化文章, 只重建索引")
    ap.add_argument("--no-index", action="store_true", help="只规范化文章, 不重建索引")
    args = ap.parse_args()

    snapshot_dir = (args.snapshot_dir if os.path.isabs(args.snapshot_dir)
                    else os.path.join(ARCHIVE_ROOT, args.snapshot_dir))
    if not os.path.isdir(snapshot_dir):
        print(f"[错误] 快照目录不存在: {snapshot_dir}", file=sys.stderr)
        sys.exit(1)

    if args.index_only:
        # 不动文章文件: 直接按现有路径读取
        old_man = load_manifest(snapshot_dir) or {}
        old_posts = {str(p.get("post_id")): p for p in old_man.get("posts", [])}
        records = []
        for rec in scan_articles():
            old = old_posts.get(rec["post_id"], {})
            iso, display = parse_date(old.get("date_iso", "")) if old else (None, None)
            if not iso:
                iso, display = parse_date(rec["date_header"])
            if not iso:
                iso, display = parse_date(file_name_date(rec["rel"]))
            if not iso:
                continue
            cats = old.get("categories") or rec["header_categories"]
            rec.update({
                "title": rec["title"] or old.get("title", ""),
                "categories": cats,
                "date_iso": old.get("date_iso") or (iso + "T00:00:00"),
                "date_display": display,
                "year": iso[:4],
                "date": iso.replace("-", "."),
                "filename": os.path.basename(rec["rel"]),
                "path": rec["rel"],
            })
            records.append(rec)
        if records:
            cleanup_category_archive(snapshot_dir)
            write_timeline(records, old_man.get("source") or "https://sinyalee.com/blog/?page_id=183")
            write_manifest(records, snapshot_dir, old_man)
        else:
            print("[错误] 没有找到可处理的文章", file=sys.stderr)
            sys.exit(1)
        return

    plan, skipped, old_man = normalize_articles(snapshot_dir, args.dry_run)
    if args.dry_run:
        return
    if args.no_index:
        return
    records = [item[0] for item in plan]
    if not records:
        print("[错误] 没有找到可处理的文章", file=sys.stderr)
        sys.exit(1)
    cleanup_category_archive(snapshot_dir)
    write_timeline(records, old_man.get("source") or "https://sinyalee.com/blog/?page_id=183")
    write_manifest(records, snapshot_dir, old_man)


if __name__ == "__main__":
    main()
