# -*- coding: utf-8 -*-
"""
Sinyalee Blog 全量归档爬虫
==========================

目标站点: https://sinyalee.com/blog/
归档入口: https://sinyalee.com/blog/?page_id=183 (文章列表, 按年份列出全部文章)

功能:
  1. 从文章列表页解析全部文章 (标题 / 链接 / 年份 / 分类)
  2. 逐篇抓取文章页, 提取 标题 / 链接 / 分类 / 日期 / 正文纯文本
  3. 写入 SinyaleeBlogs, 按年份分文件夹:
     SinyaleeBlogs/<年>/<年>.<月>.<日><标题> (<分类1, 分类2>).txt (月日补零)
     文件头含 标题/链接/分类/日期 四行
  4. 在归档根目录生成 时间线.md; 分类信息写入文件名与文件头, 不另存分类副本
  5. 输出 manifest.json 与 爬取报告.txt

说明: SinyaleeBlogs 是唯一的文章正文目录 (单一项目结构);
快照目录只保存 manifest 与报告, 不再复制文章或分类副本。

用法:
  python sinyalee_crawler.py            # 全量重爬 284 篇
  python sinyalee_crawler.py --dry-run  # 只解析列表, 不写文件
"""
import argparse
import json
import os
import re
import sys
import time
from datetime import datetime

import requests
from bs4 import BeautifulSoup

# ----------------------------------------------------------------------------
# 配置
# ----------------------------------------------------------------------------
BASE_URL = "https://sinyalee.com/blog/"
ARCHIVE_URL = "https://sinyalee.com/blog/?page_id=183"
ARCHIVE_ROOT = r"D:\LU\i12cu2_Hub\content\Tattle\李新野"
BLOG_DIR = os.path.join(ARCHIVE_ROOT, "SinyaleeBlogs")
SNAPSHOT_DIR = os.path.join(ARCHIVE_ROOT, "更新至2026.11.18")
SNAPSHOT_CAT_DIR = os.path.join(SNAPSHOT_DIR, "分类归档")
SPIDER_DIR = os.path.join(ARCHIVE_ROOT, "SinyaleeSpider")

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"
    ),
    "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
}
DELAY = 0.25
TIMEOUT = 30
MAX_RETRY = 3

SESSION = requests.Session()
SESSION.headers.update(HEADERS)

# Windows 文件名非法字符
_ILLEGAL = re.compile(r'[<>:"/\\|?*\x00-\x1f]')


# ----------------------------------------------------------------------------
# 工具函数
# ----------------------------------------------------------------------------
def http_get(url: str) -> str:
    last_err = None
    for attempt in range(1, MAX_RETRY + 1):
        try:
            r = SESSION.get(url, timeout=TIMEOUT)
            r.raise_for_status()
            r.encoding = "utf-8"
            return r.text
        except Exception as e:  # noqa: BLE001
            last_err = e
            time.sleep(1.0 * attempt)
    raise RuntimeError(f"GET {url} 失败: {last_err}")


def safe_filename(name: str, max_len: int = 120) -> str:
    name = name.replace("&#8212;", "—").replace("&#183;", "·")
    name = _ILLEGAL.sub("_", name)
    name = name.replace("\r", " ").replace("\n", " ")
    name = name.strip().strip(".")
    if len(name) > max_len:
        name = name[:max_len].rstrip(" .")
    return name or "untitled"


def clean_text(s: str) -> str:
    return re.sub(r"\s+", " ", s or "").strip()


