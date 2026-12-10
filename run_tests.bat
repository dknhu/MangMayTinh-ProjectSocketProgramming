@echo off
setlocal
cd /d "%~dp0"
chcp 65001 >nul
python -X utf8 -m unittest discover -s tests -v
if errorlevel 1 (
    echo FAIL - test suite
    exit /b 1
)
echo PASS - test suite
exit /b 0
