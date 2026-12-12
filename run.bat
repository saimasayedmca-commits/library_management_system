@echo off
setlocal enabledelayedexpansion
cd /d "%~dp0"

title Library Management System - Launcher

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

:: ---------------------------------------------------------------------------
:: Direct CLI argument mode: run.bat [web|desktop|test|setup]
:: ---------------------------------------------------------------------------
if /i "%~1"=="web" goto run_web
if /i "%~1"=="desktop" goto run_desktop
if /i "%~1"=="test" goto run_tests
if /i "%~1"=="setup" goto run_setup

:: ---------------------------------------------------------------------------
:: Interactive menu when double-clicked
:: ---------------------------------------------------------------------------
:menu
cls
echo ============================================================
echo   Library Management System (LibraryPro v2.0.0)
echo ============================================================
echo   Using Python: %PYTHON_EXE%
echo.
echo   [1] Launch Web App        (Flask - http://localhost:5000)
echo   [2] Launch Desktop App    (CustomTkinter GUI)
echo   [3] Run Automated Tests   (unittest suite)
echo   [4] Setup / Reset MySQL   (database\library.sql)
echo   [5] Exit
echo ============================================================
set "CHOICE="
set /p "CHOICE=Select an option [1-5] (default 1): "
if defined CHOICE set "CHOICE=%CHOICE: =%"
if "%CHOICE%"=="" set "CHOICE=1"

if "%CHOICE%"=="1" goto run_web
if "%CHOICE%"=="2" goto run_desktop
if "%CHOICE%"=="3" goto run_tests
if "%CHOICE%"=="4" goto run_setup
if "%CHOICE%"=="5" exit /b 0

echo Invalid selection "%CHOICE%".
timeout /t 2 >nul
goto menu

:run_web
echo.
echo Starting Web Application on http://localhost:5000 ...
echo Press Ctrl+C to stop the server.
echo.
if not defined LMS_ENV set "LMS_ENV=development"
start "" http://localhost:5000 >nul 2>&1
"%PYTHON_EXE%" %PYTHON_ARGS% wsgi.py
if errorlevel 1 (
    echo.
    echo [ERROR] Web server exited with an error.
    echo Make sure dependencies are installed: pip install -r requirements.txt
    pause
)
exit /b %errorlevel%

:run_desktop
echo.
echo Starting Desktop Application (CustomTkinter)...
echo.
"%PYTHON_EXE%" %PYTHON_ARGS% main.py
if errorlevel 1 (
    echo.
    echo [ERROR] Desktop application exited with an error.
    echo Make sure desktop dependencies are installed: pip install -r requirements-desktop.txt
    pause
)
exit /b %errorlevel%

:run_tests
echo.
echo Running Automated Test Suite...
echo.
"%PYTHON_EXE%" %PYTHON_ARGS% -m unittest discover -s tests -v
echo.
pause
exit /b %errorlevel%

:run_setup
echo.
echo Running Database Setup Script...
echo.
"%PYTHON_EXE%" %PYTHON_ARGS% setup_database.py
echo.
pause
exit /b %errorlevel%
