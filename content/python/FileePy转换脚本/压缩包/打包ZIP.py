# -*- coding: utf-8 -*-
"""
多个文件/文件夹 -> 打包成一个 ZIP（标准库 zipfile）
用法:
    1) 拖放任意文件或文件夹到本脚本图标上
    2) 命令行: python 打包ZIP.py 路径1 路径2 ...
    3) 双击运行: 使用下方 DEFAULT_PATHS 兜底路径

行为: 把拖入的所有项目打包为一个 打包.zip, 输出到第一个项目的所在目录;
       文件夹按相对路径保留结构。若已有同名 ZIP 则跳过。
依赖: 无（标准库）
"""
import os
import sys
import zipfile

DEFAULT_PATHS = [r""]   # 双击运行时在此填写默认路径

def main(paths):
    paths = [p.strip().strip('"') for p in paths if p.strip()]
    paths = [p for p in paths if os.path.exists(p)]
    if not paths:
        print("[提示] 未找到可打包的文件或文件夹")
        return
    base = paths[0]
    out_dir = base if os.path.isdir(base) else os.path.dirname(base)
    dst = os.path.join(out_dir, '打包.zip')
    if os.path.exists(dst):
        print("跳过(已存在): " + dst)
        return
    try:
        with zipfile.ZipFile(dst, 'w', zipfile.ZIP_DEFLATED) as z:
            for item in paths:
                if os.path.isdir(item):
                    for root, _, names in os.walk(item):
                        for n in names:
                            fp = os.path.join(root, n)
                            z.write(fp, os.path.relpath(fp, os.path.dirname(item)))
                else:
                    z.write(item, os.path.basename(item))
        print("完成! 已打包 %d 个项目 -> %s" % (len(paths), dst))
    except Exception as e:
        print("打包失败: " + str(e))

if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a.strip()]
    main(args if args else [p for p in DEFAULT_PATHS if p.strip()])
