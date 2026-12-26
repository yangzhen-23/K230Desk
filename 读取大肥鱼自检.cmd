@echo off
cd /d "%~dp0"
python -B tools\install_ocean.py --check
pause
