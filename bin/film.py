#!/usr/bin/env python3
"""Film z całej serii kart AI Wrapped: jedno MP4 9:16 (1080 x 1920, 30 kl./s, h264, z muzyką z dane/muzyka.mp3 albo bez dźwięku).

Karty idą po kolei, między nimi przejścia z zatwierdzonego wzoru (karty/film.html, kopia MOVES z
szablon-zatwierdzony/przejscia.html). Kolejność, przejścia i czasy kart są w dane/film.json.

Jak to działa
1. Dane: skrypt czyta --dane (domyślnie ~/.cache/rok-z-agentem/dane.js) raz, na starcie, i podaje tę kopię wszystkim
   kartom (własny serwer http na 127.0.0.1). Zmiana pliku danych w trakcie renderu nie miesza filmu.
2. Karty: każda karta gra w Chrome bez okna na WIRTUALNYM ZEGARZE. Czas strony stoi; skrypt przesuwa
   go o 1/30 s (performance.now, Date, setTimeout, setInterval, requestAnimationFrame, animacje CSS
   i Web Animations ustawiane na dokładną chwilę) i robi zrzut. Każda klatka to dokładnie i/30 s
   animacji, więc nie ma zgubionych klatek i tempo jest równe bez względu na obciążenie komputera.
   Przy każdej klatce skrypt notuje stan tekstów karty (widoczność, położenie, treść).
3. Czasy: z tych notatek wychodzi, kiedy każdy tekst końcowego kadru jest w pełni widoczny, i ile
   trzeba go czytać (dane/film.json, część "czytanie"). Koniec animacji to chwila, po której nic się
   już nie rusza poza animacjami bez końca (np. glitch).
4. Przejścia: karty/film.html dostaje klatkę karty, która schodzi, i klatkę karty następnej, gra
   przejście na tym samym wirtualnym zegarze i robi zrzut każdej klatki.
5. Składanie: ffmpeg (libx264, yuv420p, BT.709), potem sprawdzenie ffprobe i framemd5. Bez ffprobe klatki, wymiary
   i kl./s liczy sam ffmpeg (ffmpeg -c copy -f null -); wymagany jest tylko ffmpeg.
6. Muzyka: gdy dane/film.json ma "muzyka" (domyślnie dane/muzyka.mp3) i nie ma --bez-muzyki, jeden przebieg ffmpeg
   podkłada ją pod gotowy film: wideo bez ponownego kodowania, dźwięk AAC 192 kb/s, 48 kHz, stereo, docięty do długości
   filmu (krótszą muzykę zapętla) i wyciszony przez ostatnie "muzyka_wyciszenie_s" sekund. Potem to samo sprawdzenie
   klatek co w punkcie 5. Brak pliku muzyki to ostrzeżenie: film zostaje bez dźwięku.

Z --zwolnij N karty nagrywa zamiast tego klatki.py: prawdziwy zegar zwolniony N razy i nagranie
ekranu (jak klatki.py --zwolnij); czasy kart i tak liczy przebieg na wirtualnym zegarze, bez zrzutów.

Tempo: cały film (razem z czasem na czytanie) gra "tempo" razy szybciej; domyślnie 1,23 z dane/film.json,
--tempo nadpisuje (1 = bez przyspieszenia). Nie przyspieszamy gotowego MP4: karty i przejścia nagrywa się z
krokiem zegara tempo/30 s zamiast 1/30 s, a składa w 30 kl./s, więc ruch jest równy i żadna klatka nie wypada.
Czasy kart w wypisie są w sekundach animacji (w filmie karta trwa tempo razy krócej).

Z --karty-osobno KATALOG skrypt zapisuje też każdą kartę osobno jako NN-<id>.png (nieruchomy kadr 1080 x 1920
bez strat) i karty.json (spis).

Przykłady:
  film.py --wyjscie ~/film/ai-wrapped.mp4
  film.py --wyjscie ~/film/ai-wrapped.mp4 --karty-osobno ~/film/karty
  film.py --wyjscie /tmp/f.mp4 --tempo 1
  film.py --wyjscie /tmp/f.mp4 --bez-muzyki
  film.py --wyjscie /tmp/proba.mp4 --tylko 1-2 --arkusze
  film.py --wyjscie /tmp/proba.mp4 --tylko tokeny,agenci --zwolnij 8
  film.py --wyjscie /tmp/f.mp4 --dane karty/dane.js   # przykład z repozytorium (@ania.pisze)
"""
import argparse
import asyncio
import hashlib
import http.server
import json
import math
import re
import shutil
import subprocess
import sys
import threading
import time
import urllib.parse
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from film_arkusze import arkusz_przejsc, arkusz_siatka  # noqa: E402
from film_czytanie import czas_karty, czasy_tekstow  # noqa: E402
import narzedzia  # noqa: E402
from film_strona import (INFO_JS, JAKOSC, PROBA_JS, SZ, WYS, ZEGAR_JS, nagraj_karte,  # noqa: E402
                         nagraj_zwolnione, renderuj_przejscie, zrzut_png)

SKILL = Path(__file__).resolve().parent.parent
KARTY = SKILL / "karty"
USTAWIENIA = SKILL / "dane" / "film.json"
DANE_UZYTKOWNIKA = Path.home() / ".cache" / "rok-z-agentem" / "dane.js"
BRAK_DANYCH = ("Brak danych kart ~/.cache/rok-z-agentem/dane.js: złóż je (SKILL.md, poziom 5) albo podaj "
               "--dane karty/dane.js, żeby zobaczyć przykład.")

# ---------------------------------------------------------------- ustawienia i dane

def wczytaj_dane(plik: Path):
    tekst = plik.read_bytes()
    s = tekst.decode("utf-8")
    try:
        d = json.loads(s[s.index("{"): s.rindex("}") + 1])
    except (ValueError, json.JSONDecodeError) as e:
        sys.exit(f"Błąd: nie umiem odczytać window.DANE z {plik}: {e}")
    return tekst, d


