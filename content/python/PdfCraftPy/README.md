# PdfCraftPy · PDF 操作脚本集

从 [pdfcraft](https://github.com/storytold/pdfcraft)（纯 Rust 编写的开源 PDF 阅读/编辑器）的**工具目录 `catalog.rs`（19～24 个工具组、150+ 工具项）**中提取功能，用 Python 重新实现。**每个操作一个独立脚本，彼此解耦**。

> 派生思路参考 pdfcraft（MIT / Apache-2.0 双许可，© 2026 ArtCraft Team and contributors）。pdfcraft 用 Rust 自研整个 PDF 引擎；本目录用 Python 生态（pypdf / PyMuPDF / reportlab / python-docx / openpyxl / python-pptx）实现等价**功能**，非逐行转译。

## 用法

拖放即用（与 FileePy 一致）：

```
1) 拖放一个或多个 PDF/文件/文件夹到脚本图标上
2) 命令行: python 合并PDF.py 路径1 路径2 ...
3) 双击运行: 用脚本内 CONFIG 配置区的 DEFAULT_PATHS
```

每个脚本顶部有 **`CONFIG 配置区`**（密码/页码/关键词/DPI/水印文字/坐标等，带合理默认值），按需修改，无需改主体。依赖缺失自动 `pip install`；OCR 需系统安装 **Tesseract**。

## 分类与脚本

按现有 6 个功能目录组织：

**页面整理/**：合并、拆分、提取页面、旋转、删除、插入空白页、裁切、复制、反转、设置页框、替换页面、添加页码、页面标签

**文本导出/**：提取文本、转 Markdown/Word/HTML、转图片、转 Excel、转 PPT、转 RTF、导出所有图片、导出 HTML、字数统计

**安全加密/**：加密、解密、权限设置、移除隐藏信息、安全属性、移除安全

**编辑涂黑/**：涂黑脱敏、加水印、去水印、设置背景、转图片版、添加文字/图片/链接/附件、Bates 编号、高亮/下划线/删除线关键词、便签注释、展平批注

**OCR/**：图片PDF转文字PDF、PDF图片OCR、扫描增强

**信息优化/**：查看信息、压缩、去重、对比、表单字段列表、清空表单、扁平化表单、导出表单数据、空间审计、保存 PDF/A、无障碍检查

## 未实现的功能（GUI 专属 / 需特殊引擎，README 说明原因）

pdfcraft 的部分工具本质是**图形界面交互**，没有界面无法用拖放脚本等价实现，故有意跳过：

- **批注绘制类**：Draw freehand / Rectangle / Oval / Arrow / Cloud（需在画布上鼠标绘制，脚本无法指定任意坐标图形）；关键词驱动的高亮/下划线/删除线/便签已实现
- **测量类**：Distance / Perimeter / Area / Drawing scale / Snapping / Geospatial location（需交互取点）
- **表单作者类**：添加 Checkbox/Radio/Drop-down/List/Button/Image/Date/Signature 字段（需在页面上摆放，pypdf 无等价简易 API）
- **证书与签名**：Encrypt with certificate / Digitally sign / Timestamp / Certify / Validate signatures（需 PKCS#12 证书与签名基础设施）
- **JavaScript / AI / 索引 / 无障碍修复面板**：Console、Document JavaScripts、AI 摘要/翻译、嵌入索引管理、Tags 面板、阅读顺序修复等（需 GUI 或外部服务）
- **印前类**：Output preview / Preflight / Convert colours / Printer marks / Fix hairlines（需专业印前引擎）
- **动作向导 / 文档对比 GUI / 页面过渡动画**：需复杂交互状态

这些不是遗漏，而是"无界面/无可靠 Python 实现"的刻意取舍；其余可通过文件批处理完成的功能均已覆盖。
