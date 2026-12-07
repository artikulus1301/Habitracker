#!/usr/bin/env bash
# Скрипт сборки для хостингов (Render, Railway, Heroku и т.п.)
set -o errexit

pip install -r requirements.txt
python manage.py collectstatic --no-input
python manage.py migrate
