# 快手作品下载器（单文件）

仿照抖音下载器做的快手下载工具，单个 `.py` 文件，终端交互。

## 功能

- **[1] 批量下载快手账号作品** —— 输入快手主页链接下载该账号作品 ✅ 已可用（Playwright 方案，见下）
- **[2] 批量下载链接作品** —— 粘贴快手分享口令 / 作品链接，批量下载 ✅ 已可用

视频下载为无水印原画质，图片集下载全部图片。不下载封面、不下载音乐。

## 运行

```
python 快手下载器.py
```

## 配置（文件最顶部）

```python
DOWNLOAD_ROOT = r"D:\视频素材\Volume"          # 下载根路径
COOOKIE_FILE = r"D:\视频素材\Volume\cookie_kuaishou.txt"  # 快手 Cookie 文件
```

> 快手 Cookie 使用独立的 `cookie_kuaishou.txt`（与抖音的 `cookie_douyin.txt` 分开，互不影响）。需要是**快手**的 Cookie，含 `did`、`kpf`、`kpn`、`passToken` 等字段。

## Cookie 获取

1. Edge 打开 `https://www.kuaishou.com` 并登录
2. `F12` → `网络` → 刷新 → 点任意 kuaishou 请求 → `标头` → 复制 `Cookie` 整行
3. 粘贴到 `cookie_kuaishou.txt`

## 命名与归档（仿抖音下载器）

- 作者文件夹：`UID{账号ID}_{昵称}_发布作品`
  - 以账号 ID 为准，昵称变更也复用最早创建的目录
- 文件名：`{YYYY-MM-DD HH.MM.SS}-{视频|图片}-{作者}-{描述}`
  - 描述按 `beautify_string` 截断（中文算 2 宽度、英文算 1，超 64 取「前1/4...后1/4」）
- 重名跳过（三重判断）：
  1. `downloaded_ids.txt` 有作品 ID → 跳过
  2. 精确文件名已存在 → 跳过
  3. 前缀匹配（`时间-类型-作者-`）已存在 → 跳过
- 图片集：全部存在整体跳过；部分存在只补缺失的

## 交互

```
请选择功能：
  [1] 批量下载快手账号作品
  [2] 批量下载链接作品
  [0] 退出
```

[2] 支持：完整作品链接、分享口令（含 `v.kuaishou.com/xxx`、`kuaishou.com/f/xxx` 短链，自动联网展开）、作品ID。

## 实现说明

### 账号作品（[1]）—— Playwright 浏览器方案

快手账号作品接口 `/rest/v/profile/feed` 强制签名验证（返回 `result:50 签名验证失败`），用登录 Cookie 也无法通过；KS-Downloader 原版也已把该功能注释掉。

**解决方案**：用 Playwright 驱动浏览器（优先系统 Edge，回退内置 chromium）打开快手账号主页，**拦截页面自己发出的带签名（`__NS_hxfalcon`）的 feed 请求响应**，拿到作品列表后再走下载器。这样无需自己实现签名算法，由快手页面自己的 JS 生成签名。

### 链接作品（[2]）—— 网页 HTML 解析

作品详情走网页 HTML 解析：抓取 `short-video/{id}` 页面，解析 `window.__APOLLO_STATE__` 里的 `VisionVideoDetailPhoto` 节点，绕开 API 签名。

## 依赖

- **curl_cffi**：快手接口需要浏览器指纹，缺失时程序自动 pip 安装
- **playwright**（仅账号作品功能需要）：缺失时自动 pip 安装；需要系统有 Edge 或安装 playwright 浏览器
- 其余均为 Python 标准库

## 技术来源

接口与下载逻辑参考 KS-Downloader (https://github.com/JoeanAmier/KS-Downloader, GPL-3.0)。
仅供个人学习研究，请遵守平台条款与相关法律法规。
