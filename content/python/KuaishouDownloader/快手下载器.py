# -*- coding: utf-8 -*-
"""
快手作品下载器（单文件 / 终端交互）
=====================================
功能（仿照抖音下载器）：
    1. 批量下载快手账号作品 —— 输入快手主页链接，下载该账号全部发布作品
    2. 批量下载链接作品 —— 输入快手分享口令/作品链接，批量下载

形态：
    - 单个 .py 文件，双击/命令行运行即可
    - 首次运行输入 Cookie，自动保存，之后自动读取
    - 循环菜单交互，下载完可继续选下一个任务

归档命名（仿抖音下载器）：
    - 作者文件夹：UID{账号ID}_{昵称}_发布作品
    - 文件名：{时间}-{视频|图片}-{作者}-{描述}
    - 按账号ID复用最早目录，昵称变更不分裂；重名按三重判断跳过

依赖：
    - curl_cffi（快手接口需要浏览器指纹；缺失时自动 pip 安装）
    其余均为 Python 标准库。

技术来源：
    - 快手接口与下载逻辑参考 KS-Downloader
      (https://github.com/JoeanAmier/KS-Downloader, GPL-3.0)。
      快手接口无需复杂签名，仅需 Cookie + 浏览器指纹。
      仅供个人学习研究，请遵守平台条款与相关法律法规。

用法：
    python 快手下载器.py
"""

# ============================================================
# ★★★ 配置区（按需修改）★★★
# ============================================================
# 下载根路径：作品会保存到该目录下，按作者分子文件夹
DOWNLOAD_ROOT = r"D:\视频素材\Volume"
# Cookie 文件（快手专用；抖音用 cookie_douyin.txt）
COOOKIE_FILE = r"D:\视频素材\Volume\cookie_kuaishou.txt"
# ============================================================

import os
import sys
import json
import time

# 禁止生成 __pycache__ 缓存文件夹
sys.dont_write_bytecode = True
import re
import subprocess

# 控制台编码容错：作品描述可能含 emoji/生僻字，GBK 控制台直接 print 会崩
for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(errors="replace")
    except Exception:
        pass


# ============================================================
# 依赖自检与自动安装
# ============================================================
def _ensure_curl_cffi():
    try:
        from curl_cffi import requests as cffi_requests
        return cffi_requests
    except ImportError:
        print("[依赖] 正在安装 curl_cffi ...")
        try:
            subprocess.check_call([sys.executable, "-m", "pip", "install", "curl_cffi"])
            from curl_cffi import requests as cffi_requests
            return cffi_requests
        except Exception as e:
            print("[依赖] 安装 curl_cffi 失败：%s" % e)
            print("请手动执行：pip install curl_cffi")
            sys.exit(1)


# ============================================================
# 常量与请求头
# ============================================================
DOMAIN = "https://www.kuaishou.com"
IMPERSONATE = "chrome146"

PC_DATA_HEADERS = {
    "Accept": "application/json",
    "Accept-Language": "zh-CN,zh;q=0.9",
    "Content-Type": "application/json",
    "Origin": "https://www.kuaishou.com",
    "Referer": "https://www.kuaishou.com/new-reco?source=NewReco",
}

USER_FEED_API = DOMAIN + "/rest/v/profile/feed"
DETAIL_API = DOMAIN + "/live_api/profile/feedbyid"

HERE = os.path.dirname(os.path.abspath(__file__))
DOWNLOAD_DIR = DOWNLOAD_ROOT
RECORD_FILE = os.path.join(HERE, "downloaded_ids.txt")


# ============================================================
# Cookie 与记录
# ============================================================
def _load_cookie():
    """读取 Cookie；没有则返回空串。"""
    if os.path.exists(COOOKIE_FILE):
        try:
            with open(COOOKIE_FILE, encoding="utf-8-sig") as f:
                return f.read().strip().lstrip("\ufeff")
        except Exception:
            return ""
    return ""


