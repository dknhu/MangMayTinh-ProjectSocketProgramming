@echo off
setlocal
cd /d "%~dp0"
python -X utf8 build_report.py %*
exit /b %errorlevel%