# ----------------------------------------------------------------------------
# 1. 解析文章列表页
# ----------------------------------------------------------------------------
def parse_archive():
    """返回 [(year, date_text, url, post_id, title, [categories])]"""
    html = http_get(ARCHIVE_URL)
    soup = BeautifulSoup(html, "html.parser")
    ec = soup.select_one(".entry-content")
    if not ec:
        raise RuntimeError("找不到文章列表 .entry-content")

    items = []
    for ul in ec.find_all("ul"):
        prev = ul.find_previous("a", id=re.compile(r"^year\d+$"))
        year = prev.get("id")[4:] if prev else ""
        for li in ul.find_all("li", recursive=False):
            a = li.select_one("a.sya_postlink")
            if not a:
                continue
            href = a.get("href", "").strip()
            m = re.search(r"[?&]p=(\d+)", href)
            if not m:
                continue
            pid = m.group(1)
            date_el = li.select_one(".sya_date")
            date_text = clean_text(date_el.get_text(" ", strip=True)).replace("：", "").strip() if date_el else ""
            cat_el = li.select_one(".sya_categories")
            cats = []
            if cat_el:
                raw = clean_text(cat_el.get_text(" ", strip=True)).strip("() ")
                cats = [c.strip() for c in re.split(r"[,，]", raw) if c.strip()]
            items.append({
                "year": year,
                "date_text": date_text,
                "url": href,
                "post_id": pid,
                "title": clean_text(a.get_text(" ", strip=True)),
                "categories": cats,
            })
    return items


# ----------------------------------------------------------------------------
# 2. 抓取单篇文章
# ----------------------------------------------------------------------------
def extract_body(ec) -> str:
    """把 entry-content 转为纯文本。沿用旧归档格式: 段落以空格拼接为单行。"""
    blocks = []
    for el in ec.find_all(
        ["p", "h1", "h2", "h3", "h4", "h5", "h6", "li", "blockquote", "pre"],
        recursive=True,
    ):
        # 跳过嵌套在其他块里的元素, 避免重复
        if el.find_parent(["p", "li", "blockquote", "pre"]):
            continue
        txt = clean_text(el.get_text(" ", strip=True))
        if txt:
            blocks.append(txt)
    if blocks:
        return " ".join(blocks)
    # 兜底: 直接取文本
    return clean_text(ec.get_text(" ", strip=True))


def parse_post(item):
    html = http_get(item["url"])
    soup = BeautifulSoup(html, "html.parser")
    art = soup.select_one("article.post") or soup.select_one("article.type-post")
    if not art:
        raise RuntimeError(f"文章 {item['post_id']} 找不到 article.post")

    h1 = art.select_one("h1.entry-title") or soup.select_one("h1")
    title = clean_text(h1.get_text(" ", strip=True)) if h1 else item["title"]

    # 分类: 优先取 entry-footer 里的 cat-links, 去重
    cats = []
    for a in art.select(".entry-footer .cat-links a, footer .cat-links a"):
        t = clean_text(a.get_text(" ", strip=True))
        if t and t not in cats:
            cats.append(t)
    if not cats:
        for a in art.select(".cat-links a"):
            t = clean_text(a.get_text(" ", strip=True))
            if t and t not in cats:
                cats.append(t)
    if not cats:
        cats = list(item["categories"])

    tm = art.select_one("time.entry-date") or art.select_one("time")
    date_iso = tm.get("datetime") if tm else ""
    date_display = clean_text(tm.get_text(" ", strip=True)) if tm else item["date_text"]

    ec = art.select_one(".entry-content")
    if not ec:
        raise RuntimeError(f"文章 {item['post_id']} 找不到 .entry-content")
    body = extract_body(ec)

    imgs = len(ec.select("img"))
    links = len(ec.select("a"))

    return {
        "post_id": item["post_id"],
        "url": item["url"],
        "title": title,
        "categories": cats,
        "year": item["year"],
        "date_text": item["date_text"],
        "date_iso": date_iso,
        "date_display": date_display,
        "body": body,
        "img_count": imgs,
        "link_count": links,
    }


# ----------------------------------------------------------------------------
# 3. 输出格式
# ----------------------------------------------------------------------------
def render_txt(post) -> str:
    cats = ", ".join(post["categories"])
    date_display = post.get("date_display") or post.get("date_iso", "")[:10]
    return (
        f"标题: {post['title']}\n"
        f"链接: {post['url']}\n"
        f"分类: {cats}\n"
        f"日期: {date_display}\n"
        "==================================================\n"
        f"{post['body']}\n"
    )


def date_dot(iso: str) -> str:
    """2026-11-18T00:30:08+08:00 -> 2026.11.18 (月日补零)"""
    return (iso or "")[:10].replace("-", ".")