def _save_cookie(cookie):
    with open(COOOKIE_FILE, "w", encoding="utf-8") as f:
        f.write(cookie.strip())


def _load_recorded_ids():
    if not os.path.exists(RECORD_FILE):
        return set()
    try:
        with open(RECORD_FILE, encoding="utf-8") as f:
            return set(line.strip() for line in f if line.strip())
    except Exception:
        return set()


def _record_id(aweme_id):
    with open(RECORD_FILE, "a", encoding="utf-8") as f:
        f.write(aweme_id.strip() + "\n")


def _cookie_to_dict(cookie):
    result = {}
    for part in (cookie or "").split(";"):
        if "=" in part:
            k, _, v = part.strip().partition("=")
            result[k.strip()] = v.strip()
    return result


# ============================================================
# 文件名工具（与抖音下载器一致）
# ============================================================
def safe_filename(name, max_len=100):
    name = re.sub(r'[\\/:*?"<>|\r\n\t]', "_", name or "")
    name = re.sub(r"\s+", " ", name).strip()
    return name[:max_len] or "untitled"


def _is_chinese_char(ch):
    try:
        from unicodedata import name as _uname
        return "CJK" in _uname(ch, "")
    except Exception:
        return False


def _truncate_width(s, length=64):
    count = 0
    result = ""
    for char in s:
        count += 2 if _is_chinese_char(char) else 1
        if count > length:
            break
        result += char
    return result


def beautify_string(s, length=64):
    """与抖音下载器一致：超长取「前1/4...后1/4」。"""
    count = 0
    for char in s:
        count += 2 if _is_chinese_char(char) else 1
        if count > length:
            break
    else:
        return s
    length //= 2
    start = _truncate_width(s, length)
    end = _truncate_width(s[::-1], length)[::-1]
    return f"{start}...{end}"


def make_aweme_name(aweme, kind=None, author_override=None):
    """生成作品文件名，仿抖音下载器：
    {YYYY-MM-DD HH.MM.SS}-{视频|图片}-{作者}-{描述}
    描述用 beautify_string 截断，便于重名跳过。
    """
    desc = (aweme.get("caption") or "").strip()
    author = (author_override or aweme.get("name") or "").strip()
    ts = aweme.get("timestamp") or aweme.get("create_time") or 0
    timestr = ""
    try:
        if isinstance(ts, (int, float)):
            timestr = time.strftime("%Y-%m-%d %H.%M.%S", time.localtime(ts)) if ts else ""
        else:
            timestr = str(ts).replace(":", ".") if ts else ""
    except Exception:
        timestr = ""
    if kind is None:
        kind = "图片" if aweme.get("photoType") == "图片" else "视频"
    desc = beautify_string(desc, 64)
    parts = [p for p in (timestr, kind, author, desc) if p]
    name = "-".join(parts)
    return safe_filename(name, 400) or str(aweme.get("detailID", "unknown"))


# ============================================================
# 链接解析（仿 KS-Downloader）
# ============================================================
RE_URL = re.compile(r"https?://[^\s\"<>\\^`{|}，。；！？、【】《》]+")
RE_SHORT_F = re.compile(r"(https?://\S*kuaishou\.(?:com|cn)/f/[^\s/\"<>\\^`{|}，。；！？、【】《》]+)")
RE_SHORT_V = re.compile(r"(https?://v\.kuaishou\.(?:com|cn)/[^\s/\"<>\\^`{|}，。；！？、【】《》]+)")
RE_DETAIL = re.compile(r"https?://\S*kuaishou\.(?:com|cn)/(?:short-video|fw/photo)/(\S+)")
RE_USER = re.compile(r"https?://(?:www|live)\.kuaishou\.com/profile/([^?/\s]+)")


def extract_user_id(text):
    """从快手主页链接提取 user_id。"""
    m = RE_USER.search(text or "")
    return m.group(1) if m else ""


