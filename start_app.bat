@echo off
title Ultimate Local AI Vocal Remover
echo ==============================================================
echo       Ultimate Local AI Vocal Remover - Starting...
echo ==============================================================
echo.

set WORKSPACE_DIR=%~dp0
set BACKEND_DIR=%WORKSPACE_DIR%backend
set FFMPEG_DIR=%BACKEND_DIR%\bin\ffmpeg
set NODE_DIR=%BACKEND_DIR%\bin\node

:: Configure PATH for local ffmpeg and node if they exist
set LOCAL_PATHS=
if exist "%FFMPEG_DIR%" (
    set LOCAL_PATHS=%FFMPEG_DIR%
)
if exist "%NODE_DIR%" (
    if defined LOCAL_PATHS (
        set LOCAL_PATHS=%LOCAL_PATHS%;%NODE_DIR%
    ) else (
        set LOCAL_PATHS=%NODE_DIR%
    )
)

if defined LOCAL_PATHS (
    set PATH=%LOCAL_PATHS%;%PATH%
)

:: Run the FastAPI backend server
if not exist "%BACKEND_DIR%\venv\Scripts\python.exe" (
    echo [ERROR] Virtual environment not found. Please run install.bat first!
    echo.
    pause
    exit /b 1
)

echo Starting Backend Server on http://localhost:8000 ...
"%BACKEND_DIR%\venv\Scripts\python.exe" "%BACKEND_DIR%\run_backend.py"
if %errorlevel% neq 0 (
    echo.
    echo [ERROR] Application stopped unexpectedly.
    echo.
    pause
)
