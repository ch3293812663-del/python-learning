@echo off
title Python 学习工具
echo ================================
echo   Python 语法学习网页工具
echo ================================
echo.
echo 正在检查依赖...
pip install -r requirements.txt -q
echo.
echo 启动服务器...
echo 请在浏览器中打开: http://127.0.0.1:5000
echo 按 Ctrl+C 停止服务器
echo ================================
python app.py
pause