def extract_photo_ids(text, api, headers):
    """从文本提取作品 ID。支持：
    - 完整链接 short-video/ID、fw/photo/ID
    - 短链接 v.kuaishou.com/xxx、kuaishou.com/f/xxx（需联网展开）
    返回作品ID列表（去重保序）。
    """
    from urllib.parse import urlparse, parse_qs
    text = text or ""
    ids = []

    # 先展开短链接
    for u in RE_URL.findall(text):
        if RE_SHORT_V.search(u) or RE_SHORT_F.search(u):
            real = expand_short_url(u, headers, api)
            if real:
                text = text.replace(u, real)

    # 从长链接直接提取
    ids = [m.group(1) for m in RE_DETAIL.finditer(text)]

    # 去重保序
    seen, out = set(), []
    for i in ids:
        i = i.split("?")[0].strip("/")
        if i and i not in seen:
            seen.add(i)
            out.append(i)
    return out


def expand_short_url(url, headers, api):
    """GET 短链接并跟随重定向，返回最终 URL。"""
    try:
        resp = api.r.get(
            url, headers=headers, impersonate=IMPERSONATE,
            timeout=15, allow_redirects=True,
        )
        return str(resp.url) or url
    except Exception as e:
        print(f"  [短链接] 展开失败（{type(e).__name__}），使用原链接")
        return url


# ============================================================
# 快手 API 客户端
# ============================================================
class KuaishouAPI:
    def __init__(self, cookie, cffi_requests):
        self.cookie = cookie
        self.cookies = _cookie_to_dict(cookie)
        self.r = cffi_requests
        self.headers = dict(PC_DATA_HEADERS)
        self.headers["Cookie"] = cookie

    def _post_json(self, url, params, data, referer=None, retries=3):
        """POST 请求，data 为 JSON 字符串。"""
        headers = dict(self.headers)
        if referer:
            headers["Referer"] = referer
        body = json.dumps(data, separators=(",", ":"))
        for attempt in range(retries):
            try:
                resp = self.r.post(
                    f"{url}?{params}" if params else url,
                    data=body, headers=headers,
                    impersonate=IMPERSONATE, timeout=15,
                )
                if resp.status_code == 200:
                    return resp.json()
                print(f"  [请求] HTTP {resp.status_code}，重试 {attempt + 1}/{retries}")
            except Exception as e:
                print(f"  [请求] 异常 {type(e).__name__}: {e}，重试 {attempt + 1}/{retries}")
            time.sleep(1)
        return None

    def fetch_user_posts(self, user_id, max_pages=0):
        """批量获取账号发布作品，返回作品列表（统一 aweme 格式）。

        快手 API 强制签名校验（result:50 签名验证失败），
        因此改用 Playwright 驱动浏览器打开账号主页，
        拦截页面自己发出的（带 __NS_hxfalcon 签名的）feed 请求响应。
        """
        print(f"\n[账号作品] 开始获取 user_id={user_id}")
        raw_feeds = _fetch_feeds_via_playwright(self.cookie, user_id, max_pages)
        if not raw_feeds:
            print("[账号作品] 未获取到作品，停止。")
            return []
        results = []
        for feed in raw_feeds:
            aweme = feed_to_aweme(feed)
            if aweme:
                results.append(aweme)
        print(f"[账号作品] 共获取 {len(results)} 个作品")
        return results

    def fetch_detail(self, photo_id, user_id=""):
        """获取单个作品详情（链接作品用）。

        快手详情接口有签名校验（返回 result:50 签名验证失败），
        因此走网页 HTML 解析：抓取 short-video 页面，解析
        window.__APOLLO_STATE__ 中的 VisionVideoDetailPhoto 节点。
        """
        url = f"{DOMAIN}/short-video/{photo_id}"
        try:
            resp = self.r.get(
                url, headers={"Referer": "https://www.kuaishou.com/new-reco",
                              "Cookie": self.cookie},
                impersonate=IMPERSONATE, timeout=15,
            )
            if resp.status_code != 200:
                print(f"  [详情] HTTP {resp.status_code}")
                return None
            html = resp.text
        except Exception as e:
            print(f"  [详情] 请求异常: {type(e).__name__}: {e}")
            return None

        return parse_detail_html(html, photo_id)


