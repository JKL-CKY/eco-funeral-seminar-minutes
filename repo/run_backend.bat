@echo off
echo ========================================
echo 生态葬法推广研讨会纪要系统 - 后端启动
echo ========================================
echo.

cd /d "%~dp0backend"

echo 正在启动后端服务...
echo 服务地址: http://localhost:8000
echo API文档: http://localhost:8000/docs
echo.

python main.py

pause
