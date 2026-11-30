@echo off
chcp 65001 >nul
"%~dp0python\python.exe" -X utf8 "%~dp0install_bundle.py" %*
if errorlevel 1 (
  echo.
  echo 安装未完成，请查看上方提示。
)
pause