# ============================================================
# 作品详情 HTML 解析（APOLLO_STATE）
# ============================================================
def parse_detail_html(html, photo_id):
    """从快手作品页 HTML 解析 __APOLLO_STATE__，提取作品数据。

    返回统一字段（与账号作品数据结构一致）：
    detailID / photoType / caption / timestamp / download /
    authorID / name
    """
    if not html:
        return None
    # 提取 __APOLLO_STATE__ 的 JSON
    m = re.search(r'window\.__APOLLO_STATE__\s*=\s*(\{.*?\})\s*;', html, re.S)
    if not m:
        # 有些页面用赋值给变量形式
        m = re.search(r'__APOLLO_STATE__\s*=\s*(\{.*?\});', html, re.S)
    if not m:
        print("  [详情] 未找到 __APOLLO_STATE__")
        return None
    raw = m.group(1)
    try:
        state = json.loads(raw)
    except Exception:
        # 尝试修复尾部截断
        try:
            state = json.loads(raw + "}")
        except Exception as e:
            print(f"  [详情] APOLLO_STATE JSON 解析失败: {e}")
            return None

    client = state.get("defaultClient") or {}
    # 找 VisionVideoDetailPhoto 节点
    photo = None
    detail_key = f"VisionVideoDetailPhoto:{photo_id}"
    if detail_key in client:
        photo = client[detail_key]
    else:
        for k, v in client.items():
            if isinstance(v, dict) and v.get("__typename") == "VisionVideoDetailPhoto":
                photo = v
                break
    if not photo:
        print("  [详情] 未找到作品节点 VisionVideoDetailPhoto")
        return None

    # 作者
    author = None
    author_key = None
    # 先看 photo 里是否引用 author
    for k, v in client.items():
        if isinstance(v, dict) and str(v.get("__typename", "")).startswith("VisionVideoDetailAuthor"):
            author = v
            author_key = k
            break
    author_id = (author or {}).get("id") or (author or {}).get("userId") or ""
    author_name = (author or {}).get("name") or (author or {}).get("userName") or ""

    # 时间戳
    ts = photo.get("timestamp") or 0
    if ts:
        try:
            ts_str = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(int(ts) / 1000 if int(ts) > 1e12 else int(ts)))
        except Exception:
            ts_str = ""
    else:
        ts_str = ""

    # 媒体地址
    photo_type = "视频"
    downloads = []
    # 视频
    if photo.get("photoUrl"):
        downloads.append(photo["photoUrl"])
    if photo.get("photoH265Url"):
        downloads.append(photo["photoH265Url"])
    # 图集
    if photo.get("ext_params"):
        ext = photo.get("ext_params") or {}
        atlas = ext.get("atlas") or {}
        cdn = atlas.get("cdn") or []
        lst = atlas.get("list") or []
        if cdn and lst:
            photo_type = "图片"
            base = cdn[0] if isinstance(cdn, list) else cdn
            downloads = [f"https://{base}{p}" if not str(p).startswith("http") else p for p in lst]
    # 图集另一种结构
    if not downloads and photo.get("atlas"):
        atlas = photo["atlas"]
        if isinstance(atlas, list):
            photo_type = "图片"
            downloads = [a.get("url") or a.get("src") for a in atlas if isinstance(a, dict)]

    return {
        "detailID": photo_id,
        "photoType": photo_type,
        "caption": photo.get("caption") or "",
        "timestamp": ts_str,
        "download": downloads,
        "authorID": author_id,
        "name": author_name,
    }


