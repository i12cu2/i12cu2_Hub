# Sinyalee 归档工具使用说明

本目录存放李新野博客归档（`../SinyaleeBlogs/`）的爬取、规范化、校验脚本。
所有脚本均为 Python 3（依赖 `requests`、`beautifulsoup4`），路径相对本脚本位置自动推导，
**无需修改任何路径常量**，可直接双击或在命令行运行。

---

## 一、目录与文件规范

**单一项目结构**：全部文章只存放在 `SinyaleeBlogs/` 一处，按年份分文件夹；
分类信息写在文件名与文件头的「分类:」字段里，不再另存分类副本。
（旧结构中的「分类归档/」多副本与 14 个历史分类列表页已合并/清理。）

```
李新野/
├─ SinyaleeBlogs/                     文章正文（唯一文章目录）
│  ├─ 2006/ ... 2026/                 按年份分文件夹
│  │  └─ 2026.11.18为什么H1B和EB签证不会被改正 (杂谈集).txt
├─ 时间线.md                           全部文章的时间线索引
├─ 更新至YYYY.MM.DD/                   某次重爬的产物
│  ├─ manifest.json                    全部文章元数据
│  └─ 爬取报告.txt                      抓取统计
├─ SinyaleeSpider/                     本目录：脚本与说明
└─ pdf/                                相关文档
```

### 文章文件名格式

```
<年>.<月>.<日><标题> (<分类1, 分类2>).txt
```

- 月、日**必须补零**：如 `2026.01.05…`，不是 `2026.1.5…`
- 多分类用 `, ` 分隔，整体放在括号里
- Windows 非法字符 `\ / : * ? " < > |` 替换为 `_`
- 示例：
  - `2026.11.18为什么H1B和EB签证不会被改正 (杂谈集).txt`
  - `2008.03.08[USACO解题报告]Sorting a Three-Valued Sequence (sort3) (作品展示, 逆水行舟).txt`

### 文章文件内容格式

```
标题: 为什么H1B和EB签证不会被改正
链接: https://sinyalee.com/blog/?p=1383
分类: 杂谈集
日期: 2026年11月18日
==================================================
（正文）
```

- 四个字段行必须在分隔线之前
- 分隔线只允许一条；正文**不得**重复文件头
- 正文为一整段纯文本（段落之间以空格连接，沿用旧归档习惯）

---

## 二、脚本清单

| 脚本 | 作用 | 是否需要网络 |
|---|---|---|
| `sinyalee_crawler.py` | 从 sinyalee.com 抓取全部文章，写入年份目录、时间线、manifest | 需要 |
| `sinyalee_normalize.py` | 规范化已有文件（改名、移动、补日期行、重建索引） | 不需要 |
| `sinyalee_verify.py` | 校验归档是否符合规范，输出错误报告 | 不需要 |

### 推荐执行顺序

```powershell
# 1) 抓取（会产生/覆盖文章文件、时间线、manifest）
python sinyalee_crawler.py

# 2) 规范化（幂等，重复运行不会产生额外改动）
python sinyalee_normalize.py --dry-run     # 先看会改哪些
python sinyalee_normalize.py               # 确认后执行

# 3) 校验（0 错误即通过，退出码 0）
python sinyalee_verify.py
```

---

## 三、各脚本用法

### 1. `sinyalee_crawler.py` — 全量爬虫

```powershell
python sinyalee_crawler.py              # 全量重爬
python sinyalee_crawler.py --dry-run    # 只解析归档页列表，不抓正文、不写文件
```

行为说明：

- 从归档页 `https://sinyalee.com/blog/?page_id=183` 解析全部文章的标题/链接/年份/分类
- 逐篇抓取正文（0.25 秒间隔、失败重试 3 次）
- 按 `<年>/<年>.<月>.<日><标题> (<分类>).txt` 写入 `SinyaleeBlogs/`（单一文章目录）
- 重建 `manifest.json`、`爬取报告.txt`、`时间线.md`（分类信息写入文件名与文件头，不另存副本）
- 文章 ID（`?p=`）已存在时复用其文件名规则；路径变化时会删除同 ID 的旧文件
- 配置项位于文件顶部：`ARCHIVE_ROOT`、`SNAPSHOT_DIR`、`DELAY` 等

结束时会打印成功/失败篇数；有失败时退出码为 2。

### 2. `sinyalee_normalize.py` — 规范化与重命名

```powershell
python sinyalee_normalize.py                       # 规范化文章 + 重建索引
python sinyalee_normalize.py --dry-run             # 预览改动，不写文件
python sinyalee_normalize.py --index-only          # 不动文章，只重建时间线/manifest
python sinyalee_normalize.py --no-index            # 只规范化文章，不重建索引
python sinyalee_normalize.py --snapshot-dir 更新至2026.11.18
```