def lista_kart(ust, dane):
    """Karty filmu po kolei: [{plik, czas, przejscie}] z rozwiązanym układem Powiedzonek."""
    out = []
    for k in ust["karty"]:
        k = dict(k)
        if k["plik"] == "powiedzonka":
            nr = dane.get("powiedzonka_uklad")
            if nr is None:
                pas = (dane.get("powiedzonka") or {}).get("pasuje") or []
                if not pas:
                    print("Uwaga: brak powiedzonka_uklad i listy pasuje, pomijam kartę Powiedzonka.", file=sys.stderr)
                    continue
                nr = pas[0]
            k["plik"] = f"powiedzonka-{int(nr):02d}.html"
        if k["plik"] == "porownanie.html" and (dane.get("porownanie") or {}).get("pokaz") is not True:
            print("Karta porównania pominięta: brak DANE.porownanie albo pokaz nie jest true (references/dane-kart.md).")
            continue
        if k["plik"] == "agenci.html" and (dane.get("udzial_agentow") or {}).get("agentow_w_uzyciu", 0) < 2:
            print("Karta udziału agentów pominięta: mniej niż dwóch agentów (SKILL.md, poziom 6).")
            continue
        if not (KARTY / k["plik"]).exists():
            sys.exit(f"Błąd: nie ma karty {KARTY / k['plik']}")
        out.append(k)
    return out


def wybierz_tylko(karty, spec):
    if not spec:
        return karty
    wyb = set()
    for cz in spec.split(","):
        cz = cz.strip()
        if not cz:
            continue
        m = re.fullmatch(r"(\d+)(?:-(\d+))?", cz)
        if m:
            a, b = int(m.group(1)), int(m.group(2) or m.group(1))
            wyb.update(i for i in range(a - 1, b) if 0 <= i < len(karty))
        else:
            hit = [i for i, k in enumerate(karty) if Path(k["plik"]).stem == cz or Path(k["plik"]).stem.startswith(cz)]
            if not hit:
                sys.exit(f"Błąd: --tylko: nie ma karty „{cz}”. Karty: " + ", ".join(Path(k['plik']).stem for k in karty))
            wyb.update(hit)
    if not wyb:
        sys.exit("Błąd: --tylko nie wybrało żadnej karty.")
    return [karty[i] for i in sorted(wyb)]


# ---------------------------------------------------------------- serwer http

class Serwer:
    """Serwuje /karty/ (z kopią danych zamiast dane.js) i /robocze/ (klatki)."""

    def __init__(self, robocze: Path, dane_bajty: bytes):
        karty, rob = KARTY.resolve(), robocze.resolve()
        self.brak = brak = set()  # adresy, których nie było (404)

        class H(http.server.SimpleHTTPRequestHandler):
            def translate_path(self, path):
                p = urllib.parse.unquote(path.split("?", 1)[0].split("#", 1)[0])
                for pref, baza in (("/karty/", karty), ("/robocze/", rob)):
                    if p.startswith(pref):
                        cel = (baza / p[len(pref):]).resolve()
                        if cel == baza or baza in cel.parents:
                            return str(cel)
                return str(rob / "__brak__")

            def send_error(self, code, message=None, explain=None):
                if code == 404 and self.path.startswith(("/karty/", "/robocze/")):
                    brak.add(self.path)
                super().send_error(code, message, explain)

            def do_GET(self):
                if self.path.endswith("/favicon.ico"):
                    self.send_response(204)
                    self.end_headers()
                    return
                if self.path.split("?", 1)[0] == "/karty/dane.js":
                    self.send_response(200)
                    self.send_header("Content-Type", "text/javascript; charset=utf-8")
                    self.send_header("Content-Length", str(len(dane_bajty)))
                    self.end_headers()
                    self.wfile.write(dane_bajty)
                    return
                super().do_GET()

            def end_headers(self):
                self.send_header("Cache-Control", "no-store")
                super().end_headers()

            def log_message(self, *a):
                pass

        self.httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.port = self.httpd.server_address[1]
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()

    def url(self, sciezka):
        return f"http://127.0.0.1:{self.port}/{sciezka}"

    def zamknij(self):
        self.httpd.shutdown()


# ---------------------------------------------------------------- nagrywanie kart

def klucz_karty(plik, dane_bajty, tryb, fps):
    h = hashlib.sha1()
    h.update(f"krok:{1000.0 / fps:.6f}".encode())
    for p in [KARTY / plik, KARTY / "base.js", KARTY / "base.css", KARTY / "fonts.css", KARTY / "znaki.js"]:
        h.update(p.read_bytes() if p.exists() else b"-")
    for kat in ("ikony", "znaki"):
        for p in sorted((KARTY / kat).rglob("*")) if (KARTY / kat).exists() else []:
            if p.is_file():
                st = p.stat()
                h.update(f"{p.relative_to(KARTY)}:{st.st_size}:{st.st_mtime_ns}".encode())
    h.update(dane_bajty)
    h.update((ZEGAR_JS + PROBA_JS + INFO_JS + tryb + str(JAKOSC)).encode())
    return h.hexdigest()[:16]


# ---------------------------------------------------------------- sprawdzenie pliku

