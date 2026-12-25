@echo off
chcp 65001 >nul
cd /d "%~dp0"
title 会议室预约系统
python -c "import fastapi, uvicorn" >nul 2>&1
if errorlevel 1 (
    echo 正在安装依赖，请稍候...
    python -m pip install -r requirements.txt
)
python main.py
echo.
echo 服务已停止，按任意键关闭窗口。
pause >nul