# ============================================================
# Playwright 抓取账号作品（绕开 API 签名校验）
# ============================================================
def _fetch_feeds_via_playwright(cookie, user_id, max_pages=0):
    """用 Playwright 驱动浏览器打开快手账号主页，拦截页面自己发出的
    （带 __NS_hxfalcon 签名的）feed 请求响应，拿到作品列表。

    返回原始 feed 列表（每项含 photo/author 等）。
    """
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("[账号作品] 需要 playwright，正在安装 ...")
        try:
            subprocess.check_call([sys.executable, "-m", "pip", "install", "playwright"])
            from playwright.sync_api import sync_playwright
        except Exception as e:
            print(f"[账号作品] 安装 playwright 失败: {e}")
            print("请手动执行: pip install playwright")
            return []

    cookies = []
    for part in (cookie or "").split(";"):
        if "=" in part:
            k, _, v = part.strip().partition("=")
            cookies.append({
                "name": k.strip(), "value": v.strip(),
                "domain": ".kuaishou.com", "path": "/",
            })

    responses = []
    seen_ids = set()
    total_feeds = 0
    no_more = False
    risk_blocked = False
    try:
        with sync_playwright() as p:
            # 优先用系统 Edge，失败再用内置 chromium
            try:
                browser = p.chromium.launch(
                    channel="msedge", headless=True,
                    args=["--disable-blink-features=AutomationControlled"],
                )
            except Exception:
                browser = p.chromium.launch(
                    headless=True,
                    args=["--disable-blink-features=AutomationControlled"],
                )
            ctx = browser.new_context()
            ctx.add_cookies(cookies)
            page = ctx.new_page()

            def on_resp(resp):
                nonlocal total_feeds, no_more, risk_blocked
                if "/rest/v/profile/feed" in resp.url:
                    try:
                        data = resp.json()
                        # result != 1 说明被风控/需要验证
                        if data.get("result") not in (None, 1):
                            risk_blocked = True
                            print(f"  [风控] feed 接口返回 result={data.get('result')}")
                        # pcursor == "no_more" 是快手明确的"到底"信号
                        if str(data.get("pcursor") or "").lower() == "no_more":
                            no_more = True
                        feeds = data.get("feeds") or []
                        if feeds:
                            # 去重（按作品 ID），避免重复计数
                            fresh = []
                            for f in feeds:
                                fid = str((f.get("photo") or {}).get("id") or "")
                                if fid and fid in seen_ids:
                                    continue
                                if fid:
                                    seen_ids.add(fid)
                                fresh.append(f)
                            if fresh:
                                responses.append(fresh)
                                total_feeds += len(fresh)
                    except Exception:
                        pass

            page.on("response", on_resp)
            page.goto(f"https://www.kuaishou.com/profile/{user_id}",
                      timeout=30000, wait_until="domcontentloaded")
            page.wait_for_timeout(4000)

            # 滚动加载更多（每页最多 20 个）
            # 快手页面是内部滚动容器（.wb-content / .up），window.scrollTo 无效
            pages_loaded = 1
            last_total = total_feeds
            idle_rounds = 0
            MAX_ROUNDS = 500  # 安全上限（约 10000 个作品），避免无限滚动
            rounds = 0
            while True:
                rounds += 1
                if rounds > MAX_ROUNDS:
                    print(f"  [提示] 达到最大滚动轮次 {MAX_ROUNDS}，停止")
                    break
                if max_pages and pages_loaded >= max_pages:
                    break
                if risk_blocked:
                    print("  [风控] 停止滚动，请稍后重试（建议等待几分钟）")
                    break
                if total_feeds == 0:
                    break
                if no_more:
                    break  # 已确认到底
                # 滚动内部容器到底；找不到容器则退回 window
                page.evaluate("""() => {
                    const c = document.querySelector('.wb-content') || document.querySelector('.up');
                    if (c) {
                        c.scrollTop = c.scrollHeight;
                    } else {
                        window.scrollTo(0, document.body.scrollHeight);
                    }
                }""")
                page.wait_for_timeout(2500)
                if no_more:
                    break
                if total_feeds == last_total:
                    idle_rounds += 1
                    # 连续 3 次没有新作品才认为到底（懒加载有时慢）
                    if idle_rounds >= 3:
                        break
                    continue
                idle_rounds = 0
                last_total = total_feeds
                pages_loaded += 1
                print(f"  已加载第 {pages_loaded} 页，累计 {total_feeds} 个作品")

            browser.close()
    except Exception as e:
        print(f"[账号作品] Playwright 抓取异常: {type(e).__name__}: {e}")
        if not responses:
            return []

    # 合并所有页的 feeds
    merged = []
    for page_feeds in responses:
        merged.extend(page_feeds)
    return merged