它做的事：

1. 扫描 `SinyaleeBlogs/` 下所有带 `?p=` 链接的 txt
2. 日期与分类优先取自 `manifest.json`，缺失时读取文件头的 `日期:`/`分类:`
3. 计算规范路径与文件名，必要时**移动/改名**并重写文件头（补 `日期:` 行、去重复头）
4. 重建 `时间线.md` 与 `manifest.json`
   （若发现旧的 `分类归档/` 目录会给出提示，但不再生成分类副本）

不会处理：无 `标题/链接` 头的文件、无法确定日期的文件（会打印告警）。

### 3. `sinyalee_verify.py` — 归档校验

```powershell
python sinyalee_verify.py
python sinyalee_verify.py --quiet        # 只输出汇总与错误
python sinyalee_verify.py --snapshot-dir 更新至2026.11.18
```

检查项：

1. 目录与文件名：年份目录正确、月日补零、无非法字符、文件名日期与文件头日期一致
2. 文件头：`标题/链接/分类/日期` 四字段齐全，分隔线恰好一条，无重复拼接
3. 唯一性：同一 `?p=` 文章不重复，路径不重复
4. manifest：`path` 指向真实文件，`filename/date/categories` 与磁盘一致，`total` 正确
5. 时间线：每条链接存在、覆盖全部文章、年份计数合计正确
6. 若存在旧的 `分类归档/` 目录会给出提示（非错误），可手动删除

输出示例：

```
文章总数: 284
年份分布: 2006:10, 2007:57, 2008:95, 2009:51, 2020:4, 2024:9, 2025:23, 2026:35
分类分布: 心情日记:96, 杂谈集:94, ...
错误: 0   警告: 0
结论: 通过
```

退出码：`0` 通过；`1` 存在错误（便于批处理判断）。

---

## 四、`manifest.json` 字段

```json
{
  "source": "https://sinyalee.com/blog/?page_id=183",
  "crawled_at": "2026-12-17T20:46:09",
  "total": 284,
  "new_count": 58,
  "name_scheme": "SinyaleeBlogs/<年>/<年>.<月>.<日><标题> (<分类1, 分类2>).txt",
  "notes": "……",
  "failures": [],
  "posts": [
    {
      "post_id": "1383",
      "title": "为什么H1B和EB签证不会被改正",
      "url": "https://sinyalee.com/blog/?p=1383",
      "categories": ["杂谈集"],
      "filename": "2026.11.18为什么H1B和EB签证不会被改正 (杂谈集).txt",
      "path": "SinyaleeBlogs/2026/2026.11.18为什么H1B和EB签证不会被改正 (杂谈集).txt",
      "year": "2026",
      "date": "2026.11.18",
      "date_iso": "2026-11-18T00:30:08+08:00",
      "date_display": "2026年11月18日",
      "is_new": true,
      "body_chars": 2230,
      "img_count": 0,
      "link_count": 1
    }
  ]
}
```

- `path` 相对归档根目录，可直接拼接打开
- `is_new` 表示相对上次归档为新增文章（首次全量时为 true）
- `body_chars` 为正文纯文本字符数，可用于发现空正文

---

## 五、常见问题

**Q: 新建一次重爬，快照目录名怎么定？**
复制或在脚本顶部把 `SNAPSHOT_DIR` 改成 `更新至YYYY.MM.DD`，然后运行 `sinyalee_crawler.py`。
`normalize` 与 `verify` 通过 `--snapshot-dir` 指定同一个目录即可。

**Q: 想只补新增文章，不想重写已有文件？**
`crawler` 会按文章 ID 复用规则；若要保留旧内容、只处理格式，用
`sinyalee_normalize.py`（幂等，不改正文）。

**Q: 时间线里的链接为什么带 `<>`？**
文件名含空格，Markdown 需要 `<路径>` 包裹才能正确解析；`verify` 会检查该格式。

**Q: 正文为空的文章？**
例如图片文章（纯图片无文字），`body_chars` 为 0，属正常，不算错误。

**Q: 早期的 `分类： xxx.txt` 和「分类归档/」去哪了？**
在合并为单一项目结构时已清理：那 14 个 `?cat=` 历史分类列表页已删除，
「分类归档/」的多余副本也已并入年份目录并去重。分类信息现在保存在
文件名与文件头的「分类:」字段里；如需按分类浏览，可用文件管理器搜索或
按文件名中的分类标签筛选。

---

## 六、依赖安装

```powershell
python -m pip install requests beautifulsoup4
```

Windows 下建议加 `-X utf8` 运行，避免控制台中文乱码：

```powershell
python -X utf8 sinyalee_verify.py
```
