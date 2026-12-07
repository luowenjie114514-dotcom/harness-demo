@echo off
chcp 65001 >nul
cd /d "%~dp0"

rem 填 key 用这个，别手工编辑 key.txt。
rem 记事本会把文件存成 UTF-16，中文输入法还会把 = 打成全角，都可能读不出 key。
set "PY=%~dp0runtime\python\python.exe"
if not exist "%PY%" set "PY=python"
"%PY%" -u chat.py --set-key
echo.
pause
