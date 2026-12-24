@echo off
chcp 936 >nul
title 抖音批量下载（读取 mine 账号列表）

set "PY=D:\视频素材\Volume\抖音下载器.py"
set "MINE=D:\视频素材\Volume\mine"
set "VOLUME=D:\视频素材\Volume"
set "PSIN=C:\Users\Admin\AppData\Local\Temp\douyin_batch_input.txt"

echo ==================================================
echo  抖音批量下载 - 自动调度
echo ==================================================
echo.

if not exist "%PY%" (
    echo 错误：找不到 抖音下载器.py：%PY%
    pause
    exit /b 1
)
if not exist "%MINE%" (
    echo 错误：找不到 mine 账号列表：%MINE%
    pause
    exit /b 1
)

REM 用 PowerShell 读取 mine 每行，生成输入序列：1(账号模式) - 链接 - 0(全部页数)，最后 0 退出
powershell -NoProfile -Command "$lines = Get-Content -LiteralPath '%MINE%' -Encoding UTF8; $out = New-Object System.Collections.Generic.List[string]; foreach ($l in $lines) { $t = $l.Trim(); if ($t) { $out.Add('1'); $out.Add($t); $out.Add('0') } }; $out.Add('0'); [System.IO.File]::WriteAllLines('%PSIN%', $out.ToArray(), (New-Object System.Text.UTF8Encoding($false)))"

echo 账号列表（来自 mine）：
type "%MINE%"
echo.
echo 开始批量下载，请稍候...
echo.

type "%PSIN%" | python "%PY%"

del "%PSIN%" >nul 2>&1

echo.
echo ==================================================
echo  下载完成，正在打开下载目录...
echo ==================================================
explorer "%VOLUME%"

echo.
pause

REM ============================================================================
REM 说明：读取 mine 每行账号主页链接，逐个以账号模式(1)下载全部作品(0)，
REM       全部完成后输入 0 退出程序，最后打开 Volume 目录。
REM 路径配置：PY=下载器, MINE=账号列表, VOLUME=下载根目录
REM 注意：本文件为 GBK 编码（cmd 按系统 ANSI 读取 bat，中文路径需 GBK）。
REM ============================================================================