def feed_to_aweme(feed):
    """把 Playwright 拦截到的 feed 转成统一的 aweme 结构（与网页解析一致）。"""
    photo = feed.get("photo") or {}
    author = feed.get("author") or {}
    detail_id = str(photo.get("id") or "")
    if not detail_id:
        return None

    caption = photo.get("caption") or ""
    ts = photo.get("timestamp") or 0
    ts_str = ""
    if ts:
        try:
            ts_str = time.strftime(
                "%Y-%m-%d %H:%M:%S",
                time.localtime(int(ts) / 1000 if int(ts) > 1e12 else int(ts)),
            )
        except Exception:
            ts_str = ""

    # 媒体地址：photoUrls 数组，取每个的 url
    photo_urls = photo.get("photoUrls") or []
    urls = []
    for pu in photo_urls:
        if isinstance(pu, dict):
            u = pu.get("url") or ""
        else:
            u = str(pu)
        if u:
            urls.append(u)

    # 判断类型：看 URL 是否视频后缀（photoUrls 多个可能是同一视频的多个 CDN 源）
    photo_type = "视频"
    if urls and not any(u.split("?")[0].lower().endswith((".mp4", ".mov", ".m4v")) for u in urls):
        photo_type = "图片"
    # 图集：photo 里没有 video 相关字段，或含 atlas 标记
    if photo.get("atlas") or photo.get("photoType") in ("VERTICAL_ATLAS", "HORIZONTAL_ATLAS"):
        photo_type = "图片"
    # 视频只保留一个地址（多 CDN 源取第一个）
    if photo_type == "视频" and urls:
        urls = [urls[0]]

    return {
        "detailID": detail_id,
        "photoType": photo_type,
        "caption": caption,
        "timestamp": ts_str,
        "download": urls,
        "authorID": str(author.get("id") or ""),
        "name": author.get("name") or "",
    }


# ============================================================
# 媒体地址提取
# ============================================================
def extract_media(aweme):
    """从作品数据提取 (类型, 下载地址列表)。
    返回 ('video', [url]) 或 ('image', [url, ...])，无地址返回 (None, [])。
    """
    if not aweme:
        return None, []
    photo_type = aweme.get("photoType") or ""
    downloads = aweme.get("download") or []
    if not downloads:
        return None, []
    if photo_type == "图片":
        return "image", downloads
    return "video", [downloads[0]]


