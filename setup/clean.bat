@echo off
setlocal
cd /d "%~dp0.."
for %%P in (frontend\dist backend\build backend\dist-engine src-tauri\target src-tauri\gen native\target) do if exist %%P rmdir /s /q %%P
for /d /r backend %%D in (__pycache__) do if exist "%%D" rmdir /s /q "%%D"
del /q src-tauri\binaries\formencoder-engine-* 2>nul
if exist src-tauri\binaries\formencoder-engine-files rmdir /s /q src-tauri\binaries\formencoder-engine-files
if /i "%~1"=="--all" (
  if exist frontend\node_modules rmdir /s /q frontend\node_modules
  if exist backend\venv rmdir /s /q backend\venv
)
echo [formencoder] clean
