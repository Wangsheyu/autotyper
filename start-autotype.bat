@echo off
setlocal
cd /d "%~dp0"
title autotyper

echo ================================================================
echo  autotyper v1.6.1 - Windows launcher
echo  copy text  -^>  click the input box  -^>  press Ctrl+Alt+Shift+N
echo  Ctrl+C quits  ^|  Esc aborts typing
echo ================================================================
echo.

if not exist "autotype.py" (
    echo [ERROR] autotype.py not found. Keep this file in the same folder.
    pause
    exit /b 1
)

rem Probe by actually running Python. "where python" also matches the
rem Microsoft Store stub (WindowsApps\python.exe), which is not a working
rem interpreter, so a real "-c import sys" test is the only reliable check.
set "PY="
python -c "import sys" >nul 2>nul && set "PY=python"
if not defined PY py -c "import sys" >nul 2>nul && set "PY=py"
if not defined PY (
    echo [ERROR] Python not found or not working.
    echo         Install Python 3.9+ from https://www.python.org/downloads/
    echo         and tick "Add python.exe to PATH" in the installer.
    echo.
    echo         Python installed but still not found? Add these to PATH
    echo         ^(adjust the version number^), then reopen the terminal:
    echo           %USERPROFILE%\AppData\Local\Programs\Python\Python312
    echo           %USERPROFILE%\AppData\Local\Programs\Python\Python312\Scripts
    echo         Or call it with a full path:
    echo           "%USERPROFILE%\AppData\Local\Programs\Python\Python312\python.exe" autotype.py
    pause
    exit /b 1
)

"%PY%" autotype.py %*

if errorlevel 1 (
    echo.
    echo [autotyper exited with code %errorlevel%]
    pause
)
endlocal