def parametry_z_wyjscia_ffmpeg(tekst):
    """Strumień i format w kształcie z ffprobe (-of json), z tekstu na stderr: ffmpeg -i plik -map 0:v:0 -f null -.

    Klatki to ostatnie „frame=” z linii postępu (dekodowanie, jak ffprobe -count_frames; z -c copy ffmpeg tej linii
    nie pisze). Brak strumienia wideo albo klatek = ValueError.

    >>> t = ("  Duration: 00:00:36.50, start: 0.000000, bitrate: 9000 kb/s\\n"
    ...      "  Stream #0:0[0x1](und): Video: h264 (High) (avc1 / 0x31637661), yuv420p(tv, bt709, progressive), "
    ...      "1080x1920 [SAR 1:1 DAR 9:16], 8990 kb/s, 30 fps, 30 tbr, 15360 tbn (default)\\n"
    ...      "frame=  600 fps=0.0 q=-1.0 size=N/A time=00:00:20.00 bitrate=N/A speed=9x\\r"
    ...      "frame= 1095 fps=0.0 q=-0.0 Lsize=N/A time=00:00:36.50 bitrate=N/A speed=9x\\n")
    >>> s, fmt = parametry_z_wyjscia_ffmpeg(t)
    >>> s["codec_name"], s["pix_fmt"], s["width"], s["height"], s["r_frame_rate"], s["nb_read_frames"], fmt["duration"]
    ('h264', 'yuv420p', 1080, 1920, '30/1', '1095', '36.5')
    """
    v = re.search(r"Stream #\S+ Video: (\w+)[^\n]*?, (\w+)(?:\([^)]*\))?, (\d+)x(\d+)[^\n]*", tekst)
    klatki = re.findall(r"frame=\s*(\d+)", tekst)
    if not v or not klatki:
        raise ValueError("ffmpeg nie pokazał strumienia wideo albo liczby klatek")
    kl = re.search(r"([\d.]+) fps", v.group(0)) or re.search(r"([\d.]+) tbr", v.group(0))
    fps = (f"{int(float(kl.group(1)))}/1" if float(kl.group(1)).is_integer() else kl.group(1)) if kl else None
    d = re.search(r"Duration: (\d+):(\d+):([\d.]+)", tekst)
    s = {"codec_name": v.group(1), "pix_fmt": v.group(2), "width": int(v.group(3)), "height": int(v.group(4)),
         "r_frame_rate": fps, "avg_frame_rate": fps, "nb_read_frames": klatki[-1]}
    return s, {"duration": f"{int(d.group(1)) * 3600 + int(d.group(2)) * 60 + float(d.group(3)):g}" if d else "0"}


def sprawdz_mp4(plik: Path, oczekiwane_klatki, fps):
    if narzedzia.ffprobe_lub_none():
        out = subprocess.run([narzedzia.ffprobe_lub_none(), "-v", "error", "-select_streams", "v:0", "-count_frames",
                              "-show_entries",
                              "stream=codec_name,width,height,r_frame_rate,avg_frame_rate,pix_fmt,nb_read_frames,color_space",
                              "-show_entries", "format=duration", "-of", "json", str(plik)],
                             capture_output=True, text=True, check=True)
        j = json.loads(out.stdout)
        s, fmt = j["streams"][0], j["format"]
    else:  # bez ffprobe: klatki (dekodowanie), wymiary i kl./s z samego ffmpeg
        out = subprocess.run([narzedzia.ffmpeg(), "-nostdin", "-i", str(plik), "-map", "0:v:0", "-f", "null", "-"],
                             capture_output=True, text=True, check=True)
        s, fmt = parametry_z_wyjscia_ffmpeg(out.stderr)
    md5 = subprocess.run([narzedzia.ffmpeg(), "-v", "error", "-i", str(plik), "-map", "0:v:0", "-f", "framemd5", "-"],
                         capture_output=True, text=True, check=True).stdout  # tylko wideo: z muzyką plik ma też audio
    # wiersz framemd5: strumień, dts, pts, czas trwania, rozmiar, skrót
    pts = [int(l.split(",")[2]) for l in md5.splitlines() if l and not l.startswith("#")]
    kroki = {b - a for a, b in zip(pts, pts[1:])}
    wynik = {
        "kodek": s.get("codec_name"), "wymiary": f"{s.get('width')}x{s.get('height')}",
        "fps": s.get("r_frame_rate"), "fps_sredni": s.get("avg_frame_rate"), "piksele": s.get("pix_fmt"),
        "klatki": int(s.get("nb_read_frames", 0)), "klatki_oczekiwane": oczekiwane_klatki,
        "dlugosc_s": round(float(fmt.get("duration", 0)), 3), "kroki_pts": sorted(kroki),
    }
    ok = (wynik["wymiary"] == f"{SZ}x{WYS}" and wynik["fps"] == f"{fps}/1" and wynik["klatki"] == oczekiwane_klatki
          and wynik["kodek"] == "h264" and len(kroki) <= 1)
    return ok, wynik


# ---------------------------------------------------------------- podkład muzyczny

def polecenie_muzyki(ffmpeg, film: Path, muzyka: Path, wyj: Path, dlugosc_s, wyciszenie_s):
    """Polecenie ffmpeg podkładające muzykę pod film (nie uruchamia go): wideo kopiowane, dźwięk AAC 192 kb/s 48 kHz stereo.

    Muzyka jest zapętlana (-stream_loop -1 na jej wejściu), cichnie przez ostatnie wyciszenie_s sekund (0 = bez wyciszenia,
    dłuższe od filmu = cały film) i jest docięta (-t) dokładnie do długości filmu.

    >>> cmd = polecenie_muzyki("ffmpeg", Path("f.mp4"), Path("m.mp3"), Path("f.tmp"), 17.0, 2.0)
    >>> " ".join(cmd)  # doctest: +NORMALIZE_WHITESPACE
    'ffmpeg -y -nostdin -loglevel error -i f.mp4 -stream_loop -1 -i m.mp3 -map 0:v:0 -map 1:a:0 -c:v copy
     -c:a aac -b:a 192k -ar 48000 -ac 2 -af afade=t=out:st=15.000:d=2.000 -t 17.000 -movflags +faststart -f mp4 f.tmp'
    >>> i = cmd.index("-stream_loop")  # pętla dotyczy wejścia z muzyką, nie wideo
    >>> cmd[i:i + 4]
    ['-stream_loop', '-1', '-i', 'm.mp3']
    >>> krotki = polecenie_muzyki("ffmpeg", Path("f.mp4"), Path("m.mp3"), Path("f.tmp"), 1.5, 2.0)
    >>> krotki[krotki.index("-af") + 1], krotki[krotki.index("-t") + 1]  # wyciszenie dłuższe od filmu = cały film
    ('afade=t=out:st=0.000:d=1.500', '1.500')
    >>> "-af" in polecenie_muzyki("ffmpeg", Path("f.mp4"), Path("m.mp3"), Path("f.tmp"), 17.0, 0)
    False
    """
    fade = min(max(float(wyciszenie_s), 0.0), dlugosc_s)
    filtr = ["-af", f"afade=t=out:st={dlugosc_s - fade:.3f}:d={fade:.3f}"] if fade > 0 else []
    return ([ffmpeg, "-y", "-nostdin", "-loglevel", "error", "-i", str(film), "-stream_loop", "-1", "-i", str(muzyka),
             "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2"]
            + filtr + ["-t", f"{dlugosc_s:.3f}", "-movflags", "+faststart", "-f", "mp4", str(wyj)])


