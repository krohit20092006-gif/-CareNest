@echo off
title CareNest Setup
cd /d "%~dp0"
echo ============================================
echo   CareNest - Family care, organized.
echo   One-click setup
echo ============================================
python --version >nul 2>&1
if errorlevel 1 (
  echo Python is not installed. Install Python 3.12 from https://www.python.org/downloads/
  echo IMPORTANT: tick "Add Python to PATH" in the installer, then run setup.bat again.
  pause & exit /b 1
)
if not exist .env copy .env.example .env >nul
if not exist .venv python -m venv .venv
call .venv\Scripts\activate.bat
python -m pip install --upgrade pip
pip install -r requirements.txt
if errorlevel 1 ( echo Install failed. Check your internet connection. & pause & exit /b 1 )
python manage.py migrate
python manage.py seed_demo
echo.
echo Starting the reminder scheduler in a new window...
start "CareNest Reminder Scheduler" cmd /k "cd /d %~dp0 && call .venv\Scripts\activate.bat && python manage.py run_scheduler"
echo Opening the website: http://127.0.0.1:8000/
start "" http://127.0.0.1:8000/
python manage.py runserver 8000
pause
