@echo off
echo =======================================
echo 翻转气缸晃动量监测系统 - 一键启动脚本
echo =======================================

cd /d "%~dp0"
if not exist "venv\Scripts\activate.bat" (
    echo 正在安装配置环境...请耐心等待...
    python -m venv venv
    call venv\Scripts\activate.bat
    pip install -r requirements.txt
    echo 环境配置完成！
) else (
    call venv\Scripts\activate.bat
)

echo 启动后台系统，请勿关闭此黑色窗口...
echo 系统将在浏览器中打开！默认账号 admin 密码 admin123
start http://127.0.0.1:5001
python app.py
pause
