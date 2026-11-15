#!/usr/bin/env bash
# regotty-ambient kurulumu (macOS / Linux): sanal ortam, paketler, enstruman kayitlari (~2 GB)
set -e
cd "$(dirname "$0")"
command -v python3 >/dev/null || { echo "python3 bulunamadi (3.10+ gerekli)"; exit 1; }
[ -d .venv ] || python3 -m venv .venv
. .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
command -v ffmpeg >/dev/null || echo "UYARI: ffmpeg yok. MP3 ve yayin paketi icin: brew install ffmpeg  /  sudo apt install ffmpeg"
python -m ambient kutuphane
python -m ambient durum
echo "Kurulum bitti. Baslatmak icin: ./baslat.sh"
