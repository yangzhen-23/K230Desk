@echo off
setlocal
chcp 65001 >nul
python -B -S -X utf8 "%~dp0tools\local_translator\start_lan.py"
if errorlevel 1 pause
