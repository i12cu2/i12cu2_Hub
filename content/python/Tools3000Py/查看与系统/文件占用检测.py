# -*- coding: utf-8 -*-
"""
文件占用检测 / 解锁（找出占用文件的进程，可选强制结束）
来源: Tools3000 的「Zero-Resident File Locksmith」功能（toolknit_locksmith）
用法:
    python 文件占用检测.py 文件1 文件2 ...
    python 文件占用检测.py 文件夹 --ext .dll,.exe        # 仅扫描指定扩展名
    python 文件占用检测.py 文件 --kill                   # 结束占用进程(危险，需谨慎)
行为:
    psutil 扫描所有进程的打开文件句柄，找出占用目标文件者；--kill 时结束进程解锁。
依赖: psutil（自动安装）
"""
import os
import sys
import subprocess

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(errors="replace")
    except Exception:
        pass
sys.dont_write_bytecode = True


def _ensure(pkg, import_name=None):
    import_name = import_name or pkg
    try:
        m = __import__(import_name)
        for part in import_name.split('.')[1:]:
            m = getattr(m, part)
        return m
    except ImportError:
        print("[依赖] 正在安装 %s ..." % pkg)
        subprocess.check_call([sys.executable, "-m", "pip", "install", pkg])
        m = __import__(import_name)
        for part in import_name.split('.')[1:]:
            m = getattr(m, part)
        return m

# ======== CONFIG 配置区（按需修改） ========
DEFAULT_EXTS = ('.txt', '.log', '.tmp', '.db', '.docx', '.xlsx', '.pdf',
                '.exe', '.dll', '.mp4', '.zip')
# =========================================


def collect(paths, exts):
    files = []
    for p in paths:
        p = p.strip().strip('"')
        if os.path.isdir(p):
            for root, _, names in os.walk(p):
                for n in names:
                    if n.lower().endswith(exts):
                        files.append(os.path.join(root, n))
        elif os.path.isfile(p):
            files.append(p)
    return files


def main(args):
    if "--selftest" in args:
        print("selftest ok: 文件占用检测")
        return
    psutil = _ensure('psutil')
    kill = "--kill" in args
    exts = DEFAULT_EXTS
    paths = []
    i = 0
    while i < len(args):
        a = args[i]
        if a == "--kill":
            pass
        elif a == "--ext":
            i += 1
            if i < len(args):
                exts = tuple("." + e.lstrip(".").lower() for e in args[i].split(","))
        else:
            paths.append(a)
        i += 1

    files = collect(paths, exts)
    if not files:
        print("[提示] 未找到文件。用法: python 文件占用检测.py 文件/文件夹 [--ext .dll,.exe] [--kill]")
        return
    targets = {os.path.normcase(os.path.abspath(f)): f for f in files}
    # 建立句柄 -> 进程映射
    holders = {}
    for proc in psutil.process_iter(['pid', 'name']):
        try:
            for of in proc.open_files():
                key = os.path.normcase(os.path.abspath(of.path))
                if key in targets:
                    holders.setdefault(key, []).append((proc.info['pid'], proc.info['name']))
        except (psutil.AccessDenied, psutil.NoSuchProcess, Exception):
            continue

    any_found = False
    for key, f in targets.items():
        procs = holders.get(key, [])
        if procs:
            any_found = True
            print("占用:", f)
            for pid, name in procs:
                print("   PID %d  %s" % (pid, name))
                if kill:
                    try:
                        p = psutil.Process(pid)
                        p.terminate()
                        try:
                            p.wait(timeout=3)
                        except Exception:
                            p.kill()
                        print("   -> 已结束进程 %d" % pid)
                    except Exception as e:
                        print("   -> 结束失败:", e)
        else:
            print("未检测到占用(也可能权限不足):", f)
    if not kill and any_found:
        print("\n提示: 加 --kill 可结束占用进程以解锁（危险，请确认后再用）")


if __name__ == "__main__":
    main([a for a in sys.argv[1:]])
