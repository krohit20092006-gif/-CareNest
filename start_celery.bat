@echo off
REM OPTIONAL: Celery + Redis instead of the built-in scheduler. Needs Redis running (see README).
cd /d "%~dp0"
call .venv\Scripts\activate.bat
start "Celery Worker" cmd /k "cd /d %~dp0 && call .venv\Scripts\activate.bat && celery -A config worker -l info --pool=solo"
start "Celery Beat" cmd /k "cd /d %~dp0 && call .venv\Scripts\activate.bat && celery -A config beat -l info"