def dlugosc_pliku(plik: Path):
    """Długość pliku (film bez dźwięku, muzyka) w sekundach: z ffprobe, a bez niego z nagłówka ffmpeg -i; None = nie odczytano."""
    if narzedzia.ffprobe_lub_none():
        out = subprocess.run([narzedzia.ffprobe_lub_none(), "-v", "error", "-show_entries", "format=duration",
                              "-of", "csv=p=0", str(plik)], capture_output=True, text=True)
        try:
            return float(out.stdout.strip())
        except ValueError:
            return None
    out = subprocess.run([narzedzia.ffmpeg(), "-nostdin", "-i", str(plik)], capture_output=True, text=True)  # kod 1: brak wyjścia
    d = re.search(r"Duration: (\d+):(\d+):([\d.]+)", out.stderr)
    return int(d.group(1)) * 3600 + int(d.group(2)) * 60 + float(d.group(3)) if d else None


def audio_pliku(plik: Path):
    """Pierwszy strumień dźwięku: {kodek, hz, kanaly, dlugosc_s}, a bez niego None.

    Z ffprobe (długość strumienia); bez ffprobe z wyjścia ffmpeg: parametry z nagłówka (ffmpeg -i), długość z dekodowania
    dźwięku (ostatnie „time=” z linii postępu, ffmpeg -map 0:a:0 -f null -).
    """
    if narzedzia.ffprobe_lub_none():
        out = subprocess.run([narzedzia.ffprobe_lub_none(), "-v", "error", "-select_streams", "a:0", "-show_entries",
                              "stream=codec_name,sample_rate,channels,duration", "-of", "json", str(plik)],
                             capture_output=True, text=True, check=True)
        st = json.loads(out.stdout)["streams"]
        if not st:
            return None
        return {"kodek": st[0].get("codec_name"), "hz": int(st[0].get("sample_rate", 0)),
                "kanaly": int(st[0].get("channels", 0)),
                "dlugosc_s": float(st[0]["duration"]) if "duration" in st[0] else None}
    out = subprocess.run([narzedzia.ffmpeg(), "-nostdin", "-i", str(plik), "-map", "0:a:0", "-f", "null", "-"],
                         capture_output=True, text=True)
    a = re.search(r"Stream #\S+ Audio: (\w+)[^\n]*?, (\d+) Hz, ([^,\n]+)", out.stderr)
    t = re.findall(r"time=(\d+):(\d+):([\d.]+)", out.stderr)
    if out.returncode != 0 or not a:
        return None
    return {"kodek": a.group(1), "hz": int(a.group(2)), "kanaly": {"mono": 1, "stereo": 2}.get(a.group(3).strip(), 0),
            "dlugosc_s": int(t[-1][0]) * 3600 + int(t[-1][1]) * 60 + float(t[-1][2]) if t else None}


def klatki_wideo(plik: Path):
    """Skróty klatek pierwszego strumienia wideo bez dekodowania (framemd5 z -c copy): wiersze dts, pts, rozmiar, skrót."""
    out = subprocess.run([narzedzia.ffmpeg(), "-v", "error", "-i", str(plik), "-map", "0:v:0", "-c", "copy",
                          "-f", "framemd5", "-"], capture_output=True, text=True, check=True).stdout
    return [l for l in out.splitlines() if l and not l.startswith("#")]


