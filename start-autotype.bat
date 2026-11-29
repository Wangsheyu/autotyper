@echo off
chcp 65001 >nul
setlocal enabledelayedexpansion
cd /d "%~dp0"
title 自动打字机

rem ---- 根据 --hotkey 参数决定标题里显示的快捷键
set "LABEL=Ctrl+Alt+Shift+N"
echo %* | findstr /i /c:"ctrl-alt-n" >nul && set "LABEL=Ctrl+Alt+N"

echo ================================================================
echo  自动打字机 v1.6（Windows）
echo  用法：复制文本 =^> 点进输入框 =^> 按 !LABEL!
echo  Ctrl+C 退出 ^| 输入中按 Esc 中止 ^| 相同内容只输入一次
echo ================================================================
echo.

if not exist "autotype.py" (
    echo [错误] 找不到 autotype.py，请把本文件放在脚本同一个文件夹里。
    pause
    exit /b 1
)

rem ---- 找 Python：优先 python，其次 py 启动器
set "PY="
where python >nul 2>nul && set "PY=python"
if not defined PY (
    where py >nul 2>nul && set "PY=py"
)
if not defined PY (
    echo [错误] 没有找到 Python。
    echo        请先安装 Python 3.10 或更新版本：https://www.python.org/downloads/
    echo        安装时记得勾选 "Add python.exe to PATH"。
    pause
    exit /b 1
)

"%PY%" autotype.py %*

rem 出错时停一下，避免窗口一闪而过看不到提示
if errorlevel 1 (
    echo.
    echo [脚本已退出，错误码 %errorlevel%]
    pause
)
endlocal
