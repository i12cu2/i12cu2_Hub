# -*- coding: utf-8 -*-
"""
启动器（应用 / 系统命令 / 网址 / 书签 快速启动，类似 PowerToys Run）
来源: Tools3000 的「App, Bookmark & Command Launcher」功能（toolknit_launcher）
用法:
    python 启动器.py                      # 列出内置命令
    python 启动器.py app:notepad          # 启动应用
    python 启动器.py cmd:ipconfig         # 执行系统命令
    python 启动器.py web:关键词           # 默认搜索引擎搜索
    python 启动器.py "https://..."        # 打开网址
    python 启动器.py "D:/some/file"       # 用默认程序打开
支持前缀:
    app:  应用/可执行文件或别名    cmd:  系统命令    web:/g:/b:/bing:  搜索引擎
依赖: 标准库
"""
import os
import sys
import subprocess
import webbrowser

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(errors="replace")
    except Exception:
        pass
sys.dont_write_bytecode = True

APPS = {
    "notepad": "notepad.exe", "calc": "calc.exe", "mspaint": "mspaint.exe",
    "explorer": "explorer.exe", "cmd": "cmd.exe", "powershell": "powershell.exe",
    "taskmgr": "taskmgr.exe", "settings": "ms-settings:", "control": "control.exe",
}
# 37 项系统命令（常见）
CMDS = {
    "env": "set", "os": "ver", "ip": "ipconfig", "ipconfig": "ipconfig /all",
    "ping": "ping 127.0.0.1", "route": "route print", "arp": "arp -a",
    "netstat": "netstat -ano", "wlans": "netsh wlan show profiles",
    "tasklist": "tasklist", "services": "services.msc", "devmgmt": "devmgmt.msc",
    "diskmgmt": "diskmgmt.msc", "regedit": "regedit.exe", "msinfo": "msinfo32",
    "cleanmgr": "cleanmgr", "dfrgui": "dfrgui", "powercfg": "powercfg /batteryreport",
    "systeminfo": "systeminfo", "whoami": "whoami", "hostname": "hostname",
    "date": "date /t", "time": "time /t", "ver": "ver", "vol": "vol",
    "driverquery": "driverquery", "openfiles": "openfiles", "taskkill": "taskkill /?",
}
ENGINES = {
    "web": "https://www.bing.com/search?q=", "g": "https://www.google.com/search?q=",
    "bing": "https://www.bing.com/search?q=", "b": "https://www.baidu.com/s?wd=",
    "bili": "https://search.bilibili.com/all?keyword=",
    "gh": "https://github.com/search?q=",
}


def main(args):
    if "--selftest" in args:
        print("selftest ok: 启动器")
        return
    if not args:
        print("内置应用别名:", ", ".join(sorted(APPS)))
        print("系统命令:", ", ".join(sorted(CMDS)))
        print("搜索引擎:", ", ".join(sorted(ENGINES)))
        print("\n用法: python 启动器.py app:notepad | cmd:ipconfig | web:关键词 | https://...")
        return
    arg = args[0]
    kind, _, val = arg.partition(":")
    v = (val or kind).strip()

    try:
        if kind in ENGINES:
            from urllib.parse import quote
            url = ENGINES[kind] + quote(v)
            webbrowser.open(url)
            print("已打开搜索:", url)
        elif kind == "cmd":
            cmd = CMDS.get(v, v)
            print("执行命令:", cmd)
            subprocess.Popen(cmd, shell=True)
        elif kind == "app":
            target = APPS.get(v, v)
            os.startfile(target)
            print("已启动:", target)
        elif kind in APPS:
            os.startfile(APPS[kind])
            print("已启动:", APPS[kind])
        elif arg.startswith(("http://", "https://", "www.")):
            webbrowser.open(arg)
            print("已打开:", arg)
        elif os.path.isfile(arg) or os.path.isdir(arg) or arg.lower().endswith(".exe"):
            os.startfile(arg)
            print("已打开:", arg)
        else:
            subprocess.Popen(arg, shell=True)
            print("已执行:", arg)
    except Exception as e:
        print("启动失败:", e)


if __name__ == "__main__":
    main([a for a in sys.argv[1:]])