def podloz_muzyke(film: Path, muzyka: Path, wyciszenie_s: float):
    """Podkłada muzykę pod gotowy film jednym przebiegiem ffmpeg i podmienia film; zwraca (ok, opis jednej linii).

    Wideo jest kopiowane bez ponownego kodowania, dźwięk to AAC 192 kb/s 48 kHz stereo docięty do długości wideo, z
    wyciszeniem przez ostatnie wyciszenie_s sekund; muzyka krótsza od filmu jest zapętlana. Nowy plik powstaje obok
    filmu (<film>.muzyka.tmp) i zastępuje go dopiero po sprawdzeniu: wideo ma te same klatki co przed (skróty pakietów)
    i jest strumień dźwięku AAC 48000 Hz stereo o długości wideo z dokładnością 0,1 s. Przy błędzie film zostaje bez
    zmian (ok False). Brak pliku muzyki to ostrzeżenie, nie błąd: ok True, film bez zmian i bez dźwięku.
    """
    film, muzyka = Path(film), Path(muzyka)
    if not muzyka.is_file():
        return True, f"Uwaga, nie ma pliku muzyki {muzyka}, film zostaje bez dźwięku"
    dl, dl_muz = dlugosc_pliku(film), dlugosc_pliku(muzyka)
    if not dl:
        return False, f"nie odczytałem długości filmu {film}"
    if not dl_muz:
        return False, f"ffmpeg nie odczytał muzyki {muzyka} (uszkodzony plik?)"
    przed = klatki_wideo(film)
    if not przed:
        return False, f"film {film} nie ma klatek wideo"
    tmp = film.with_name(film.name + ".muzyka.tmp")
    try:
        pr = subprocess.run(polecenie_muzyki(narzedzia.ffmpeg(), film, muzyka, tmp, dl, wyciszenie_s),
                            capture_output=True, text=True)
        if pr.returncode != 0:
            return False, "ffmpeg nie podłożył muzyki: " + ((pr.stderr.strip().splitlines() or ["bez komunikatu"])[-1][:300])
        if klatki_wideo(tmp) != przed:
            return False, "wideo po podłożeniu muzyki ma inne klatki niż przed (film bez zmian)"
        au = audio_pliku(tmp)
        if not au:
            return False, "po podłożeniu muzyki nie ma strumienia dźwięku (film bez zmian)"
        if au["dlugosc_s"] is None or abs(au["dlugosc_s"] - dl) > 0.1:
            return False, f"dźwięk ma {au['dlugosc_s']} s, a wideo {dl:g} s, różnica ponad 0,1 s (film bez zmian)"
        if (au["kodek"], au["hz"], au["kanaly"]) != ("aac", 48000, 2):
            return False, f"dźwięk to {au['kodek']} {au['hz']} Hz, {au['kanaly']} kan., a miało być aac 48000 Hz stereo (film bez zmian)"
        tmp.replace(film)
    finally:
        tmp.unlink(missing_ok=True)
    fade = min(max(float(wyciszenie_s), 0.0), dl)
    return True, (f"{muzyka.name} ({dl_muz:.1f} s{', zapętlona' if dl_muz < dl else ''}) → {au['kodek']} {au['hz']} Hz stereo, "
                  f"{au['dlugosc_s']:.2f} s przy wideo {dl:.2f} s, wyciszenie {fade:g} s, klatki wideo bez zmian")


# ---------------------------------------------------------------- składanie MP4 i karty osobno

def zloz_mp4(pliki, wyj: Path, fps_out):
    """Składa klatki JPEG (lista ścieżek) w MP4 ustawieniami filmu; zwraca kod ffmpeg."""
    cmd = [narzedzia.ffmpeg(), "-y", "-loglevel", "error", "-f", "image2pipe", "-framerate", str(fps_out), "-c:v", "mjpeg",
           "-i", "-", "-an", "-c:v", "libx264", "-preset", "medium", "-crf", "16",
           "-vf", "scale=in_range=pc:out_range=tv:in_color_matrix=bt601:out_color_matrix=bt709,format=yuv420p",
           "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv",
           "-r", str(fps_out), "-movflags", "+faststart", str(wyj)]
    pr = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for p in pliki:
        pr.stdin.write(p.read_bytes())
    pr.stdin.close()
    return pr.wait()


def id_karty(plik):
    """okladka.html -> okladka, powiedzonka-04.html -> powiedzonka, seria-3d.html -> seria."""
    return re.sub(r"-\d+$", "", re.sub(r"-3d$", "", Path(plik).stem))


async def zrzuty_kart(wpisy, srv):
    """PNG 1080 x 1920 każdej karty: zwykły kontekst Playwrighta, bez wirtualnego zegara."""
    from playwright.async_api import async_playwright

    async with async_playwright() as p:
        b = await narzedzia.launch(p, headless=True,
                                   args=["--no-sandbox", "--hide-scrollbars", "--force-color-profile=srgb"])
        ctx = await b.new_context(viewport={"width": SZ, "height": WYS}, device_scale_factor=1)
        for plik_karty, png in wpisy:
            bledy = await zrzut_png(ctx, srv.url(f"karty/{plik_karty}?static"), png)
            if bledy:
                print(f"  Błędy strony {plik_karty}: " + " | ".join(bledy[:5]), file=sys.stderr)
        await b.close()


def karty_osobno(plan_kart, katalog: Path, srv):
    """Zapisuje NN-<id>.png (zrzut ?static) i karty.json (spis: nr, id, plik, kolor, png)."""
    katalog.mkdir(parents=True, exist_ok=True)
    print(f"\nKarty osobno do {katalog}:", flush=True)
    spis, png_wpisy = [], []
    for nr, P in enumerate(plan_kart, 1):
        plik_karty, kid = P["karta"]["plik"], id_karty(P["karta"]["plik"])
        nazwa = f"{nr:02d}-{kid}"
        png_wpisy.append((plik_karty, katalog / f"{nazwa}.png"))
        spis.append({"nr": nr, "id": kid, "plik": plik_karty, "kolor": P["meta"]["neon"], "png": f"{nazwa}.png"})
    asyncio.run(zrzuty_kart(png_wpisy, srv))
    for _, png in png_wpisy:
        if not png.exists() or png.stat().st_size == 0:
            sys.exit(f"Błąd: nie powstał {png}.")
        print(f"  {png.name}: {png.stat().st_size // 1024} KB")
    (katalog / "karty.json").write_text(json.dumps(spis, ensure_ascii=False, indent=1))
    print(f"  karty.json: {len(spis)} kart")


# ---------------------------------------------------------------- główny przebieg

