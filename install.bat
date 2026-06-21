@echo off
title Ultimate Local AI Vocal Remover Installer
echo ==============================================================
echo       Ultimate Local AI Vocal Remover - Installer
echo ==============================================================
echo.

:: Check if Python is installed
python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo [ERROR] Python 3.10 is not installed or not added to your system PATH.
    echo Please install Python 3.10 (64-bit) from python.org and try again.
    echo Make sure to check the box "Add Python to PATH" during installation.
    echo.
    pause
    exit /b 1
)

:: Run the python installer script
python "%~dp0install.py"
if %errorlevel% neq 0 (
    echo.
    echo [ERROR] Installation failed. Please check the logs above for errors.
    echo.
    pause
    exit /b 1
)

echo.
echo ==============================================================
echo Installation finished! You can now launch the app using start_app.bat.
echo ==============================================================
echo.
pause
