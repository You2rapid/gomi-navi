@echo off
rem ごみ出しカレンダーの管理アプリ（状況一覧）を開く。ダブルクリックで動く。
rem この黒い画面を閉じると、管理アプリのボタンは使えなくなる（見るだけはできる）。
chcp 65001 >nul
cd /d "%~dp0"
echo 管理アプリを開いています… ブラウザに http://127.0.0.1:8766/ が開きます。
echo 終わるときは、この画面を閉じるか Ctrl+C を押してください。
echo.
python gomiappV3.1\tools\admin.py
if errorlevel 1 (
  echo.
  echo うまく開けませんでした。上の文を、Claude に見せてください。
  echo すでに管理アプリが開いているときは、ブラウザで http://127.0.0.1:8766/ を開いてください。
)
pause