async def nagraj_wszystkie(karty, srv, robocze, dane_bajty, ust, zw, fps):
    from playwright.async_api import async_playwright

    wyniki = []
    async with async_playwright() as p:
        b = await narzedzia.launch(p, headless=True,
                                   args=["--no-sandbox", "--hide-scrollbars", "--force-color-profile=srgb",
                                         "--autoplay-policy=no-user-gesture-required"])
        ctx = await b.new_context(viewport={"width": SZ, "height": WYS}, device_scale_factor=1)
        for nr, k in enumerate(karty, 1):
            tryb = "zegar" if not zw else "proba"
            klucz = klucz_karty(k["plik"], dane_bajty, tryb, fps)
            kat = robocze / "karty" / f"{Path(k['plik']).stem}-{klucz}"
            meta_p, prob_p = kat / "meta.json", kat / "probki.json"
            pomin = ",".join(ust["pomin_teksty"].get("*", []) + ust["pomin_teksty"].get(k["plik"], []))
            dl_min = float(k["czas"]) + 1.5 if k.get("czas", "auto") != "auto" else 0.0
            if meta_p.exists() and prob_p.exists() and json.loads(meta_p.read_text()).get("min_dlugosc_s", 0) >= dl_min:
                meta, probki = json.loads(meta_p.read_text()), json.loads(prob_p.read_text())
                print(f"[{nr}/{len(karty)}] {k['plik']}: z pamięci ({meta['n']} klatek)")
            else:
                if kat.exists():
                    shutil.rmtree(kat)
                kat.mkdir(parents=True)
                print(f"[{nr}/{len(karty)}] {k['plik']}: nagrywam na wirtualnym zegarze"
                      + (" (same notatki tekstów)" if zw else "") + "...", flush=True)
                t = time.time()
                meta, probki = await nagraj_karte(ctx, srv.url("karty/" + k["plik"]), kat, fps, pomin,
                                                  zrzuty=not zw, min_dlugosc_s=dl_min)
                meta["min_dlugosc_s"] = dl_min
                meta["sekundy_pracy"] = round(time.time() - t, 1)
                prob_p.write_text(json.dumps(probki, ensure_ascii=False, separators=(",", ":")))
                meta_p.write_text(json.dumps(meta, ensure_ascii=False, indent=1))
                if meta["bledy"]:
                    print("  Błędy strony: " + " | ".join(meta["bledy"][:5]), file=sys.stderr)
            wyniki.append((k, kat, meta, probki))
        await b.close()
    return wyniki


async def renderuj_przejscia(przejscia, srv, fps, rozmycie):
    from playwright.async_api import async_playwright

    async with async_playwright() as p:
        b = await narzedzia.launch(p, headless=True,
                                   args=["--no-sandbox", "--hide-scrollbars", "--force-color-profile=srgb"])
        ctx = await b.new_context(viewport={"width": SZ, "height": WYS}, device_scale_factor=1)
        for pr in przejscia:
            print(f"  przejście {pr['nr']}: {pr['typ']} ({pr['nazwa']}) {pr['z']} → {pr['do']}, kolor {pr['kolor']}"
                  + (f", punkt {pr['punkt']}" if pr["typ"] == "dive" else ""), flush=True)
            pr["kat"].mkdir(parents=True, exist_ok=True)
            pr["dl_ms"] = await renderuj_przejscie(ctx, srv, pr["typ"], pr["kolor"], pr["punkt"], rozmycie,
                                                   pr["a"], pr["b"], pr["kat"], fps)
        await b.close()


