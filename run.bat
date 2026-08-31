@echo off
set PYTHONIOENCODING=utf-8
set PYTHONUTF8=1
venv\Scripts\python.exe -Xutf8 manage.py runserver
