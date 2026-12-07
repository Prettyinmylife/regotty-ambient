"""The Ambient Atölye in a browser: the page from web/dist served from this machine, no login, nothing leaves it.
    python -m ambient arayuz [--port 8765] [--adres 127.0.0.1] [--tarayici-acma]
The page calls:
  GET  /api/ambient/isler            the last jobs and the running one's stage
  POST /api/ambient/baslat           {tarz, dakika, ton, doga, baslik, tohum} -> a new piece (one at a time: CPU work)
  POST /api/ambient/durdur/<id>      stop the running one
  GET  /api/ambient/teslimler        the finished pieces in the output folder (from their recipes)
  DELETE /api/ambient/teslim/<no>    a piece's wav, mp3 and recipe deleted
  POST /api/ambient/paket            {no, sanatciAdi} -> a release package (prepared, never sent)
  GET  /ambient-teslim/<file>        the pieces themselves (with byte ranges, so the player can seek)
Jobs are kept in .gecici/isler/isler.json; a job's stage is the last line of its log.
"""
import json
import mimetypes
import os
import re
import signal
import subprocess
import sys
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlparse

import ayarlar

WEB = ayarlar.KOK / "web" / "dist"
ISLER_DIR = ayarlar.GECICI / "isler"
ISLER_FILE = ISLER_DIR / "isler.json"
TARZLAR = ["piyano", "solo", "uyku", "uzay", "doga", "sinema", "kristal", "meditasyon", "lofi", "kayip", "ruya",
           "ruya_yavas", "uyku_ninni", "uyku_faz", "gece_arpi", "akan_piyano", "gurultu"]
TONLAR = ["otomatik", "C", "Db", "D", "Eb", "E", "F", "F#", "G", "Ab", "A", "Bb", "B"]
DOGALAR = ["varsayilan", "yok", "okyanus", "yagmur", "ruzgar", "beyaz", "pembe", "kahve", "fan"]
ASAMALAR = [(re.compile(r"=== bitti"), "Bitti", 6), (re.compile(r"^kontrol"), "Kontrol: AI izi ve kalite", 5),
            (re.compile(r"^master"), "Mastering", 4), (re.compile(r"^miks"), "Miks: efektler ve mekanlar", 3),
            (re.compile(r"^calma: (\S+)"), "Enstrümanlar çalınıyor", 2), (re.compile(r"^beste"), "Beste yazılıyor", 1)]
DOSYA = re.compile(r"^(\d+)\s*-\s*(.+)\.(wav|mp3|json)$", re.I)

_kilit = threading.Lock()
_surec = {}                                                                     # job id -> Popen (this server's own)