def main():
    ap = argparse.ArgumentParser(description="Film MP4 z całej serii kart AI Wrapped z zatwierdzonymi przejściami.",
                                 epilog=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--wyjscie", required=True, help="plik MP4 do zapisania")
    ap.add_argument("--dane", default=None,
                    help="plik danych kart (domyślnie ~/.cache/rok-z-agentem/dane.js; karty/dane.js to przykład), "
                         "czytany raz na starcie")
    ap.add_argument("--zwolnij", type=float, default=0, metavar="N",
                    help="nagraj karty prawdziwym zegarem zwolnionym N razy (klatki.py) zamiast wirtualnego zegara; "
                         "domyślnie 0 = wirtualny zegar")
    ap.add_argument("--tylko", metavar="KARTY",
                    help="próba fragmentu: numery albo nazwy kart po przecinku, np. 1-3 albo tokeny,agenci")
    ap.add_argument("--ustawienia", default=str(USTAWIENIA), help="plik ustawień filmu (domyślnie dane/film.json)")
    ap.add_argument("--robocze", help="katalog na klatki pośrednie (domyślnie obok MP4: <nazwa>-robocze); "
                                      "nagrania kart są tam pamiętane między uruchomieniami")
    ap.add_argument("--arkusze", action="store_true",
                    help="zapisz też arkusz klatek co 1 s (<nazwa>-arkusz.png) i arkusze przejść co 0,1 s "
                         "(<nazwa>-przejscia.png i <nazwa>-przejscie-N.png)")
    ap.add_argument("--tempo", type=float, default=None,
                    help="ile razy szybciej gra film; domyślnie wartość 'tempo' z dane/film.json, a gdy jej nie ma 1")
    ap.add_argument("--karty-osobno", metavar="KATALOG",
                    help="zapisz też każdą kartę osobno do KATALOGU: NN-<id>.png (kadr 1080 x 1920) i karty.json")
    ap.add_argument("--bez-muzyki", action="store_true",
                    help="nie podkładaj muzyki z dane/film.json (klucz 'muzyka'): film zostaje bez dźwięku")
    ap.add_argument("--sprzataj", action="store_true", help="usuń katalog roboczy po udanym renderze")
    a = ap.parse_args()

    if a.zwolnij and a.zwolnij < 1:
        ap.error("--zwolnij musi być 0 (wirtualny zegar) albo co najmniej 1")
    narzedzia.ffmpeg()  # brak = jedno zdanie z instrukcją instalacji; ffprobe i Chrome niewymagane
    try:
        import playwright, PIL  # noqa: F401,E401
    except ImportError as e:
        ap.error(f"brak biblioteki Pythona: {e.name}")
    if a.dane is None and not DANE_UZYTKOWNIKA.exists():
        print(BRAK_DANYCH, file=sys.stderr)
        sys.exit(2)
    dane_p = Path(a.dane or DANE_UZYTKOWNIKA).expanduser().resolve()
    if not dane_p.exists():
        ap.error(f"nie ma pliku danych: {dane_p}")
    ust = json.loads(Path(a.ustawienia).expanduser().read_text())
    fps_out = int(ust.get("fps", 30))
    tempo = a.tempo if a.tempo is not None else float(ust.get("tempo", 1.0))
    if tempo <= 0:
        ap.error("tempo musi być większe od 0")
    fps = fps_out / tempo  # klatki nagrania na sekundę CZASU ANIMACJI
    cz = ust["czytanie"]
    wyj = Path(a.wyjscie).expanduser().resolve()
    wyj.parent.mkdir(parents=True, exist_ok=True)
    robocze = Path(a.robocze).expanduser().resolve() if a.robocze else wyj.with_name(wyj.stem + "-robocze")
    robocze.mkdir(parents=True, exist_ok=True)

    dane_bajty, dane = wczytaj_dane(dane_p)
    (robocze / "dane-kopia.js").write_bytes(dane_bajty)
    karty = wybierz_tylko(lista_kart(ust, dane), a.tylko)
    print(f"Dane: {dane_p} (kopia z chwili startu). Karty: " + ", ".join(k["plik"] for k in karty))
    print(f"Tempo filmu: ×{tempo:g} (krok zegara {1000 / fps:.2f} ms, film {fps_out} kl./s)")

    srv = Serwer(robocze, dane_bajty)
    t_start = time.time()
    try:
        wyniki = asyncio.run(nagraj_wszystkie(karty, srv, robocze, dane_bajty, ust, a.zwolnij, fps))

        # czasy kart
        plan_kart = []
        print(f"\nCzasy kart (sekundy animacji od startu karty do początku przejścia; w filmie ×{tempo:g} szybciej):")
        for k, kat, meta, probki in wyniki:
            teksty, przejsciowe = czasy_tekstow(probki, fps, meta["koniec_anim_ms"])
            c = czas_karty(k, meta, teksty, cz, fps)
            plan_kart.append({"karta": k, "kat": kat, "meta": meta, "czas": c, "teksty": teksty, "przejsciowe": przejsciowe})
            print(f"  {k['plik']:22} koniec animacji {c['koniec_anim']:5.2f} s, czytanie do {c['potrzeba_czytania']:5.2f} s"
                  f" → karta {c['czas']:5.2f} s" + (" (z ustawień)" if k.get("czas", "auto") != "auto" else "")
                  + (f", czytaniu brakuje {c['brakuje_czytania']:.2f} s" if c["brakuje_czytania"] > 0 else ""))

        # przejścia: klatki warstw
        przejscia = []
        for i in range(len(plan_kart) - 1):
            A, B = plan_kart[i], plan_kart[i + 1]
            typ = B["karta"].get("przejscie") or "wipe"
            if typ not in ust["przejscia"]:
                sys.exit(f"Błąd: nieznane przejście „{typ}” przy {B['karta']['plik']}")
            pu = ust["przejscia"][typ]
            dl_ms = {"wipe": 760, "dive": 1060, "drop": 840, "bars": 1240, "whip": 700}[typ]
            n_tr = int(math.ceil(dl_ms * fps / 1000 - 1e-9))
            jb = int(pu["start_nastepnej_ms"] * fps / 1000 + 0.5)
            dA = A["czas"]["klatki"]
            wjazd = ust.get("wjazd", {}).get(A["karta"]["plik"], "auto")
            if wjazd == "auto":
                pn = A["meta"].get("panel")
                wjazd = (f"{(pn[0] + pn[2] / 2) / SZ * 100:.2f}% {(pn[1] + pn[3] / 2) / WYS * 100:.2f}%" if pn else "50% 21%")
            rel = lambda kat, idx, n: str((kat / f"k{min(idx, n - 1):05d}.jpg").relative_to(robocze))
            przejscia.append({
                "nr": i + 1, "typ": typ, "nazwa": pu.get("nazwa", typ), "z": A["karta"]["plik"], "do": B["karta"]["plik"],
                "kolor": B["meta"]["neon"], "punkt": wjazd, "n": n_tr, "jb": jb,
                "a": [rel(A["kat"], dA + j, A["meta"]["n"]) for j in range(n_tr)],
                "b": [rel(B["kat"], max(0, j - jb), B["meta"]["n"]) for j in range(n_tr)],
                "kat": robocze / "przejscia" / f"{i + 1:02d}-{typ}",
            })
            if dA + n_tr > A["meta"]["n"] and not a.zwolnij:
                print(f"Uwaga: {A['karta']['plik']} ma za mało klatek na przejście, biorę ostatnią.", file=sys.stderr)
        for j in range(1, len(przejscia)):
            if przejscia[j]["typ"] == przejscia[j - 1]["typ"]:
                print(f"Uwaga: przejścia {j} i {j + 1} są takie same ({przejscia[j]['typ']}).", file=sys.stderr)

        # plan filmu: lista (rodzaj, nr, indeks)
        plan = []
        for ci, P in enumerate(plan_kart):
            od = 0 if ci == 0 else przejscia[ci - 1]["n"] - przejscia[ci - 1]["jb"]
            P["start_filmu"] = len(plan) / fps_out - (od / fps_out)
            P["od_klatki"] = od
            plan += [("k", ci, idx) for idx in range(od, P["czas"]["klatki"])]
            if ci < len(przejscia):
                przejscia[ci]["start_filmu"] = len(plan) / fps_out
                plan += [("p", ci, j) for j in range(przejscia[ci]["n"])]

        # karty nagrywane zwolnionym zegarem: teraz, gdy znamy potrzebną długość
        if a.zwolnij:
            for ci, P in enumerate(plan_kart):
                n = P["czas"]["klatki"] + (przejscia[ci]["n"] if ci < len(przejscia) else 0)
                print(f"{P['karta']['plik']}: nagrywam klatki.py --zwolnij {a.zwolnij:g} ({n} klatek)...", flush=True)
                for st in P["kat"].glob("k*.jpg"):
                    st.unlink()
                blad = nagraj_zwolnione(srv.url("karty/" + P["karta"]["plik"]), P["kat"], n, fps, a.zwolnij)
                P["meta"]["n"] = n
                P["meta"]["meta_zwolnij_max_blad_s"] = round(blad, 4)
                print(f"  największe odchylenie klatki od jej chwili: {blad * 1000:.1f} ms czasu animacji")
                (P["kat"] / "meta.json").unlink(missing_ok=True)  # nie mylić z nagraniem wirtualnym

        print("\nPrzejścia:")
        asyncio.run(renderuj_przejscia(przejscia, srv, fps, float(ust.get("rozmycie_px", 25.3))))

        def plik_klatki(wpis):
            rodzaj, nr, idx = wpis
            if rodzaj == "k":
                P = plan_kart[nr]
                return P["kat"] / f"k{min(idx, P['meta']['n'] - 1):05d}.jpg"
            return przejscia[nr]["kat"] / f"p{idx:03d}.jpg"

        # składanie MP4
        print(f"\nSkładam {len(plan)} klatek ({len(plan) / fps_out:.2f} s) do {wyj}...", flush=True)
        if zloz_mp4([plik_klatki(w) for w in plan], wyj, fps_out) != 0:
            sys.exit("Błąd: ffmpeg nie złożył filmu.")

        ok, spr = sprawdz_mp4(wyj, len(plan), fps_out)
        print(f"Sprawdzenie pliku: {spr['kodek']} {spr['wymiary']}, {spr['fps']} kl./s, {spr['klatki']} klatek "
              f"(oczekiwane {spr['klatki_oczekiwane']}), {spr['dlugosc_s']} s, kroki znaczników czasu {spr['kroki_pts']}"
              f" → {'OK' if ok else 'NIEZGODNE'}")

        # muzyka: dopiero na filmie, który przeszedł sprawdzenie (wideo bez dźwięku); potem to samo sprawdzenie klatek
        muzyka = str(ust.get("muzyka") or "").strip()
        if not muzyka:
            print("Muzyka: pusty albo brak klucza 'muzyka' w ustawieniach, film bez dźwięku")
        elif a.bez_muzyki:
            print("Muzyka: pominięta (--bez-muzyki), film bez dźwięku")
        elif not ok:
            print("Muzyka: pominięta, film nie przeszedł sprawdzenia")
        else:
            muz_p = SKILL / Path(muzyka).expanduser()
            m_ok, m_opis = podloz_muzyke(wyj, muz_p, max(0.0, float(ust.get("muzyka_wyciszenie_s", 2.0))))
            if m_ok and muz_p.is_file():
                ok, spr = sprawdz_mp4(wyj, len(plan), fps_out)
                m_opis += f"; sprawdzenie klatek po podłożeniu: {'OK' if ok else 'NIEZGODNE'}"
            ok = ok and m_ok
            print(f"Muzyka: {m_opis}")

        # karty osobno
        if a.karty_osobno:
            karty_osobno(plan_kart, Path(a.karty_osobno).expanduser().resolve(), srv)

        # arkusze
        if a.arkusze:
            co_sek = [(plik_klatki(plan[i]), f"{i / fps_out:.0f} s") for i in range(0, len(plan), fps_out)]
            ark = wyj.with_name(wyj.stem + "-arkusz.png")
            arkusz_siatka(co_sek, ark)
            wiersze = []
            krok = max(1, round(fps_out / 10))
            for pz in przejscia:
                s0 = round(pz["start_filmu"] * fps_out)
                idx = list(range(s0 - krok, s0 + pz["n"] + krok + 1, krok))
                kom = [(plik_klatki(plan[min(max(0, i), len(plan) - 1)]), f"{(i - s0) / fps_out:+.1f}") for i in idx]
                tyt = f"{pz['nr']}. {pz['nazwa']} ({pz['typ']}): {Path(pz['z']).stem} → {Path(pz['do']).stem}, od {pz['start_filmu']:.2f} s filmu"
                wiersze.append((tyt, kom))
                arkusz_siatka(kom, wyj.with_name(f"{wyj.stem}-przejscie-{pz['nr']}.png"), szer=200, kolumny=len(kom), tytul=tyt)
            if wiersze:
                arkusz_przejsc(wiersze, wyj.with_name(wyj.stem + "-przejscia.png"))
            print(f"Arkusze: {ark}" + (f", {wyj.with_name(wyj.stem + '-przejscia.png')}" if wiersze else ""))

        # raport
        raport = {
            "plik": str(wyj), "dane": str(dane_p), "fps": fps_out, "tempo": tempo, "klatki": len(plan),
            "dlugosc_s": round(len(plan) / fps_out, 3),
            "zegar": "wirtualny" if not a.zwolnij else f"klatki.py --zwolnij {a.zwolnij:g}",
            "sprawdzenie": spr, "sprawdzenie_ok": ok,
            "karty": [{"plik": P["karta"]["plik"], "start_filmu_s": round(P["start_filmu"], 3), **P["czas"],
                       "kolor": P["meta"]["neon"], "nagranie_klatek": P["meta"]["n"],
                       "teksty": [{k: g[k] for k in ("tekst", "t", "slowa", "potrzeba")} for g in P["teksty"]],
                       "teksty_znikajace": P["przejsciowe"]} for P in plan_kart],
            "przejscia": [{k: pz[k] for k in ("nr", "typ", "nazwa", "z", "do", "kolor", "punkt", "n", "jb")}
                          | {"start_filmu_s": round(pz["start_filmu"], 3), "dlugosc_ms": pz.get("dl_ms")} for pz in przejscia],
            "sekundy_pracy": round(time.time() - t_start, 1),
            "brakujace_pliki": sorted(srv.brak),
        }
        if srv.brak:
            print("Uwaga: strony prosiły o pliki, których nie ma: " + ", ".join(sorted(srv.brak)), file=sys.stderr)
        rap = wyj.with_suffix(".json")
        rap.write_text(json.dumps(raport, ensure_ascii=False, indent=1))
        print(f"Raport: {rap}")
        if a.sprzataj and ok:
            shutil.rmtree(robocze)
        if not ok:
            sys.exit(1)
    finally:
        srv.zamknij()


if __name__ == "__main__":
    main()
