# -*- coding: utf-8 -*-
"""示例宏：在桌面新建一个以日期命名的文本文件，并写入剪贴板内容。"""
import os
import sys
from datetime import datetime

sys.dont_write_bytecode = True


def main():
    text = ""
    try:
        import pyperclip
        text = pyperclip.paste() or ""
    except Exception:
        pass
    desktop = os.path.join(os.path.expanduser("~"), "Desktop")
    fn = os.path.join(desktop, "便签_%s.txt" % datetime.now().strftime("%Y%m%d_%H%M%S"))
    with open(fn, "w", encoding="utf-8") as f:
        f.write(text)
    print("已创建:", fn)


if __name__ == "__main__":
    main()