def _oku():
    try:
        return json.loads(ISLER_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []


ISLER = _oku()


def _kaydet():
    ISLER_DIR.mkdir(parents=True, exist_ok=True)
    ISLER_FILE.write_text(json.dumps(ISLER[-50:], ensure_ascii=False, indent=1), encoding="utf-8")


def _log_metni(j):
    try:
        return Path(j["log"]).read_text(encoding="utf-8", errors="replace").rstrip()
    except OSError:
        return ""


def _yerlestir():
    """a job with no live process of ours: its log decides (a server restart loses the process handle)"""
    degisti = False
    for j in ISLER:
        if j["durum"] != "calisiyor":
            continue
        p = _surec.get(j["id"])
        if p is not None and p.poll() is None:
            continue
        bitti = "=== bitti" in _log_metni(j)
        j["durum"] = "bitti" if bitti else ("hata" if p is None or p.returncode != 0 else "bitti")
        j["bitis"] = j.get("bitis") or int(time.time() * 1000)
        degisti = True
    if degisti:
        _kaydet()


def _asama(j):
    metin = _log_metni(j)
    satir = re.sub(r"^\[\d\d:\d\d:\d\d\]\s*", "", metin[metin.rfind("\n") + 1:]).strip()
    bolum = ""
    b = re.findall(r"=== bolum (\d+)/(\d+)", metin)
    if b and not re.search(r"master: -?\d", satir) and not re.match(r"^kontrol|=== bitti", satir):
        bolum = f"Bölüm {b[-1][0]}/{b[-1][1]} · "
    for rx, etiket, adim in ASAMALAR:
        m = rx.search(satir)
        if m:
            return bolum + (f"{etiket} ({m.group(1)})" if m.groups() and adim == 2 else etiket), adim, satir
    return bolum + "Başlıyor", 0, satir


def _gorunum(j):
    etiket, adim, satir = _asama(j)
    out = {k: v for k, v in j.items() if k not in ("log", "pid")}
    out.update({"asama": "Bitti" if j["durum"] == "bitti" else etiket, "adim": 6 if j["durum"] == "bitti" else adim,
                "satir": satir})
    if j["durum"] == "hata":
        out["hata"] = "\n".join(_log_metni(j).split("\n")[-6:])
    return out


def _teslimler():
    satirlar = {}
    klasor = ayarlar.CIKTI
    if not klasor.exists():
        return []
    for f in klasor.iterdir():
        m = DOSYA.match(f.name)
        if not m:
            continue
        no = int(m.group(1))
        r = satirlar.setdefault(no, {"no": no, "baslik": m.group(2), "tarih": 0})
        r["tarih"] = max(r["tarih"], int(f.stat().st_mtime * 1000))
        uz = m.group(3).lower()
        if uz == "json":
            try:
                t = json.loads(f.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            k = t.get("kontrol", {})
            r.update({"tarz": t.get("tarz_adi"), "ton": t.get("beste", {}).get("ton"), "bpm": t.get("beste", {}).get("bpm"),
                      "sure": t.get("olcum", {}).get("sure_sn"), "lufs": t.get("olcum", {}).get("lufs"),
                      "tohum": t.get("tohum"), "doga": t.get("doga"), "aiIzi": t.get("ai_izi_sonuc"),
                      "aiZ": k.get("ai_izi", {}).get("fourier_z"), "kalite": k.get("audiobox", {}).get("PQ"),
                      "keyif": k.get("audiobox", {}).get("CE"),
                      "yedek": sorted(a for a, v in t.get("eklentiler", {}).items() if v == "yedek")})
        else:
            r[uz] = f.name
    return sorted((r for r in satirlar.values() if r.get("wav") or r.get("mp3")), key=lambda r: -r["no"])


def _baslat(g):
    tarz = str(g.get("tarz", "piyano"))
    try:
        dakika = float(g.get("dakika", 5))
    except (TypeError, ValueError):
        dakika = -1
    ton, doga = str(g.get("ton", "otomatik")), str(g.get("doga", "varsayilan"))
    baslik = re.sub(r'[\\/:*?"<>|]', "", str(g.get("baslik", "") or "")).strip()[:60]
    tohum = g.get("tohum")
    if tarz not in TARZLAR:
        return 400, {"error": "Bilinmeyen tarz"}
    if not 1 <= dakika <= 60:
        return 400, {"error": "Süre 1-60 dakika olmalı"}
    if tarz == "gurultu" and dakika < 2:
        return 400, {"error": "Gürültü parçası en az 2 dakika olmalı (Spotify daha kısa gürültüyü ödemiyor)"}
    if tarz == "gurultu" and doga == "yok":
        return 400, {"error": "Gürültü parçası için bir tür seç (beyaz, pembe, kahverengi, fan, yağmur, okyanus, rüzgâr)"}
    if ton not in TONLAR or doga not in DOGALAR:
        return 400, {"error": "Geçersiz ton ya da doğa sesi"}
    if tohum not in (None, ""):
        try:
            tohum = int(tohum)
            assert tohum > 0
        except (TypeError, ValueError, AssertionError):
            return 400, {"error": "Tohum pozitif bir tam sayı olmalı"}
    else:
        tohum = None
    with _kilit:
        _yerlestir()
        calisan = next((j for j in ISLER if j["durum"] == "calisiyor"), None)
        if calisan:
            return 409, {"error": "Şu an bir ambient parça yapılıyor", "is": _gorunum(calisan)}
        ISLER_DIR.mkdir(parents=True, exist_ok=True)
        jid = format(int(time.time() * 1000), "x")
        log = ISLER_DIR / f"{jid}.log"
        arg = [sys.executable, "-m", "ambient", "uret", "--tarz", tarz, "--dakika", f"{dakika:g}", "--ton", ton,
               "--cikis", str(ayarlar.CIKTI)]
        if doga != "varsayilan":
            arg += ["--doga", doga]
        if baslik:
            arg += ["--baslik", baslik]
        if tohum is not None:
            arg += ["--tohum", str(tohum)]
        ek = {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP} if sys.platform == "win32" else {"start_new_session": True}
        cikis = open(log, "a", encoding="utf-8")
        p = subprocess.Popen(arg, cwd=str(ayarlar.KOK), stdout=cikis, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                             env={**os.environ, "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8"}, **ek)
        j = {"id": jid, "tarz": tarz, "dakika": dakika, "ton": ton, "doga": doga, "baslik": baslik, "durum": "calisiyor",
             "baslangic": int(time.time() * 1000), "pid": p.pid, "log": str(log)}
        _surec[jid] = p
        ISLER.append(j)
        _kaydet()

    def bekle():
        kod = p.wait()
        cikis.close()
        with _kilit:
            if j["durum"] == "calisiyor":
                j["durum"] = "bitti" if kod == 0 else "hata"
            j["bitis"] = int(time.time() * 1000)
            _kaydet()
    threading.Thread(target=bekle, daemon=True).start()
    return 200, {"is": _gorunum(j)}


def _durdur(jid):
    with _kilit:
        j = next((x for x in ISLER if x["id"] == jid), None)
        if not j or j["durum"] != "calisiyor":
            return 404, {"error": "Çalışan iş yok"}
        pid = j.get("pid")
        if pid:
            if sys.platform == "win32":
                subprocess.run(["taskkill", "/T", "/F", "/PID", str(pid)], capture_output=True)
            else:
                try:
                    os.killpg(pid, signal.SIGTERM)
                except OSError:
                    pass
        j["durum"] = "durduruldu"
        j["bitis"] = int(time.time() * 1000)
        _kaydet()
        return 200, {"is": _gorunum(j)}


def _sil(no):
    silinen = 0
    if ayarlar.CIKTI.exists():
        for f in ayarlar.CIKTI.iterdir():
            m = DOSYA.match(f.name)
            if m and int(m.group(1)) == no:
                f.unlink()
                silinen += 1
    return (200, {"silinen": silinen}) if silinen else (404, {"error": f"{no} numaralı parça yok"})


def _paket(g):
    try:
        no = int(g.get("no"))
    except (TypeError, ValueError):
        no = None
    ad = str(g.get("sanatciAdi", "") or "").strip()
    if no is None or not ad:
        return 400, {"error": "Numara ve yayın sanatçı adı gerekli"}
    p = subprocess.run([sys.executable, "-m", "ambient", "paket", "--no", str(no), "--sanatci-adi", ad], cwd=str(ayarlar.KOK),
                       capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300,
                       env={**os.environ, "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8"})
    mesaj = "\n".join(f"{p.stdout}{p.stderr}".strip().split("\n")[-4:])
    return (200, {"mesaj": mesaj}) if p.returncode == 0 else (422, {"error": mesaj or "Paket hazırlanamadı"})


class Isleyici(BaseHTTPRequestHandler):
    server_version = "AmbientAtolye/1.0"

    def log_message(self, *a):                                                  # quiet console
        pass

    def _json(self, kod, veri):
        b = json.dumps(veri, ensure_ascii=False).encode("utf-8")
        self.send_response(kod)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(b)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(b)

    def _govde(self):
        n = int(self.headers.get("Content-Length") or 0)
        try:
            return json.loads(self.rfile.read(n) or b"{}")
        except ValueError:
            return {}

    def _dosya(self, yol, indir=False):
        if not yol.is_file():
            self.send_error(404)
            return
        boyut = yol.stat().st_size
        tur = mimetypes.guess_type(yol.name)[0] or "application/octet-stream"
        aralik = re.match(r"bytes=(\d*)-(\d*)", self.headers.get("Range") or "")
        bas, son = 0, boyut - 1
        if aralik and (aralik.group(1) or aralik.group(2)):
            if aralik.group(1):
                bas = int(aralik.group(1))
                son = int(aralik.group(2)) if aralik.group(2) else boyut - 1
            else:
                bas = max(0, boyut - int(aralik.group(2)))
            son = min(son, boyut - 1)
            if bas > son:
                self.send_response(416)
                self.send_header("Content-Range", f"bytes */{boyut}")
                self.end_headers()
                return
            self.send_response(206)
            self.send_header("Content-Range", f"bytes {bas}-{son}/{boyut}")
        else:
            self.send_response(200)
        self.send_header("Content-Type", tur)
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(son - bas + 1))
        if indir:
            self.send_header("Content-Disposition", "attachment")
        self.end_headers()
        with open(yol, "rb") as f:
            f.seek(bas)
            kalan = son - bas + 1
            while kalan > 0:
                parca = f.read(min(1 << 20, kalan))
                if not parca:
                    break
                try:
                    self.wfile.write(parca)
                except (BrokenPipeError, ConnectionResetError):
                    return
                kalan -= len(parca)

    def do_GET(self):
        yol = unquote(urlparse(self.path).path)
        if yol == "/api/ambient/isler":
            with _kilit:
                _yerlestir()
                return self._json(200, {"isler": [_gorunum(j) for j in reversed(ISLER)][:10]})
        if yol == "/api/ambient/teslimler":
            return self._json(200, {"teslimler": _teslimler()})
        if yol.startswith("/ambient-teslim/"):
            ad = yol[len("/ambient-teslim/"):]
            if "/" in ad or "\\" in ad or ad.startswith(".") or not DOSYA.match(ad):
                return self.send_error(404)
            return self._dosya(ayarlar.CIKTI / ad)
        if yol.startswith("/api/"):
            return self._json(404, {"error": "Yok"})
        hedef = (WEB / yol.lstrip("/")).resolve()
        if yol in ("", "/") or not str(hedef).startswith(str(WEB.resolve())) or not hedef.is_file():
            hedef = WEB / "index.html"
        if not hedef.exists():
            return self._json(500, {"error": "web/dist yok: cd web && npm install && npm run build"})
        return self._dosya(hedef)

    def do_POST(self):
        yol = urlparse(self.path).path
        if yol == "/api/ambient/baslat":
            return self._json(*_baslat(self._govde()))
        m = re.fullmatch(r"/api/ambient/durdur/([0-9a-z]+)", yol)
        if m:
            return self._json(*_durdur(m.group(1)))
        if yol == "/api/ambient/paket":
            return self._json(*_paket(self._govde()))
        return self._json(404, {"error": "Yok"})

    def do_DELETE(self):
        m = re.fullmatch(r"/api/ambient/teslim/(\d+)", urlparse(self.path).path)
        if m:
            return self._json(*_sil(int(m.group(1))))
        return self._json(404, {"error": "Yok"})


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--adres", default="127.0.0.1", help="127.0.0.1 = only this computer")
    ap.add_argument("--tarayici-acma", action="store_true")
    a = ap.parse_args(argv)
    ayarlar.CIKTI.mkdir(parents=True, exist_ok=True)
    srv = ThreadingHTTPServer((a.adres, a.port), Isleyici)
    url = f"http://{'localhost' if a.adres in ('127.0.0.1', '0.0.0.0') else a.adres}:{a.port}"
    print(f"Ambient Atölye: {url}  (durdurmak için Ctrl+C)\nParçalar: {ayarlar.CIKTI}", flush=True)
    if not a.tarayici_acma:
        threading.Timer(1.0, lambda: webbrowser.open(url)).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()


if __name__ == "__main__":
    main()
