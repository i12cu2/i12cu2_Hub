# -*- coding: utf-8 -*-
"""
抖音作品下载器（单文件 / 终端交互）
=====================================
功能（仅两项，极度精简）：
    1. 批量下载抖音账号作品 —— 输入账号主页链接，下载该账号全部发布作品
    2. 批量下载链接作品 —— 输入一个或多个作品链接，批量下载

形态：
    - 单个 .py 文件，双击/命令行运行即可
    - 首次运行输入 Cookie，自动保存到本地 cookie_douyin.txt，之后自动读取
    - 循环菜单交互，下载完可继续选下一个任务

依赖：
    - curl_cffi（抖音 API 需要浏览器指纹；缺失时自动 pip 安装）
    其余均为 Python 标准库。

技术来源：
    - 签名算法（SM3 / A-Bogus / WebSign）
      及其引用的 Evil0ctal/Douyin_TikTok_Download_API (Apache-2.0)。
      仅用于个人学习研究，请遵守平台条款与相关法律法规。

用法：
    python 抖音下载器.py
"""

# ============================================================
# ★★★ 配置区（按需修改）★★★
# ============================================================
# 下载根路径：作品会保存到该目录下，按作者分子文件夹
DOWNLOAD_ROOT = r"D:\视频素材\Volume"
# 作者文件夹命名格式：UID{uid}_{nickname}_发布作品
# ============================================================

import os
import sys
import json
import time
import re
import hashlib
from random import Random
from urllib.parse import urlencode, quote, unquote, parse_qsl, urlsplit

# 禁止生成 __pycache__ 缓存文件夹
sys.dont_write_bytecode = True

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
            import subprocess
            subprocess.check_call([sys.executable, "-m", "pip", "install", "curl_cffi"])
            from curl_cffi import requests as cffi_requests
            return cffi_requests
        except Exception as e:
            print("[依赖] 安装 curl_cffi 失败：%s" % e)
            print("请手动执行：pip install curl_cffi")
            sys.exit(1)


# ============================================================
# 第一部分：SM3 哈希（a_bogus 签名所需）
# ============================================================
_MASK = 0xFFFFFFFF
_IV = (
    0x7380166F, 0x4914B2B9, 0x172442D7, 0xDA8A0600,
    0xA96F30BC, 0x163138AA, 0xE38DEE4D, 0xB0FB0E4E,
)
_T0 = 0x79CC4519
_T1 = 0x7A879D8A


def _rotl(value, bits):
    bits %= 32
    return ((value << bits) & _MASK) | (value >> (32 - bits))


def _ff(i, x, y, z):
    return x ^ y ^ z if i < 16 else (x & y) | (x & z) | (y & z)


def _gg(i, x, y, z):
    return x ^ y ^ z if i < 16 else (x & y) | ((~x & _MASK) & z)


def _sm3_expand(block):
    w = [int.from_bytes(block[i * 4:i * 4 + 4], "big") for i in range(16)]
    for i in range(16, 68):
        x = w[i - 16] ^ w[i - 9] ^ _rotl(w[i - 3], 15)
        x = x ^ _rotl(x, 15) ^ _rotl(x, 23)
        w.append((x ^ _rotl(w[i - 13], 7) ^ w[i - 6]) & _MASK)
    w1 = [(w[i] ^ w[i + 4]) & _MASK for i in range(64)]
    return w, w1


def _sm3_compress(state, block):
    w, w1 = _sm3_expand(block)
    a, b, c, d, e, f, g, h = state
    for j in range(64):
        t = _T0 if j < 16 else _T1
        ss1 = _rotl((_rotl(a, 12) + e + _rotl(t, j)) & _MASK, 7)
        ss2 = ss1 ^ _rotl(a, 12)
        tt1 = (_ff(j, a, b, c) + d + ss2 + w1[j]) & _MASK
        tt2 = (_gg(j, e, f, g) + h + ss1 + w[j]) & _MASK
        d, c, b, a = c, _rotl(b, 9), a, tt1
        h, g, f, e = g, _rotl(f, 19), e, (tt2 ^ _rotl(tt2, 9) ^ _rotl(tt2, 17)) & _MASK
    return tuple((x ^ y) & _MASK for x, y in zip(state, (a, b, c, d, e, f, g, h)))


def _sm3_pad(message):
    bit_length = len(message) * 8
    padded = message + b"\x80"
    padded += b"\x00" * ((56 - len(padded) % 64) % 64)
    return padded + bit_length.to_bytes(8, "big")


def sm3_to_array(data):
    if isinstance(data, str):
        raw = data.encode("utf-8")
    elif isinstance(data, bytes):
        raw = data
    else:
        raw = bytes(data)
    state = _IV
    padded = _sm3_pad(raw)
    for offset in range(0, len(padded), 64):
        state = _sm3_compress(state, padded[offset:offset + 64])
    result = b"".join(word.to_bytes(4, "big") for word in state)
    return list(result)


