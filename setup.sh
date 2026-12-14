#!/usr/bin/env bash
# Mac / Linux setup
cd "$(dirname "$0")"
[ -f .env ] || cp .env.example .env
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python manage.py migrate && python manage.py seed_demo
python manage.py run_scheduler & 
python manage.py runserver 8000