# ============================================================
# 下载器（重名跳过逻辑仿抖音下载器）
# ============================================================
class Downloader:
    def __init__(self, cffi_requests, headers):
        self.r = cffi_requests
        self.base_headers = headers
        self.recorded = _load_recorded_ids()

    def _download_one(self, url, path, referer):
        headers = dict(self.base_headers)
        headers["Referer"] = referer
        headers["Range"] = "bytes=0-"
        os.makedirs(os.path.dirname(path), exist_ok=True)
        tmp = path + ".part"
        resp = self.r.get(url, headers=headers, impersonate=IMPERSONATE, timeout=60, stream=True)
        if resp.status_code not in (200, 206):
            raise RuntimeError(f"HTTP {resp.status_code}")
        with open(tmp, "wb") as f:
            for chunk in resp.iter_content(chunk_size=64 * 1024):
                if chunk:
                    f.write(chunk)
        os.replace(tmp, path)
        return os.path.getsize(path)

    @staticmethod
    def _resolve_author_folder(uid, nickname):
        """解析作者目录，优先复用同 UID 的最早目录（仿抖音下载器）。"""
        prefix = f"UID{uid}_"
        candidates = []
        try:
            if os.path.isdir(DOWNLOAD_DIR):
                for name in os.listdir(DOWNLOAD_DIR):
                    if name.startswith(prefix) and name.endswith("_发布作品"):
                        p = os.path.join(DOWNLOAD_DIR, name)
                        if os.path.isdir(p):
                            candidates.append(p)
        except Exception:
            pass
        if candidates:
            return min(candidates, key=lambda p: os.path.getctime(p))
        return os.path.join(DOWNLOAD_DIR, f"UID{uid}_{nickname}_发布作品")

    @staticmethod
    def _name_prefix(name):
        """取「时间-类型-作者-」作为重复判断前缀（不含描述）。"""
        parts = name.split("-")
        if len(parts) >= 4:
            return "-".join(parts[:4]) + "-"
        return name

    def download_aweme(self, aweme, referer="https://www.kuaishou.com/"):
        """下载一个作品，重名按三重判断跳过。返回 True 表示有下载动作。"""
        detail_id = str(aweme.get("detailID", ""))
        if detail_id and detail_id in self.recorded:
            print(f"  跳过（已下载记录）: {detail_id}")
            return False
        kind, urls = extract_media(aweme)
        if not kind or not urls:
            print(f"  跳过（无媒体地址）: {detail_id}")
            return False
        author = aweme.get("authorID") or ""
        nickname = safe_filename(aweme.get("name") or "未知作者", 40)
        folder = self._resolve_author_folder(author, nickname)
        # 从目录名反推作者，保证新文件名与历史已下载文件一致
        dirname = os.path.basename(folder)
        author_in_dir = (dirname[len(f"UID{author}_"):-len("_发布作品")]
                         if dirname.startswith(f"UID{author}_") else nickname)
        name = make_aweme_name(aweme, kind="图片" if kind == "image" else "视频",
                               author_override=author_in_dir)

        # ---- 重名预检查（不建目录、不联网）----
        prefix = self._name_prefix(name)

        def _already_exists():
            if not os.path.isdir(folder):
                return False
            try:
                for fn in os.listdir(folder):
                    if fn.startswith(prefix):
                        return True
            except Exception:
                pass
            return False

        if kind == "video":
            target = os.path.join(folder, name + ".mp4")
            if os.path.exists(target) or _already_exists():
                print(f"  跳过（文件已存在）: {name}")
                return False
        else:
            targets = [os.path.join(folder, f"{name}_{i}.jpeg") for i in range(1, len(urls) + 1)]
            existing = [p for p in targets if os.path.exists(p)]
            if len(existing) == len(targets) or _already_exists():
                print(f"  跳过（图片已存在，共{len(targets)}张）: {name}")
                return False
            if existing:
                print(f"  图片已存在 {len(existing)}/{len(targets)} 张，仅补缺失")

        os.makedirs(folder, exist_ok=True)
        ok = True
        try:
            if kind == "video":
                path = os.path.join(folder, name + ".mp4")
                size = self._download_one(urls[0], path, referer)
                print(f"  下载视频: {os.path.basename(path)} ({size / 1024 / 1024:.1f} MB)")
            else:
                for i, url in enumerate(urls, 1):
                    path = os.path.join(folder, f"{name}_{i}.jpeg")
                    if os.path.exists(path):
                        continue
                    size = self._download_one(url, path, referer)
                    print(f"  下载图片: {os.path.basename(path)} ({size / 1024:.0f} KB)")
            if detail_id:
                self.recorded.add(detail_id)
                _record_id(detail_id)
        except Exception as e:
            print(f"  下载失败: {type(e).__name__}: {e}")
            ok = False
        return ok