def make_filename(post) -> str:
    """<年>.<月>.<日><标题> (<分类1, 分类2>).txt"""
    d = date_dot(post.get("date_iso", "")) or post.get("date", "")
    title = safe_filename(post["title"])
    cats = safe_filename(", ".join(post["categories"]), 200)
    return f"{d}{title} ({cats}).txt"


def load_existing_map():
    """扫描 SinyaleeBlogs (含按年份子目录) 及旧平铺文件, 返回 {post_id: 相对路径}"""
    mapping = {}
    if not os.path.isdir(BLOG_DIR):
        return mapping
    for dirpath, _dirnames, filenames in os.walk(BLOG_DIR):
        for fn in filenames:
            if not fn.endswith(".txt"):
                continue
            full = os.path.join(dirpath, fn)
            try:
                head = open(full, encoding="utf-8", errors="ignore").read(800)
            except OSError:
                continue
            m = re.search(r"链接:\s*(\S+)", head)
            if not m:
                continue
            pm = re.search(r"[?&]p=(\d+)", m.group(1))
            if pm:
                mapping.setdefault(pm.group(1), full)
    return mapping


# ----------------------------------------------------------------------------
# 主流程
# ----------------------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true", help="只解析列表, 不抓取/不写文件")
    args = ap.parse_args()

    print("[1/4] 解析文章列表页 ...")
    items = parse_archive()
    print(f"    列表页共解析到 {len(items)} 篇文章")

    if args.dry_run:
        for it in items:
            print(it["year"], it["date_text"], it["post_id"], it["title"], it["categories"])
        return

    # 现有文章映射 (按文章 ID 匹配; 已有文件若仍匹配当前标题/日期/分类则直接复用)
    existing_map = load_existing_map()
    old_ids = set(existing_map)
    print(f"[2/4] 现有 SinyaleeBlogs 映射到 {len(existing_map)} 篇文章")

    # 抓取全部文章
    posts = []
    failures = []
    for idx, it in enumerate(items, 1):
        try:
            post = parse_post(it)
            posts.append(post)
            if idx % 20 == 0 or idx == len(items):
                print(f"    已抓取 {idx}/{len(items)}")
            time.sleep(DELAY)
        except Exception as e:  # noqa: BLE001
            failures.append({"post_id": it["post_id"], "url": it["url"], "error": str(e)})
            print(f"    [失败] {it['post_id']} {it['url']}: {e}")

    print(f"    成功 {len(posts)} 篇, 失败 {len(failures)} 篇")

    # 统一按时间线排序, 计算新路径: SinyaleeBlogs/<年>/<年>.<月>.<日><标题> (<分类>).txt
    posts.sort(key=lambda p: (p.get("date_iso") or "", int(p["post_id"])))
    os.makedirs(SNAPSHOT_CAT_DIR, exist_ok=True)

    # 写 SinyaleeBlogs (全部文章, 按年份分文件夹)
    print("[3/4] 写入 SinyaleeBlogs ...")
    manifest = []
    for p in posts:
        pid = p["post_id"]
        year = (p.get("date_iso") or "")[:4] or p.get("year") or "未知"
        fn = make_filename(p)
        ydir = os.path.join(BLOG_DIR, year)
        os.makedirs(ydir, exist_ok=True)
        out = os.path.join(ydir, fn)
        content = render_txt(p)
        with open(out, "w", encoding="utf-8", newline="\n") as f:
            f.write(content)
        # 同 ID 的旧文件(可能在不同路径/旧文件名)若与新路径不同则清理
        old_out = existing_map.get(pid)
        if old_out and os.path.abspath(old_out) != os.path.abspath(out) and os.path.exists(old_out):
            try:
                os.remove(old_out)
            except OSError:
                pass
        is_new = pid not in old_ids
        manifest.append({
            "post_id": pid,
            "filename": fn,
            "path": f"SinyaleeBlogs/{year}/{fn}",
            "title": p["title"],
            "url": p["url"],
            "categories": p["categories"],
            "year": year,
            "date": date_dot(p.get("date_iso", "")),
            "date_iso": p["date_iso"],
            "date_display": p["date_display"],
            "is_new": is_new,
            "body_chars": len(p["body"]),
            "img_count": p["img_count"],
            "link_count": p["link_count"],
        })

    # 分类统计 (只统计, 不再生成分类归档副本; 文章已统一放在年份目录)
    print("[4/4] 生成时间线 ...")
    cat_count = {}
    for p in posts:
        for cat in p["categories"]:
            cat_count[cat] = cat_count.get(cat, 0) + 1
    if os.path.isdir(SNAPSHOT_CAT_DIR):
        print("    提示: 检测到旧的 分类归档/ 目录, 按单一项目结构已不再生成, 可手动删除")

    # 时间线索引 (仿照归档页格式, 链接用 <路径> 包裹以兼容含空格的文件名)
    tl = ["# 李新野博客时间线", "", f"来源: {ARCHIVE_URL}", f"共 {len(manifest)} 篇", ""]
    by_year = {}
    for m in manifest:
        by_year.setdefault(m["year"], []).append(m)
    for year in sorted(by_year, key=lambda y: int(y) if y.isdigit() else 0, reverse=True):
        ys = sorted(by_year[year], key=lambda m: m["date_iso"], reverse=True)
        tl.append(f"## {year} ({len(ys)})")
        tl.append("")
        for m in ys:
            d = m.get("date_iso", "")[:10]
            md = f"{d[5:7]}月{d[8:10]}日" if len(d) >= 10 else ""
            cats = ", ".join(m["categories"])
            title = m["title"].replace("[", "\\[").replace("]", "\\]")
            tl.append(f"- {md} ： [{title}](<{m['path']}>) ({cats})")
        tl.append("")
    with open(os.path.join(ARCHIVE_ROOT, "时间线.md"), "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(tl) + "\n")

    # manifest
    with open(os.path.join(SNAPSHOT_DIR, "manifest.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump({
            "source": ARCHIVE_URL,
            "crawled_at": datetime.now().isoformat(timespec="seconds"),
            "total": len(manifest),
            "new_count": sum(1 for m in manifest if m["is_new"]),
            "name_scheme": "SinyaleeBlogs/<年>/<年>.<月>.<日><标题> (<分类1, 分类2>).txt",
            "notes": "单一项目结构: SinyaleeBlogs 为唯一文章正文目录, 按年份分文件夹; "
                     "按分类信息保存在文件名与文件头的「分类:」字段, 不另存分类副本。",
            "failures": failures,
            "posts": manifest,
        }, f, ensure_ascii=False, indent=2)

    # 爬取报告
    lines = []
    lines.append("Sinyalee Blog 全量重爬报告")
    lines.append(f"爬取时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    lines.append(f"文章列表: {ARCHIVE_URL}")
    lines.append(f"列表文章数: {len(items)}")
    lines.append(f"抓取成功: {len(posts)}")
    lines.append(f"抓取失败: {len(failures)}")
    lines.append(f"其中新增(旧备份中没有): {sum(1 for m in manifest if m['is_new'])}")
    lines.append("")
    lines.append("分类统计:")
    for c, cnt in sorted(cat_count.items(), key=lambda x: (-x[1], x[0])):
        lines.append(f"  {c}: {cnt} 篇")
    lines.append("")
    lines.append("新增文章列表 (日期 | 标题 | 分类 | 路径):")
    for m in sorted([m for m in manifest if m["is_new"]], key=lambda m: m.get("date_iso", "")):
        lines.append(f"  {m['date_display']} | {m['title']} | {', '.join(m['categories'])} | {m['path']}")
    if failures:
        lines.append("")
        lines.append("失败列表:")
        for f_ in failures:
            lines.append(f"  {f_['post_id']} {f_['url']} {f_['error']}")
    with open(os.path.join(SNAPSHOT_DIR, "爬取报告.txt"), "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines) + "\n")

    print(f"完成: 成功 {len(posts)} 篇, 失败 {len(failures)} 篇")
    print(f"新增文章 {sum(1 for m in manifest if m['is_new'])} 篇")
    print(f"时间线: {os.path.join(ARCHIVE_ROOT, '时间线.md')}")
    if failures:
        sys.exit(2)


if __name__ == "__main__":
    main()
