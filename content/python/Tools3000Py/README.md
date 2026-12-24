# Tools3000Py · Tools3000 功能 Python 重写

参考 [Tools3000](https://github.com/yuan278501381/Tools3000)（GPL-3.0）的 **28 项功能 / 6 大领域**，用 Python 重写为独立脚本。

> ⚠️ Tools3000 原本是纯原生 C++20/Rust 的 Windows 桌面套件。Python 版本用 **tkinter（GUI）+ ctypes（Win32 API）+ pynput/keyboard（全局钩子）+ Pillow** 尽力还原。能做到真功能的都做成了真功能；少数需实时合成/系统注入的用近似方案，并注明边界。

## 用法（同 FileePy / PdfCraftPy 风格）

- **文件处理类**：拖放文件/文件夹到脚本图标，或 `python 脚本.py 路径1 路径2 ...`
- **工具类**：`python 脚本.py [参数...]`，无参数用脚本顶部 CONFIG 配置区
- **GUI 类**：直接运行打开窗口（桌面钉图、钉图分组、按键 OSD、窗口切换、放大镜、快速跳转面板等）
- 依赖缺失时自动 `pip install`；外部工具（ffmpeg / tesseract）需自行安装

## 目录与脚本（28 个 / 6 领域 + 增强版）

### 搜索与预览（6）— Search & Preview
| 脚本 | 实现 | 说明 |
|---|---|---|
| 全盘文件搜索.py | ✅ | Everything 式查询语法：`name:` `ext:` `size:>10M` `path:` 组合 |
| 文档全文搜索.py | ✅ | PDF/Word/Excel/PPT/代码/文本全文搜索，带行号与上下文片段报告 |
| 启动器.py | ✅ | `app:`/`cmd:`/`web:`/网址/路径，内置 37 项系统命令 + 搜索引擎 |
| 文件对话框跳转.py | ✅ GUI | 收藏目录持久化 JSON + 过滤搜索，双击打开/右键复制路径 |
| 快速预览.py | ✅ | 按类型预览：图片尺寸/文本/PDF/Zip/字体/Office 内容片段 |
| MCP服务器.py | ✅ | 标准 MCP 协议（initialize/tools-list/tools-call），屏蔽 .ssh/.env 敏感路径 |

### 截图与 OCR（7）— Capture & OCR
| 脚本 | 实现 | 说明 |
|---|---|---|
| 精确截图.py | ✅ GUI | 全屏遮罩鼠标框选区域截图，支持延迟/自定义文件名 |
| 图片标注.py | ✅ | 矩形/箭头/椭圆/文字/马赛克多种标注（可配置） |
| 滚动长截图.py | ✅ | 自动检测重叠像素并无缝拼接（纵向/横向） |
| 桌面钉图.py | ✅ GUI | 置顶钉图：拖动/边角缩放/滚轮/GIF 动图/透明度/双击关闭 |
| 钉图分组.py | ✅ GUI | 按颜色分组、grid/row/col 布局平铺、收藏持久化 |
| OCR识别.py | ✅ | Tesseract 多语言 OCR（图片/PDF），`--table` 导出表格 CSV |
| 翻译.py | ✅ | 多引擎（OpenAI/Ollama/DeepL）+ 术语表 + 翻译历史 |

### 录屏与演示（4）— Studio & Presenter
| 脚本 | 实现 | 说明 |
|---|---|---|
| 屏幕录制.py | ✅ | gdigrab 录屏 MP4/GIF/WebP，支持区域录制/倒计时 |
| 自动缩放录屏.py | ✅ | **真·弹簧跟随鼠标缩放**：逐帧裁剪跟随+ffmpeg 编码输出 MP4 |
| 演示缩放.py | ✅ GUI | 放大镜窗口 + 全屏聚光灯（`--spotlight` 透明色键挖洞透出桌面） |
| 按键显示.py | ✅ GUI | OSD 悬浮窗：组合键显示、空闲清空、落盘日志 |

### 手势与输入（5）— Gestures & Input
| 脚本 | 实现 | 说明 |
|---|---|---|
| 鼠标手势.py | ✅ | **右键拖拽 8 方向手势**：热键/命令/网址/程序动作，停顿取消 |
| 手势脚本.py | ✅ | Python 宏脚本运行器 + 2 个示例宏（搜索剪贴板/新建便签） |
| 剪贴板历史.py | ✅ GUI | **常驻监听** + 持久化（文本/图片）、去重、GUI 浏览回贴、暂停/清空 |
| 文本扩展宏.py | ✅ | 缩写触发 + 15 种动态宏（date/uuid/clipboard/weekday…） |
| 键盘重映射.py | ✅ | 键位拦截替换（keyboard 钩子），Ctrl+Alt+Q 退出 |

### 窗口管理（3）— Window Suite
| 脚本 | 实现 | 说明 |
|---|---|---|
| 窗口分屏.py | ✅ | 贴边/最大化/自动宫格/自定义 CxR 布局/Win 热键（ctypes Win32） |
| 工作区快照.py | ✅ | 保存/恢复窗口布局快照（标题匹配），多快照管理 |
| 窗口切换.py | ✅ GUI | 搜索过滤 + 1-9 快捷切换 + 双击聚焦（ctypes） |

### 查看与系统（3）— Viewer & System
| 脚本 | 实现 | 说明 |
|---|---|---|
| 图片查看器.py | ✅ GUI | **真·看图器**：缩放/平移/切换/旋转/全屏/幻灯片/适应窗口 |
| 文件占用检测.py | ✅ | psutil 扫描句柄找占用进程，`--kill` 可强制解锁 |
| 备份打包.py | ✅ | ZIP/AES-256 加密 + 增量备份 + 清单 + `--restore` 恢复 |

## 增强版（`增强版/` 子目录）

在**现有库之外**，另提供可自动 `pip install` 更强依赖的增强版，用于提升保真度：

| 增强版脚本 | 额外依赖 | 相比标准版 |
|---|---|---|
| 演示缩放_增强版.py | mss | 用 mss 高速截屏，放大镜更流畅（标准版用 Pillow ImageGrab） |
| 窗口分屏_增强版.py | pywin32 | 用 win32gui 更稳健地操作窗口 |
| 窗口切换_增强版.py | pywin32 | 用 win32gui 枚举/聚焦窗口 |

> 其余工具用现有库（tkinter/ctypes/Pillow/pynput/keyboard）已是最佳实现，无需增强版。

## 统计

- **28 个主脚本**：全部为**可用实现**（GUI 或命令行），无纯占位
- **3 个增强版**：需额外库时自动安装
- 全部 `compileall` 通过；**31 个脚本 selftest 全 PASS**，关键功能测试 8/8 通过（含录屏真实编码、备份→恢复闭环）
- 打磨内容：Everything 式查询语法、MCP 标准协议、自动跟随缩放录屏、常驻剪贴板历史、图片查看器 GUI、工作区保存恢复、备份恢复等

## 依赖

- 主脚本：tkinter / ctypes / Pillow / pynput / keyboard（均已就绪）
- 增强版：mss / pywin32（自动安装）
- 外部工具：ffmpeg（录屏）、tesseract（OCR）
- AI 类：环境变量 `OPENAI_API_KEY`（可选 `OPENAI_BASE_URL` / `OPENAI_MODEL`）

## 边界说明

Tools3000 的极致体验（NTFS MFT 毫秒级搜索、全局低层 Hook、DWM 实时缩略图、全屏实时合成、原生 OSD 零开销）依赖 C++/Rust + Win32 深度集成，Python 无法完全达到同等性能/原生度。本重写聚焦"能真正用起来"：
- **真功能**：文件/文本/图片处理、钉图、按键 OSD、右键 8 向手势、键位重映射、窗口平铺/切换、放大镜+聚光灯、自动跟随缩放录屏、常驻剪贴板历史、看图器、工作区保存恢复、备份恢复
- **近似功能**：系统对话框按键注入（用跳转面板替代）、NTFS 毫秒级 MFT 索引（用递归遍历替代）——这两项受限于 Python 无法做系统底层 Hook/内核读取
