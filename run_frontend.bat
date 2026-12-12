@echo off
setlocal enabledelayedexpansion
cd /d "%~dp0"

title Library Management System - Frontend Only Launcher

:: ---------------------------------------------------------------------------
:: Locate Python (venv -> py launcher -> PATH -> %LOCALAPPDATA%\Programs\Python)
:: ---------------------------------------------------------------------------
set "PYTHON_EXE="
set "PYTHON_ARGS="

if exist "venv\Scripts\python.exe" (
    set "PYTHON_EXE=venv\Scripts\python.exe"
)

if not defined PYTHON_EXE (
    where py >nul 2>&1
    if !errorlevel! equ 0 (
        py -3 -c "import sys" >nul 2>&1
        if !errorlevel! equ 0 (
            set "PYTHON_EXE=py"
            set "PYTHON_ARGS=-3"
        )
    )
)

if not defined PYTHON_EXE (
    for /f "delims=" %%I in ('where python 2^>nul') do (
        echo "%%I" | findstr /i "WindowsApps" >nul
        if errorlevel 1 (
            if not defined PYTHON_EXE set "PYTHON_EXE=%%I"
        )
    )
)

if not defined PYTHON_EXE (
    for /d %%D in ("%LOCALAPPDATA%\Programs\Python\Python*") do (
        if exist "%%D\python.exe" set "PYTHON_EXE=%%D\python.exe"
    )
)

if not defined PYTHON_EXE (
    echo [ERROR] Python 3.10+ was not found.
    echo Please install Python or create a venv in "%~dp0venv".
    pause
    exit /b 1
)

if /i "%~1"=="web" goto run_web
if /i "%~1"=="desktop" goto run_desktop

:menu
cls
echo ============================================================
echo   LibraryPro - Frontend Only Mode (No MySQL Required)
echo ============================================================
echo   Sample Login:  admin / Admin@123
echo.
echo   [1] Web Frontend      (Browser - http://localhost:5000)
echo   [2] Desktop Frontend  (CustomTkinter Window)
echo   [3] Exit
echo ============================================================
set "CHOICE="
set /p "CHOICE=Select frontend [1-3] (default 1): "
if defined CHOICE set "CHOICE=%CHOICE: =%"
if "%CHOICE%"=="" set "CHOICE=1"

if "%CHOICE%"=="1" goto run_web
if "%CHOICE%"=="2" goto run_desktop
if "%CHOICE%"=="3" exit /b 0

echo Invalid selection "%CHOICE%".
timeout /t 2 >nul
goto menu

:run_web
echo.
echo Starting Web Frontend (Demo Mode) on http://localhost:5000 ...
echo Login: admin / Admin@123
echo Press Ctrl+C to stop the server.
echo.
start "" http://localhost:5000 >nul 2>&1
"%PYTHON_EXE%" %PYTHON_ARGS% frontend_demo.py web
if errorlevel 1 (
    echo.
    echo [ERROR] Web frontend failed to start.
    pause
)
exit /b %errorlevel%

:run_desktop
echo.
echo Starting Desktop Frontend (Demo Mode)...
echo Login: admin / Admin@123
echo.
"%PYTHON_EXE%" %PYTHON_ARGS% frontend_demo.py desktop
if errorlevel 1 (
    echo.
    echo [ERROR] Desktop frontend failed to start.
    pause
)
exit /b %errorlevel%
