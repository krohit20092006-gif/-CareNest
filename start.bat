@echo off
cd /d "%~dp0"
if not exist .venv (
  echo First run detected - running setup...
  call setup.bat
  exit /b
)
call .venv\Scripts\activate.bat
python manage.py migrate
python manage.py seed_demo
start "CareNest Reminder Scheduler" cmd /k "cd /d %~dp0 && call .venv\Scripts\activate.bat && python manage.py run_scheduler"
start "" http://127.0.0.1:8000/
python manage.py runserver 8000
