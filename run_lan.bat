@echo off
setlocal
cd /d "%~dp0"
chcp 65001 >nul
set "chat_name="
set "chat_port=5000"
set "chat_broadcast=255.255.255.255"
set /p "chat_name=Username: "
set /p "chat_port=TCP port [5000]: "
set /p "chat_broadcast=Broadcast address [255.255.255.255]: "
python -X utf8 lanchat.py --name "%chat_name%" --port "%chat_port%" --broadcast "%chat_broadcast%"
exit /b %errorlevel%
