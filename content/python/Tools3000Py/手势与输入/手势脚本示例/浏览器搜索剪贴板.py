# -*- coding: utf-8 -*-
"""示例宏：读取剪贴板文本，用默认浏览器搜索。"""
import os
import sys
import webbrowser
from urllib.parse import quote

sys.dont_write_bytecode = True


def main():
    text = ""
    try:
        import pyperclip
        text = pyperclip.paste() or ""
    except Exception:
        pass
    if not text.strip():
        print("剪贴板为空")
        return
    url = "https://www.bing.com/search?q=" + quote(text.strip())
    webbrowser.open(url)
    print("已搜索:", text.strip()[:50])


if __name__ == "__main__":
    main()
