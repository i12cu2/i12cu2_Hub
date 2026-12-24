# FileePy单转 · 单一格式转换脚本集（279 个）

本目录是 [../FileePy/](../FileePy/) 的**单转版本**：把每个"多源格式"脚本拆成**一个格式对 = 一个独立脚本**。

## 目录结构：按源格式分文件夹

每个脚本放在**以源格式命名的文件夹**中，与 `源转目标.py` 的命名前缀一致：

```
FileePy单转/
├── html/       html转md.py, html转txt.py
├── json/       json转csv.py, json转xml.py, json转yaml.py
├── png/        png转jpg.py, png转pdf.py, png转webp.py ...
├── txt/        txt转docx.py, txt转epub.py, txt转pdf.py
├── pdf/        pdf转png.py, pdf转txt.py
└── ... 共 85 个源格式文件夹
```

找脚本时直接进源格式文件夹即可，例如所有 `html转xxx` 都在 `html/` 下。

## 为什么有两个版本

- **../FileePy/**（61 个多源脚本）：一个脚本处理多种源格式，文件少、复用高，按**目标类别**分目录
- **本目录**（279 个单转脚本）：一个脚本只做一种转换，按**源格式**分文件夹，贴合"Filee 有 N 种转换就对应 N 个脚本"的直觉

两套脚本**行为、风格、依赖处理方式完全一致**（递归收集、同名同目录输出、已存在跳过、依赖自动安装），都彼此解耦、不 import 任何自定义模块。

## 用法

```
1) 拖放文件/文件夹到脚本图标上
2) 命令行: python html转md.py 路径1 路径2
3) 双击: 在脚本内 DEFAULT_PATHS 填默认路径
```

## 数量

共 279 个单转脚本，按 85 种源格式分文件夹。派生自 Filee（MIT，© 2026 Myeonggu Kim (KnifeLemon) and Filee contributors）。
