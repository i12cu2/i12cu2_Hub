# -*- coding: utf-8 -*-
"""
PDF -> 设置权限密码与打印/复制限制（pypdf）
用法:
    1) 拖放一个或多个 PDF/文件夹到本脚本图标上
    2) 命令行: python PDF权限设置.py 路径1 路径2 ...
    3) 双击运行: 使用下方 CONFIG 配置区的 DEFAULT_PATHS
依赖: pypdf（自动安装）
"""
import os
import sys
import subprocess

def _ensure(pkg, import_name=None):
    import_name = import_name or pkg
    try:
        m = __import__(import_name)
        for part in import_name.split('.')[1:]:
            m = getattr(m, part)
        return m
    except ImportError:
        print("[依赖] 正在安装 %s ..." % pkg)
        try:
            subprocess.check_call([sys.executable, "-m", "pip", "install", pkg])
            m = __import__(import_name)
            for part in import_name.split('.')[1:]:
                m = getattr(m, part)
            return m
        except Exception as e:
            print("[依赖] 安装 %s 失败: %s" % (pkg, e))
            sys.exit(1)

_pypdf = _ensure("pypdf")
PdfReader = _pypdf.PdfReader
PdfWriter = _pypdf.PdfWriter


# ============ CONFIG 配置区（按需修改） ============
OWNER_PASSWORD = 'owner'   # 权限(所有者)密码
USER_PASSWORD = ''          # 打开密码，空表示可直接打开
ALLOW_PRINT = True
ALLOW_COPY = False
DEFAULT_PATHS = [r""]   # 双击运行时在此填写默认路径
# =================================================

SRC_EXTS = ('.pdf',)


def collect(paths, exts=None):
    exts = exts or SRC_EXTS
    files = []
    for p in paths:
        p = p.strip().strip('"')
        if os.path.isdir(p):
            for root, _, names in os.walk(p):
                for n in names:
                    if n.lower().endswith(exts):
                        files.append(os.path.join(root, n))
        elif os.path.isfile(p) and p.lower().endswith(exts):
            files.append(p)
    return files


def main(paths):
    files = [f for f in collect(paths) if not f.endswith('_权限.pdf')]
    if not files:
        print("[提示] 未找到 PDF 文件"); return
    for src in files:
        reader = PdfReader(src); writer = PdfWriter()
        for page in reader.pages: writer.add_page(page)
        # pypdf 6+ 用 UserAccessPermissions 设置权限
        try:
            from pypdf.constants import UserAccessPermissions as UAP
            perms = UAP.PRINT if ALLOW_PRINT else UAP.R2
            if ALLOW_COPY: perms |= UAP.EXTRACT
            writer.encrypt(user_password=USER_PASSWORD, owner_password=OWNER_PASSWORD,
                           permissions_flag=perms, algorithm='AES-256')
        except Exception:
            writer.encrypt(user_password=USER_PASSWORD, owner_password=OWNER_PASSWORD,
                           algorithm='AES-256')
        out = os.path.splitext(src)[0] + '_权限.pdf'
        with open(out, 'wb') as fh: writer.write(fh)
        print("权限设置完成: " + os.path.basename(out))

if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a.strip()]
    main(args if args else [p for p in DEFAULT_PATHS if p.strip()])