# ============================================================
# 第二部分：A-Bogus 签名
# ============================================================
_ALPHABETS = {
    "s3": "ckdp1h4ZKsUB80/Mfvw36XIgR25+WQAlEi7NLboqYTOPuzmFjJnryx9HVGDaStCe",
    "s4": "Dkdpgh2ZmsQB80/MfvV36XI1R45-WUAlEixNLwoqYTOPuzKFjJnry79HbGcaStCe",
}
_AB_SALT = "dhzx"
_AB_HEADER_MAGIC = (3, 82)
_AB_SDK_VERSION = (1, 0, 1, 0)
_AB_PAYLOAD_KEY = 0xD3
_AB_FORTNIGHT_EPOCH_MS = 1721836800000
_AB_PAGE_ID = 6241
_AB_AID = 6383
_AB_NOISE_MASKS = (0x91, 0x42, 0x2C)
_AB_DATA_MASKS = (0x6E, 0xBD, 0xD3)
_AB_FIELD_ORDER = (
    "L34", "L44", "L56", "L61", "L73", "L29", "L70", "L45", "L35", "L49",
    "L38", "L66", "L51", "L68", "L28", "L48", "L64", "L47", "L30", "L71",
    "L26", "L55", "L31", "L69", "L59", "L40", "L62", "L63", "L27", "L72",
    "L41", "L74", "L57", "L52", "L42", "L39", "L33", "L67", "L53", "L43",
    "L65", "L46", "L36", "L24", "L60", "L32", "L79", "L80", "L84", "L85",
)
_AB_CANARIES = ((3, 11, 12), (4, 8, 9), (5, 12, 13))
_AB_ENV_FLAGS = 1
_AB_DETECT_FLAGS = 14
_AB_NR_FLAGS = 0x21
_AB_NR_TAG = (0, 0, 0, 0)
_AB_TRIPWIRE_LOCKED = 3
_AB_CALL_BUCKET = 6
_AB_DEFAULT_BROWSER_INFO = "1536|742|1536|864|1536|864|1536|864|MacIntel"
_AB_HEADER_NOISE_BANDS = {
    "chrome": 0, "firefox": 40, "safari": 81, "edge": 125,
    "huawei": 170, "other": 210,
}
_AB_TRIPWIRE_SET = 0xB2
_AB_TRIPWIRE_FREE = 0x4D


def _ab_family_of(ua):
    ua = ua.lower()
    for name in ("edg", "huawei", "firefox", "chrome", "safari"):
        if name in ua:
            return {"edg": "edge"}.get(name, name)
    return "other"


def _ab_header_noise(ua, rng):
    base = _AB_HEADER_NOISE_BANDS.get(_ab_family_of(ua), _AB_HEADER_NOISE_BANDS["other"])
    return (base + int(rng.random() * 40)) & 0xFF


def _ab_probe_noise(rng):
    value = int(rng.random() * 240)
    return value + value % 2 + 1 if value > 109 else value


def _ab_tripwire_noise(rng):
    return (int(rng.random() * 255) & _AB_TRIPWIRE_FREE) | _AB_TRIPWIRE_SET


def _ab_mask_pair(pair, rng, low=None, high=None):
    noise = int(rng.random() * 65535)
    low = noise & 0xFF if low is None else low & 0xFF
    high = (noise >> 8) & 0xFF if high is None else high & 0xFF
    return [
        (low & 0xAA) | (pair[0] & 0x55),
        (low & 0x55) | (pair[0] & 0xAA),
        (high & 0xAA) | (pair[1] & 0x55),
        (high & 0x55) | (pair[1] & 0xAA),
    ]


def _ab_expand_noise(body, rng):
    out = bytearray()
    for offset in range(0, len(body), 3):
        group = body[offset:offset + 3]
        if len(group) < 3:
            out.append(group[0])
            if len(group) > 1 and group[1]:
                out.append(group[1])
            continue
        noise = int(rng.random() * 1000) & 0xFF
        out.extend(
            (noise & mask) | (byte & data)
            for mask, data, byte in zip(_AB_NOISE_MASKS, _AB_DATA_MASKS, group)
        )
        out.append(
            (group[0] & _AB_NOISE_MASKS[0])
            | (group[1] & _AB_NOISE_MASKS[1])
            | (group[2] & _AB_NOISE_MASKS[2])
        )
    return bytes(out)


def _ab_js_bytes(text):
    out = bytearray()
    units = text.encode("utf-16-le")
    for index in range(0, len(units), 2):
        code = units[index] | (units[index + 1] << 8)
        if code & 0xFF00:
            out.append(code >> 8)
        out.append(code & 0xFF)
    return bytes(out)


