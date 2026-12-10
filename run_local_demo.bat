@echo off
setlocal
cd /d "%~dp0"
chcp 65001 >nul
start "LAN Chat - Alice" cmd /k python -X utf8 lanchat.py --name Alice --port 5001 --local %*
start "LAN Chat - Bob" cmd /k python -X utf8 lanchat.py --name Bob --port 5002 --local %*
start "LAN Chat - Charlie" cmd /k python -X utf8 lanchat.py --name Charlie --port 5003 --local %*
