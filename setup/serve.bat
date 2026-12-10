@echo off
setlocal
cd /d "%~dp0.."
if not exist frontend\dist\index.html call setup\build_frontend.bat
call backend\venv\Scripts\activate.bat
set "FORMENCODER_DIST=%cd%\frontend\dist"
cd backend
if not defined FORMENCODER_PORT set "FORMENCODER_PORT=8270"
echo [formencoder] serving http://127.0.0.1:%FORMENCODER_PORT%
if not defined FORMENCODER_WINDOW_CLAIM for /f "delims=" %%i in ('python -c "import secrets; print(secrets.token_hex(24))"') do set "FORMENCODER_WINDOW_CLAIM=%%i"
echo [formencoder] open the window: http://127.0.0.1:%FORMENCODER_PORT%/#claim=%FORMENCODER_WINDOW_CLAIM% (the link works once per engine start; keep it to yourself)
uvicorn app.main:app --host 127.0.0.1 --port %FORMENCODER_PORT%
