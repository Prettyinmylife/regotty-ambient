@echo off
rem Ambient Atolye'yi acar: http://localhost:8765
cd /d "%~dp0"
if not exist .venv (echo Once kur.bat calistir. & pause & exit /b 1)
call .venv\Scripts\activate.bat
python -m ambient arayuz %*