def _ab_le_bytes(value, count):
    return [(value >> (8 * index)) & 0xFF for index in range(count)]


def _ab_canary(digest, offset, sentinel, fallback):
    for byte in digest[offset:]:
        if byte != sentinel:
            return byte
    return fallback


def _ab_digest_of(text):
    return sm3_to_array(sm3_to_array(text + _AB_SALT))


def _ab_user_agent_digest(ua):
    key = bytes((_AB_ENV_FLAGS // 256, _AB_ENV_FLAGS % 256, _AB_DETECT_FLAGS % 256))
    sealed = _ab_rc4(key, bytes(byte & 0xFF for byte in _ab_js_bytes(ua.strip())))
    return sm3_to_array(_ab_encode_base64(sealed, "s3"))


# 三条哈希链：(slots, indices, canary)
_AB_DIGEST_CHAINS = {
    "query": (("L48", "L49", "L51"), (9, 18), _AB_CANARIES[0]),
    "body": (("L52", "L53", "L55"), (10, 19), _AB_CANARIES[1]),
    "user_agent": (("L56", "L57", "L59"), (11, 21), _AB_CANARIES[2]),
}


def _ab_chain_bytes(chain, digest):
    slots, (first, second), canary = chain
    return (
        digest[first],
        digest[second],
        _ab_canary(digest, canary[0], canary[1], canary[2]),
    )


def _ab_rc4(key, data):
    box = [0] * 256
    for i in range(256):
        box[255 - i] = i
    j = 0
    for i in range(256):
        j = (j * box[i] + j + key[i % len(key)]) % 256
        box[i], box[j] = box[j], box[i]
    out = bytearray(len(data))
    i = j = 0
    for index, byte in enumerate(data):
        i = (i + 1) % 256
        j = (j + box[i]) % 256
        box[i], box[j] = box[j], box[i]
        out[index] = byte ^ box[(box[i] + box[j]) % 256]
    return bytes(out)


def _ab_encode_base64(data, alphabet="s4"):
    table = _ALPHABETS[alphabet]
    out = []
    for offset in range(0, len(data), 3):
        chunk = data[offset:offset + 3]
        block = int.from_bytes(chunk + b"\x00" * (3 - len(chunk)), "big")
        digits = [(block >> shift) & 0x3F for shift in (18, 12, 6, 0)]
        out.extend(table[d] for d in digits[:len(chunk) + 1])
    out.append("=" * ((4 - len(out) % 4) % 4))
    return "".join(out)


def a_bogus(query, user_agent, body="", now_ms=None, rng=None):
    """计算 a_bogus 签名值（未做 URL 编码）。"""
    rng = rng or Random()
    now = now_ms if now_ms is not None else int(time.time() * 1000)
    if now < _AB_FORTNIGHT_EPOCH_MS:
        raise ValueError("clock before a_bogus epoch (需要毫秒时间戳)")
    digests = {
        "query": _ab_digest_of(query),
        "body": _ab_digest_of(body),
        "user_agent": _ab_user_agent_digest(user_agent),
    }
    ink = now - 1
    fortnights = (now - _AB_FORTNIGHT_EPOCH_MS) // (1000 * 60 * 60 * 24 * 14)
    info_bytes = _ab_js_bytes(_AB_DEFAULT_BROWSER_INFO)
    tail_bytes = _ab_js_bytes(f"{(now + 3) & 0xFF},")
    fields = {
        "L24": 41, "L26": fortnights, "L27": _AB_CALL_BUCKET, "L28": 3,
        "L35": _AB_ENV_FLAGS & 0xFF, "L36": (_AB_ENV_FLAGS // 256) & 0xFF,
        "L38": _AB_NR_FLAGS & 0xFF, "L39": (_AB_NR_FLAGS >> 8) & 0xFF,
        "L66": _AB_TRIPWIRE_LOCKED,
        "L79": len(info_bytes) & 0xFF, "L80": (len(info_bytes) >> 8) & 0xFF,
        "L84": len(tail_bytes) & 0xFF, "L85": (len(tail_bytes) >> 8) & 0xFF,
    }
    for i, byte in enumerate(_ab_le_bytes(now, 6)):
        fields[f"L{29 + i}"] = byte
    for i, byte in enumerate(_ab_le_bytes(_AB_DETECT_FLAGS, 4)):
        fields[f"L{44 + i}"] = byte
    for i, byte in enumerate(_AB_NR_TAG):
        fields[f"L{40 + i}"] = byte
    for i, byte in enumerate(_ab_le_bytes(ink, 6)):
        fields[f"L{60 + i}"] = byte
    for i, byte in enumerate(_ab_le_bytes(_AB_PAGE_ID, 4)):
        fields[f"L{67 + i}"] = byte
    for i, byte in enumerate(_ab_le_bytes(_AB_AID, 4)):
        fields[f"L{71 + i}"] = byte
    for name, chain in _AB_DIGEST_CHAINS.items():
        written = _ab_chain_bytes(chain, digests[name])
        for slot, value in zip(chain[0], written):
            fields[slot] = value

    version = _ab_mask_pair(_AB_SDK_VERSION[:2], rng) + _ab_mask_pair(
        _AB_SDK_VERSION[2:], rng,
        low=_ab_probe_noise(rng), high=_ab_tripwire_noise(rng),
    )
    checksum = 0
    for byte in version:
        checksum ^= byte
    for name in _AB_FIELD_ORDER:
        checksum ^= fields[name]

    body_bytes = bytes(fields[name] for name in _AB_FIELD_ORDER)
    body_bytes += info_bytes
    body_bytes += tail_bytes
    body_bytes += bytes((checksum,))
    header = bytes(_ab_mask_pair(
        _AB_HEADER_MAGIC, rng, high=_ab_header_noise(user_agent, rng)
    ))
    frame = _ab_expand_noise(body_bytes, rng)
    sealed = _ab_rc4(bytes((_AB_PAYLOAD_KEY,)), bytes(version) + frame)
    return _ab_encode_base64(header + sealed, "s4")


# ============================================================
# 第三部分：WebSign 签名（受保护接口 + uifid 时使用）
# ============================================================
_WS_SALT = "A96D855A08C0A9707F8BEF0D9A527E4E"
_WS_SIGNATURE_PARAM = "x-secsdk-web-signature"
_WS_UIFID_PARAM = "uifid"
_WS_TIMESTAMP_PARAM = "timestamp"


def _ws_query_pairs(query):
    pairs = []
    for part in query.split("&"):
        if not part:
            continue
        name, _, value = part.partition("=")
        pairs.append((unquote(name), unquote(value)))
    return pairs


def _ws_encode_pairs(pairs):
    return "&".join(
        f"{quote(name, safe='*-._')}={quote(value, safe='*-._')}"
        for name, value in pairs
    )


def _ws_normalize_query(query):
    return _ws_encode_pairs(_ws_query_pairs(query))


def _ws_sign(query, uifid):
    stamp = str(int(time.time()))
    pairs = _ws_query_pairs(query)
    if not any(name == _WS_UIFID_PARAM for name, _ in pairs):
        pairs.append((_WS_UIFID_PARAM, uifid))
    pairs.append((_WS_TIMESTAMP_PARAM, stamp))
    hashed = _ws_encode_pairs(pairs)
    signature = hashlib.md5(
        f"{uifid}_{stamp}_{_WS_SALT}_{hashed}".encode()
    ).hexdigest()
    return f"{hashed}&{_WS_SIGNATURE_PARAM}={signature}"


# ============================================================
# 第四部分：签名分发（模拟 DouYinParams.sign_url）
# ============================================================
_SIGNED_PATHS = frozenset({
    "/aweme/v1/web/aweme/detail/",
    "/aweme/v1/web/aweme/post/",
    "/aweme/v1/web/aweme/favorite/",
    "/aweme/v1/web/mix/aweme/",
    "/aweme/v1/web/collects/list/",
})


def _normalize_query(query):
    if query is None:
        return ""
    if isinstance(query, dict):
        return urlencode(query, doseq=True)
    if isinstance(query, str):
        return urlencode(parse_qsl(query, keep_blank_values=True), doseq=True)
    return str(query)


def _get_query_value(query, name):
    for part in query.split("&"):
        if not part:
            continue
        key, _, value = part.partition("=")
        if unquote(key) == name:
            return unquote(value)
    return ""


def sign_url(url, params, user_agent):
    """生成带签名的最终 query 字符串。"""
    query = _normalize_query(params)
    path = urlsplit(url).path or "/"
    if not path.startswith("/"):
        path = "/" + path
    if not path.endswith("/"):
        path += "/"
    protected = path in _SIGNED_PATHS
    uifid = _get_query_value(query, _WS_UIFID_PARAM) if protected else ""
    if uifid:
        query = _ws_normalize_query(query)
    ab = a_bogus(query, user_agent)
    signed = f"{query}&a_bogus={quote(ab, safe='')}"
    if not uifid:
        return signed
    return _ws_sign(signed, uifid)


# ============================================================
# 第五部分：常量与全局配置
# ============================================================
DOMAIN = "https://www.douyin.com/"
USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/146.0.0.0 Safari/537.36"
)
IMPERSONATE = "chrome146"
REFERER = "https://www.douyin.com/?recommend=1"

BASE_PARAMS = {
    "device_platform": "webapp",
    "aid": "6383",
    "channel": "channel_pc_web",
    "update_version_code": "170400",
    "pc_client_type": "1",
    "pc_libra_divert": "Mac",
    "support_h265": "1",
    "support_dash": "1",
    "version_code": "290100",
    "version_name": "29.1.0",
    "cookie_enabled": "true",
    "screen_width": "1536",
    "screen_height": "864",
    "browser_language": "zh-CN",
    "browser_platform": "MacIntel",
    "browser_name": "Chrome",
    "browser_version": "146.0.0.0",
    "browser_online": "true",
    "engine_name": "Blink",
    "engine_version": "146.0.0.0",
    "os_name": "Mac OS",
    "os_version": "10.15.7",
    "cpu_core_num": "16",
    "device_memory": "8",
    "platform": "PC",
    "downlink": "10",
    "effective_type": "4g",
    "round_trip_time": "200",
    "uifid": "",
    "msToken": "",
}

POST_API = DOMAIN + "aweme/v1/web/aweme/post/"
DETAIL_API = DOMAIN + "aweme/v1/web/aweme/detail/"

HERE = os.path.dirname(os.path.abspath(__file__))
COOKIE_FILE = os.path.join(HERE, "cookie_douyin.txt")
DOWNLOAD_DIR = DOWNLOAD_ROOT   # 下载根目录取自顶部配置区
RECORD_FILE = os.path.join(HERE, "downloaded_ids.txt")


def _load_cookie():
    """读取已保存的 Cookie；没有则返回空串。"""
    if os.path.exists(COOKIE_FILE):
        try:
            with open(COOKIE_FILE, encoding="utf-8-sig") as f:
                return f.read().strip().lstrip("\ufeff")
        except Exception:
            return ""
    return ""


def _save_cookie(cookie):
    with open(COOKIE_FILE, "w", encoding="utf-8") as f:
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
# 第六部分：链接解析
# ============================================================
RE_USER = re.compile(r"https://www\.douyin\.com/user/([A-Za-z0-9_-]+)")
RE_DETAIL = re.compile(r"(?:video|note|slides)/(\d{19})")
RE_DETAIL_ID = re.compile(r"\b(\d{19})\b")
# 从分享口令文本里提取 URL（排除中文标点，参考原项目 Requester.URL）
RE_URL = re.compile(r"https?://[^\s\"<>\\^`{|}，。；！？、【】《》]+")


def extract_sec_user_id(text):
    """从账号主页链接提取 sec_user_id。"""
    m = RE_USER.search(text or "")
    return m.group(1) if m else ""


def expand_short_url(url, headers, cffi_requests, impersonate):
    """GET 短链接并跟随重定向，返回最终 URL（含真实作品 ID）。失败返回原 URL。"""
    try:
        resp = cffi_requests.get(
            url, headers=headers, impersonate=impersonate,
            timeout=15, allow_redirects=True,
        )
        return str(resp.url) or url
    except Exception as e:
        print(f"  [短链接] 展开失败（{type(e).__name__}），使用原链接")
        return url


def extract_detail_ids(text, api=None):
    """从文本中提取作品 ID。

    支持：
      - 作品链接 / 分享链接中的 19 位 ID
      - 独立 19 位数字 ID
      - 抖音短链接（v.douyin.com/xxx）——需传入 api 以跟随重定向展开
    """
    text = text or ""
    # 1) 先把文本里的短链接展开为真实 URL
    expanded = text
    if api is not None:
        urls = RE_URL.findall(text)
        for u in urls:
            if any(h in u for h in ("v.douyin.com", "iesdouyin.com", "tiktok.com")) \
                    or not RE_DETAIL_ID.search(u):
                real = expand_short_url(u, api.headers, api.r, IMPERSONATE)
                if real and real != u:
                    expanded = expanded.replace(u, real)
    # 2) 合并「链接中的 ID」与「独立 19 位数字 ID」，去重保序
    ids = RE_DETAIL.findall(expanded) + RE_DETAIL_ID.findall(expanded)
    seen, out = set(), []
    for i in ids:
        if i not in seen:
            seen.add(i)
            out.append(i)
    return out


# ============================================================
# 第七部分：API 客户端
# ============================================================
class DouyinAPI:
    def __init__(self, cookie, cffi_requests):
        self.cookie = cookie
        self.cookies = _cookie_to_dict(cookie)
        self.r = cffi_requests
        self.headers = {
            "User-Agent": USER_AGENT,
            "Referer": REFERER,
            "Accept": "*/*",
            "Accept-Language": "zh-CN,zh;q=0.9",
            "Cookie": cookie,
        }

    def _ci_cookie(self, name):
        """大小写不敏感地取 Cookie 值（抖音 Cookie 里是 UIFID 大写）。"""
        key = next((k for k in self.cookies if k.lower() == name.lower()), None)
        return self.cookies.get(key, "") if key else ""

    def _base_params(self, uifid=""):
        p = dict(BASE_PARAMS)
        # UIFID 才是有效的访客 ID（UIFID_TEMP 是临时值，不要用）
        p["uifid"] = uifid or self._ci_cookie("UIFID")
        # msToken 优先用 Cookie 里的，否则随机伪装
        p["msToken"] = self._ci_cookie("msToken")
        if not p["msToken"]:
            import string
            import random
            chars = string.digits + string.ascii_uppercase + string.ascii_lowercase
            p["msToken"] = "".join(random.choice(chars) for _ in range(156))
        return p

    def _get_json(self, api, extra_params, referer=None, retries=3):
        """带签名与重试的 GET 请求。"""
        params = self._base_params()
        params.update(extra_params)
        headers = dict(self.headers)
        if referer:
            headers["Referer"] = referer
        for attempt in range(retries):
            try:
                query = sign_url(api, params, USER_AGENT)
                resp = self.r.get(
                    f"{api}?{query}",
                    headers=headers,
                    impersonate=IMPERSONATE,
                    timeout=15,
                )
                if resp.status_code == 200:
                    return resp.json()
                print(f"  [请求] HTTP {resp.status_code}，重试 {attempt + 1}/{retries}")
            except Exception as e:
                print(f"  [请求] 异常 {type(e).__name__}: {e}，重试 {attempt + 1}/{retries}")
            time.sleep(1)
        return None

    def fetch_user_posts(self, sec_user_id, max_pages=0, earliest=None):
        """批量获取账号发布作品，返回作品列表。"""
        print(f"\n[账号作品] 开始获取 sec_user_id={sec_user_id}")
        results = []
        cursor = 0
        page = 0
        while True:
            page += 1
            params = {
                "sec_user_id": sec_user_id,
                "max_cursor": cursor,
                "locate_query": "false",
                "show_live_replay_strategy": "1",
                "need_time_list": "1",
                "time_list_query": "0",
                "whale_cut_token": "",
                "cut_version": "1",
                "count": 18,
                "publish_video_strategy_type": "2",
                "from_user_page": "1",
                "version_code": "170400",
                "version_name": "17.4.0",
            }
            data = self._get_json(
                POST_API, params, referer=f"{DOMAIN}user/{sec_user_id}"
            )
            if not data:
                print("[账号作品] 获取数据失败，停止。")
                break
            aweme_list = data.get("aweme_list") or []
            if not aweme_list:
                if data.get("status_code") == 0:
                    print("[账号作品] Cookie 未登录或无数据，停止。")
                else:
                    print("[账号作品] 未获取到作品，停止。")
                break
            results.extend(aweme_list)
            print(f"  第 {page} 页：获取 {len(aweme_list)} 个作品，累计 {len(results)}")

            # 截止日期判断（作品发布时间早于 earliest 则停止）
            if earliest:
                stop = False
                for a in aweme_list:
                    ct = a.get("create_time", 0)
                    if ct and time.localtime(ct).tm_year < earliest:
                        stop = True
                        break
                if stop:
                    print(f"[账号作品] 已到达截止年份 {earliest}，停止。")
                    break

            if not data.get("has_more"):
                break
            new_cursor = data.get("max_cursor", 0)
            if new_cursor == cursor:
                break
            cursor = new_cursor
            if max_pages and page >= max_pages:
                print(f"[账号作品] 达到页数上限 {max_pages}，停止。")
                break
        print(f"[账号作品] 共获取 {len(results)} 个作品")
        return results

    def fetch_detail(self, aweme_id):
        """获取单个作品详情。"""
        params = {
            "aweme_id": aweme_id,
            "version_code": "190500",
            "version_name": "19.5.0",
        }
        data = self._get_json(
            DETAIL_API, params, referer=f"{DOMAIN}video/{aweme_id}"
        )
        if not data:
            return None
        return data.get("aweme_detail")


# ============================================================
# 第八部分：媒体地址提取
# ============================================================
def extract_media(aweme):
    """从作品数据提取 (类型, 下载地址列表)。
    返回 ('video', [url]) 或 ('image', [url, ...])，无地址返回 (None, [])。
    """
    if not aweme:
        return None, []
    images = aweme.get("images")
    if images:
        urls = []
        for img in images:
            ul = (img.get("url_list") or [])
            if ul:
                urls.append(ul[-1])
        if urls:
            return "image", urls
    video = aweme.get("video")
    if video:
        # 优先 bit_rate 中最高分辨率
        bit_rates = video.get("bit_rate") or []
        best = None
        for br in bit_rates:
            pa = br.get("play_addr") or {}
            h = pa.get("height", 0)
            w = pa.get("width", 0)
            score = max(h, w)
            if best is None or score > best[0]:
                best = (score, pa.get("url_list") or [])
        if best and best[1]:
            return "video", [best[1][-1]]
        pa = video.get("play_addr") or {}
        ul = pa.get("url_list") or []
        if ul:
            return "video", [ul[-1]]
    return None, []


def safe_filename(name, max_len=100):
    """清理文件名中的非法字符。"""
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
    """按「中文算2、其他算1」的宽度截取，与 DouK 的 truncate_string 一致。"""
    count = 0
    result = ""
    for char in s:
        count += 2 if _is_chinese_char(char) else 1
        if count > length:
            break
        result += char
    return result


def beautify_string(s, length=64):
    """与 DouK-Downloader 的 beautify_string 完全一致：
    超过长度时取「前1/4...后1/4」的形式（用 ... 省略中间）。
    """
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
    """生成作品文件名，与 DouK-Downloader 保持一致：
    {YYYY-MM-DD HH.MM.SS}-{视频|图集}-{作者}-{描述}
    并用同款 beautify_string 截断，这样已下载作品能被「文件已存在」检查正确跳过。

    author_override: 指定作者名（用于复用历史目录名，避免昵称变更导致文件名不一致）
    """
    desc = (aweme.get("desc") or "").strip()
    author = (author_override or ((aweme.get("author") or {}).get("nickname") or "")).strip()
    ct = aweme.get("create_time", 0)
    try:
        timestr = time.strftime("%Y-%m-%d %H.%M.%S", time.localtime(ct)) if ct else ""
    except Exception:
        timestr = ""
    if kind is None:
        kind = "图集" if aweme.get("images") else "视频"
    # DouK 只对「描述」做 beautify_string(desc_length=64) 截断，再拼接到文件名
    desc = beautify_string(desc, 64)
    parts = [p for p in (timestr, kind, author, desc) if p]
    name = "-".join(parts)
    # 清理非法字符（保留中文、字母数字、常用标点）
    return safe_filename(name, 400) or str(aweme.get("aweme_id", "unknown"))


# ============================================================
# 第九部分：下载器
# ============================================================
class Downloader:
    def __init__(self, cffi_requests, headers):
        self.r = cffi_requests
        self.base_headers = headers
        self.recorded = _load_recorded_ids()

    def _download_one(self, url, path, referer):
        """下载单个文件（支持断点续传的基本形式）。"""
        headers = dict(self.base_headers)
        headers["Referer"] = referer
        headers["Range"] = "bytes=0-"
        os.makedirs(os.path.dirname(path), exist_ok=True)
        # 临时文件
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
        """解析作者目录，优先复用已存在的同 UID 目录。

        抖音作者可能改昵称（例如「茹」→「茹.」），若每次都按当前昵称建目录，
        同一账号会分裂成多个文件夹。这里以 UID 为准：
          - 已存在 UID 相同的目录 → 直接复用（取最早创建的那个，即原始目录）
          - 否则新建 UID{uid}_{nickname}_发布作品
        """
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
            # 优先复用最早创建的目录（通常是最初的那次下载）
            return min(candidates, key=lambda p: os.path.getctime(p))
        return os.path.join(DOWNLOAD_DIR, f"UID{uid}_{nickname}_发布作品")

    @staticmethod
    def _name_prefix(timestr_with_kind, folder):
        """取「时间-类型-作者-」作为重复判断前缀（不含描述，避免截断误差）。"""
        parts = timestr_with_kind.split("-")
        # 名字形如：2025-03-15 20.24.53-视频-眠眠清-描述
        # 日期本身含两个短横线，所以取前 4 段即为「日期-视频-作者」
        if len(parts) >= 4:
            return "-".join(parts[:4]) + "-"
        return timestr_with_kind

    def download_aweme(self, aweme, referer="https://www.douyin.com/"):
        """下载一个作品（视频或图集）。

        重名跳过规则：
          - 视频：目标 mp4 已存在 → 跳过，不发请求
          - 图集：所有图片都已存在 → 整个作品跳过；
                  部分存在 → 只补下载缺失的图
        返回 True 表示本次有下载动作，False 表示跳过/失败。
        """
        aweme_id = str(aweme.get("aweme_id", ""))
        if aweme_id and aweme_id in self.recorded:
            print(f"  跳过（已下载记录）: {aweme_id}")
            return False

        kind, urls = extract_media(aweme)
        if not kind or not urls:
            print(f"  跳过（无媒体地址）: {aweme_id}")
            return False

        author = aweme.get("author") or {}
        uid = str(author.get("uid") or "0")
        nickname = safe_filename(author.get("nickname") or "未知作者", 40)
        folder = self._resolve_author_folder(uid, nickname)
        # 目录名格式 UID{uid}_{作者}_发布作品，取其中作者部分作为文件名里的作者，
        # 保证与历史已下载文件名一致（防止昵称变更导致重复下载）
        dirname = os.path.basename(folder)
        author_in_dir = dirname[len(f"UID{uid}_"):-len("_发布作品")] if dirname.startswith(f"UID{uid}_") else nickname
        name = make_aweme_name(aweme, kind="图集" if kind == "image" else "视频",
                               author_override=author_in_dir)

        # ---- 先做重名预检查（不建目录、不联网）----
        # 预检查用「时间-类型-作者」前缀做模糊匹配，
        # 避免因描述截断差 1~2 个字符导致漏判重复
        prefix = self._name_prefix(timestr_with_kind=name, folder=folder)

        def _already_exists():
            """同目录下是否已有该作品（按前缀匹配，忽略扩展名与序号）。"""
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
                print(f"  跳过（图集已存在，共{len(targets)}张）: {name}")
                return False
            if existing:
                print(f"  图集已存在 {len(existing)}/{len(targets)} 张，仅补缺失")

        # ---- 确实需要下载，再建目录 ----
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
                        continue  # 已有这张，跳过
                    size = self._download_one(url, path, referer)
                    print(f"  下载图集: {os.path.basename(path)} ({size / 1024:.0f} KB)")
            if aweme_id:
                self.recorded.add(aweme_id)
                _record_id(aweme_id)
        except Exception as e:
            print(f"  下载失败: {type(e).__name__}: {e}")
            ok = False
        return ok


# ============================================================
# 第十部分：终端交互
# ============================================================
def prompt_cookie():
    """首次运行引导输入 Cookie。"""
    cookie = _load_cookie()
    if cookie:
        print(f"[Cookie] 已读取本地 Cookie（{len(cookie)} 字符）")
        return cookie
    print("\n" + "=" * 50)
    print("首次使用需要抖音 Cookie。")
    print("获取方法：浏览器登录 douyin.com → F12 → Network → 任意请求 → 复制 Cookie 请求头。")
    print("（关键字段：msToken、uifid、sessionid、odin_tt 等，建议复制完整 Cookie）")
    print("=" * 50)
    while True:
        cookie = input("请粘贴 Cookie（留空重试）: ").strip()
        if cookie:
            _save_cookie(cookie)
            print(f"[Cookie] 已保存到 {COOKIE_FILE}")
            return cookie
        print("Cookie 不能为空，请重新输入。")


def interactive_download(api, downloader, mode):
    """执行下载任务的交互流程。"""
    if mode == "1":
        # 账号作品
        link = input("请输入抖音账号主页链接: ").strip()
        sec_user_id = extract_sec_user_id(link)
        if not sec_user_id:
            print("[错误] 未能从链接中提取 sec_user_id，请确认是账号主页链接。")
            return
        try:
            pages = input("下载页数上限（0=全部，直接回车=全部）: ").strip()
            max_pages = int(pages) if pages else 0
        except ValueError:
            max_pages = 0
        awemes = api.fetch_user_posts(sec_user_id, max_pages=max_pages)
        if not awemes:
            print("[提示] 没有可下载的作品。")
            return
        ok = 0
        for a in awemes:
            if downloader.download_aweme(a, referer=f"{DOMAIN}user/{sec_user_id}"):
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
        ids = extract_detail_ids(text, api=api)
        if not ids:
            print("[错误] 未识别到任何作品 ID。")
            print("  支持：完整作品链接、分享口令（含短链接）、19 位作品 ID")
            return
        print(f"[链接作品] 识别到 {len(ids)} 个作品 ID")
        ok = 0
        for aweme_id in ids:
            print(f"\n[作品 {aweme_id}] 获取详情 ...")
            aweme = api.fetch_detail(aweme_id)
            if not aweme:
                print(f"  获取详情失败，跳过")
                continue
            if downloader.download_aweme(aweme, referer=f"{DOMAIN}video/{aweme_id}"):
                ok += 1
        print(f"\n[完成] 链接作品：成功下载 {ok}/{len(ids)} 个")


def main():
    print("=" * 50)
    print("抖音作品下载器（单文件 · 终端交互）")
    print("=" * 50)
    cffi_requests = _ensure_curl_cffi()
    cookie = prompt_cookie()
    api = DouyinAPI(cookie, cffi_requests)
    downloader = Downloader(cffi_requests, api.headers)

    while True:
        print("\n" + "-" * 40)
        print("请选择功能：")
        print("  [1] 批量下载抖音账号作品")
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
