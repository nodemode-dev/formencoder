@echo off
setlocal
cd /d "%~dp0"
if not exist venv\Scripts\activate.bat ( echo [formencoder] engine venv missing, run formencoder.bat install & exit /b 1 )
call venv\Scripts\activate.bat
if not defined FORMENCODER_PORT set "FORMENCODER_PORT=8270"
if not defined FORMENCODER_WINDOW_CLAIM for /f "delims=" %%i in ('python -c "import secrets; print(secrets.token_hex(24))"') do set "FORMENCODER_WINDOW_CLAIM=%%i"
echo [formencoder] open the window: http://localhost:5270/#claim=%FORMENCODER_WINDOW_CLAIM% (the link works once per engine start; keep it to yourself)
uvicorn app.main:app --reload --reload-dir app --host 127.0.0.1 --port %FORMENCODER_PORT%