# ============================================================
# 终端交互
# ============================================================
def prompt_cookie():
    """读取 Cookie；没有则引导输入并保存到 cookie_kuaishou.txt。"""
    cookie = _load_cookie()
    if cookie:
        print(f"[Cookie] 已读取本地 Cookie（{len(cookie)} 字符）")
        return cookie
    print("\n" + "=" * 50)
    print("首次使用需要快手 Cookie。")
    print("获取方法：浏览器登录 kuaishou.com → F12 → Network → 任意请求 → 复制 Cookie 请求头。")
    print("（请粘贴登录后的快手 Cookie，勿使用抖音 Cookie）")
    print("=" * 50)
    while True:
        cookie = input("请粘贴 Cookie（留空重试）: ").strip()
        if cookie:
            _save_cookie(cookie)
            print(f"[Cookie] 已保存到 {COOOKIE_FILE}")
            return cookie
        print("Cookie 不能为空，请重新输入。")


def interactive_download(api, downloader, mode):
    """执行下载任务的交互流程。"""
    if mode == "1":
        # 账号作品
        link = input("请输入快手账号主页链接: ").strip()
        user_id = extract_user_id(link)
        if not user_id:
            print("[错误] 未能从链接中提取 user_id，请确认是快手主页链接。")
            return
        try:
            pages = input("下载页数上限（0=全部，直接回车=全部）: ").strip()
            max_pages = int(pages) if pages else 0
        except ValueError:
            max_pages = 0
        awemes = api.fetch_user_posts(user_id, max_pages=max_pages)
        if not awemes:
            print("[提示] 没有可下载的作品。")
            return
        ok = 0
        for a in awemes:
            if downloader.download_aweme(a, referer=f"{DOMAIN}/profile/{user_id}"):
                ok += 1
        print(f"\n[完成] 账号作品：成功下载 {ok}/{len(awemes)} 个")
    else:
        # 链接作品
        print("请输入作品链接或 ID（可多行，空行结束）:")
        lines = []
        while True:
            line = input().strip()
            if not line:
                break
            lines.append(line)
        text = "\n".join(lines)
        print("[链接作品] 正在解析链接（短链接需联网展开）...")
        ids = extract_photo_ids(text, api, api.headers)
        if not ids:
            print("[错误] 未识别到任何作品 ID。")
            print("  支持：快手作品链接、分享口令(含短链接)、作品ID")
            return
        print(f"[链接作品] 识别到 {len(ids)} 个作品 ID")
        ok = 0
        for photo_id in ids:
            print(f"\n[作品 {photo_id}] 获取详情 ...")
            aweme = api.fetch_detail(photo_id)
            if not aweme:
                print("  获取详情失败，跳过")
                continue
            if downloader.download_aweme(aweme, referer=f"{DOMAIN}/short-video/{photo_id}"):
                ok += 1
        print(f"\n[完成] 链接作品：成功下载 {ok}/{len(ids)} 个")


def main():
    print("=" * 50)
    print("快手作品下载器（单文件 · 终端交互）")
    print("=" * 50)
    cffi_requests = _ensure_curl_cffi()
    cookie = prompt_cookie()
    api = KuaishouAPI(cookie, cffi_requests)
    downloader = Downloader(cffi_requests, api.headers)

    while True:
        print("\n" + "-" * 40)
        print("请选择功能：")
        print("  [1] 批量下载快手账号作品")
        print("  [2] 批量下载链接作品")
        print("  [0] 退出")
        choice = input("请输入选项（0/1/2）: ").strip()
        if choice == "0":
            print("已退出。")
            break
        elif choice in ("1", "2"):
            try:
                interactive_download(api, downloader, choice)
            except KeyboardInterrupt:
                print("\n[中断] 已取消当前任务。")
            except Exception as e:
                print(f"\n[错误] {type(e).__name__}: {e}")
        else:
            print("[提示] 无效选项，请输入 0、1 或 2。")


if __name__ == "__main__":
    main()
