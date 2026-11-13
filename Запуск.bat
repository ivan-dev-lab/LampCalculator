@echo off
setlocal
cd /d "%~dp0"
where py >nul 2>&1
if not errorlevel 1 (
    py -3.12 -c "import tkinter" >nul 2>&1
    if not errorlevel 1 (
        py -3.12 main.py
        if errorlevel 1 pause
        exit /b
    )
    py -3 -c "import tkinter" >nul 2>&1
    if not errorlevel 1 (
        py -3 main.py
        if errorlevel 1 pause
        exit /b
    )
)
where python >nul 2>&1
if not errorlevel 1 (
    python main.py
    if errorlevel 1 pause
    exit /b
)
echo Python 3.12 with Tkinter not found. Install Python from python.org.
pause
exit /b 1
