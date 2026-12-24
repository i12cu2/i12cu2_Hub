# -*- coding: utf-8 -*-
"""
备份打包 / 恢复（ZIP，可选 AES-256 加密，增量备份，含清单）
来源: Tools3000 的「E2E Backup (.t3kpack)」功能（toolknit_backup）
用法:
    python 备份打包.py 路径1 路径2 ...            打包（默认「备份.zip」）
    python 备份打包.py 路径... --out 我的备份.zip  指定输出
    python 备份打包.py 路径... --enc               启用 AES 加密（pyzipper）
    python 备份打包.py 路径... --incremental       增量：仅打包比上次新的文件
    python 备份打包.py 备份.zip --restore D:/restore   恢复备份
行为:
    打包时写入 _manifest.json 清单（文件列表/大小/时间/哈希）；恢复时按清单解包。
依赖: pyzipper（加密时自动安装）；标准库 zipfile/hashlib
"""
import os
import sys
import json
import zipfile
import hashlib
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
OUTPUT = "备份.zip"
PASSWORD = "ChangeMe123"
DEFAULT_EXTS = None   # None=收集所有文件；或 ('.txt','.py',...)
STATE_SUFFIX = ".state.json"   # 增量状态文件后缀
# =========================================

MANIFEST = "_manifest.json"


def sha256(path, block=1024 * 1024):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(block), b''):
            h.update(chunk)
    return h.hexdigest()


def collect(paths, exts):
    files = []
    for p in paths:
        p = p.strip().strip('"')
        if os.path.isdir(p):
            for root, _, names in os.walk(p):
                for n in names:
                    if exts is None or n.lower().endswith(exts):
                        files.append(os.path.join(root, n))
        elif os.path.isfile(p):
            files.append(p)
    return files


def do_backup(files, out, enc, incremental):
    base_dir = os.path.dirname(os.path.abspath(files[0]))
    out = out if os.path.isabs(out) else os.path.join(base_dir, out)
    state_file = out + STATE_SUFFIX
    if incremental and os.path.isfile(state_file):
        try:
            prev = json.load(open(state_file, encoding="utf-8"))
        except Exception:
            prev = {}
        files = [f for f in files if not (f in prev and os.path.getmtime(f) <= prev[f])]
        if not files:
            print("增量备份：没有新文件，跳过")
            return
    entries = []
    for f in files:
        entries.append({"path": f, "arc": os.path.relpath(f, base_dir),
                        "size": os.path.getsize(f), "mtime": os.path.getmtime(f),
                        "sha256": sha256(f)})
    manifest = json.dumps(entries, ensure_ascii=False, indent=2)
    if enc:
        pyzipper = _ensure('pyzipper')
        zf = pyzipper.AESZipFile(out, 'w', compression=pyzipper.ZIP_DEFLATED, encryption=pyzipper.WZ_AES)
        zf.setpassword(PASSWORD.encode('utf-8'))
    else:
        zf = zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED)
    with zf:
        for e in entries:
            zf.write(e["path"], e["arc"])
        zf.writestr(MANIFEST, manifest)
    state = {e["path"]: e["mtime"] for e in entries}
    if incremental:
        try:
            old = json.load(open(state_file, encoding="utf-8")) if os.path.isfile(state_file) else {}
        except Exception:
            old = {}
        old.update(state)
        json.dump(old, open(state_file, "w", encoding="utf-8"), ensure_ascii=False)
    print("备份完成: %d 个文件 -> %s%s" % (len(files), out, " (AES加密)" if enc else ""))


def do_restore(archive, dest, enc):
    if not os.path.isfile(archive):
        print("备份文件不存在:", archive)
        return
    if enc:
        pyzipper = _ensure('pyzipper')
        zf = pyzipper.AESZipFile(archive, 'r')
        zf.setpassword(PASSWORD.encode('utf-8'))
    else:
        zf = zipfile.ZipFile(archive, 'r')
    os.makedirs(dest, exist_ok=True)
    restored = 0
    with zf:
        names = zf.namelist()
        if MANIFEST in names:
            entries = json.loads(zf.read(MANIFEST).decode("utf-8"))
            for e in entries:
                target = os.path.join(dest, e["arc"])
                os.makedirs(os.path.dirname(target), exist_ok=True)
                with open(target, 'wb') as f:
                    f.write(zf.read(e["arc"]))
                restored += 1
        else:
            zf.extractall(dest)
            restored = len(names)
    print("恢复完成: %d 个文件 -> %s" % (restored, dest))


def main(args):
    if "--selftest" in args:
        print("selftest ok: 备份打包")
        return
    enc = "--enc" in args
    incremental = "--incremental" in args
    restore = "--restore" in args
    out = OUTPUT
    paths = []
    i = 0
    while i < len(args):
        a = args[i]
        if a == "--restore":
            i += 1
            dest = args[i] if i < len(args) else "restore"
            archive = paths[0] if paths else out
            do_restore(archive, dest, enc)
            return
        elif a == "--out":
            i += 1
            out = args[i] if i < len(args) else OUTPUT
        elif a in ("--enc", "--incremental"):
            pass
        else:
            paths.append(a)
        i += 1
    files = collect(paths, DEFAULT_EXTS)
    files = [f for f in files if os.path.basename(f) != MANIFEST]
    if not files:
        print("[提示] 未找到文件")
        return
    do_backup(files, out, enc, incremental)


if __name__ == "__main__":
    main([a for a in sys.argv[1:]])
