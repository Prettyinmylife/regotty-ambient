@echo off
rem regotty-ambient kurulumu (Windows): sanal ortam, paketler, enstruman kayitlari (~2 GB)
cd /d "%~dp0"
where python >nul 2>nul || (echo Python bulunamadi. https://www.python.org/downloads/ adresinden Python 3.10+ kur ^(Add to PATH isaretli^). & pause & exit /b 1)
if not exist .venv python -m venv .venv
call .venv\Scripts\activate.bat
python -m pip install --upgrade pip
python -m pip install -r requirements.txt || (echo Paketler kurulamadi. & pause & exit /b 1)
where ffmpeg >nul 2>nul || echo UYARI: ffmpeg yok. MP3 ve yayin paketi icin kur: winget install Gyan.FFmpeg
python -m ambient kutuphane
python -m ambient durum
echo.
echo Kurulum bitti. Baslatmak icin baslat.bat
pause
