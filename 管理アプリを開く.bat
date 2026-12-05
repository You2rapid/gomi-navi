@echo off
rem Gomi calendar admin app. Double-click to open.
rem Keep this file ASCII only: Japanese lines break in cmd. Japanese messages are printed by admin.py --bat.
chcp 65001 >nul
cd /d "%~dp0"
python gomiappV3.1\tools\admin.py --bat
pause >nul
