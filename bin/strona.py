#!/usr/bin/env python3
"""Serwuje folder z wynikami (index.html, film, karty MP4) na 127.0.0.1 z obsługą nagłówka Range, bez której Safari może nie odtwarzać <video>.

Serwer słucha tylko na 127.0.0.1. Dla plików odpowiada 200 (z Accept-Ranges: bytes) albo 206 na pojedynczy zakres
(bytes=a-b, bytes=a-, bytes=-n); zły zakres daje 416. Plik idzie w kawałkach, nie trafia w całości do pamięci.
Gdy port jest zajęty, skrypt bierze wolny losowy i wypisuje, jaki. Ctrl+C kończy czysto.

--cicho: na terminal idzie jedna linia, sam adres strony (np. http://127.0.0.1:8765/). Reszta (zajęty port,
„Zatrzymasz serwer”, „Koniec.”) dopisuje się do logu ~/.cache/rok-z-agentem/log/strona.log (katalog zmienia zmienna
ROK_Z_AGENTEM_LOGI, powstaje sam). Przeglądarkę otwiera jak bez --cicho, o ile nie podano --bez-przegladarki.

Przykład:
  strona.py ~/AI-Wrapped
  strona.py ~/AI-Wrapped --port 9000 --bez-przegladarki
  strona.py ~/AI-Wrapped --cicho
"""
import argparse
import http.server
import os
import re
import socket
import sys
import threading
import webbrowser
from datetime import datetime
from functools import partial
from pathlib import Path

KAWALEK = 1024 * 1024
RE_ZAKRES = re.compile(r"^bytes=(\d*)-(\d*)$")
LOGI_ZMIENNA = "ROK_Z_AGENTEM_LOGI"


def plik_logu(nazwa, srodowisko=None):
    """Plik logu --cicho: <katalog logów>/<nazwa>.log; katalog z ROK_Z_AGENTEM_LOGI albo ~/.cache/rok-z-agentem/log.

    >>> plik_logu("strona", {"ROK_Z_AGENTEM_LOGI": "/tmp/logi"}).parts[-2:]
    ('logi', 'strona.log')
    >>> plik_logu("strona", {}).parts[-4:]
    ('.cache', 'rok-z-agentem', 'log', 'strona.log')
    """
    srodowisko = os.environ if srodowisko is None else srodowisko
    katalog = srodowisko.get(LOGI_ZMIENNA) or os.path.join("~", ".cache", "rok-z-agentem", "log")
    return Path(os.path.expanduser(katalog)) / (nazwa + ".log")


def dopisz_do_logu(plik, linie):
    """Dopisuje linie (każda z czasem z przodu) do logu; katalog powstaje sam. Błąd zapisu logu nie psuje przebiegu.

    >>> import tempfile
    >>> p = Path(tempfile.mkdtemp()) / "logi" / "x.log"
    >>> dopisz_do_logu(p, ["Port 8765 jest zajęty, używam 8800."])
    >>> [l.split(" ", 1)[1] for l in p.read_text(encoding="utf-8").splitlines()]
    ['Port 8765 jest zajęty, używam 8800.']
    """
    czas = datetime.now().isoformat(timespec="seconds")
    try:
        plik.parent.mkdir(parents=True, exist_ok=True)
        with open(str(plik), "a", encoding="utf-8") as f:
            for linia in linie:
                f.write("{} {}\n".format(czas, linia))
    except OSError:
        pass


def wolny_port(port):
    """Podany port, a gdy zajęty, wolny losowy."""
    with socket.socket() as s:
        try:
            s.bind(("127.0.0.1", port))
            return port
        except OSError:
            pass
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def zakres(naglowek, rozmiar):
    """Zakres z nagłówka Range: None = brak/nieobsługiwany (odpowiedź 200), "zly" = 416, inaczej (od, do) włącznie."""
    if not naglowek:
        return None
    m = RE_ZAKRES.match(naglowek.strip())
    if not m:
        return None  # inna jednostka albo wiele zakresów: ignorujemy, wysyłamy całość
    a, b = m.groups()
    if not a and not b:
        return None
    if not a:  # bytes=-n: ostatnie n bajtów
        n = int(b)
        if n == 0 or rozmiar == 0:
            return "zly"
        return max(rozmiar - n, 0), rozmiar - 1
    od = int(a)
    do = int(b) if b else rozmiar - 1
    if od >= rozmiar or do < od:
        return "zly"
    return od, min(do, rozmiar - 1)


class Obsluga(http.server.SimpleHTTPRequestHandler):
    """SimpleHTTPRequestHandler z Accept-Ranges i odpowiedziami 206/416 dla plików."""

    def log_message(self, *a):
        pass

    def send_head(self):
        sciezka = Path(self.translate_path(self.path))
        if sciezka.is_dir() and self.path.split("?", 1)[0].endswith("/"):
            for nazwa in ("index.html", "index.htm"):
                if (sciezka / nazwa).is_file():
                    sciezka = sciezka / nazwa
                    break
        if not sciezka.is_file():
            return super().send_head()
        try:
            f = open(sciezka, "rb")
        except OSError:
            self.send_error(404, "File not found")
            return None
        try:
            st = os.fstat(f.fileno())
            rozmiar = st.st_size
            z = zakres(self.headers.get("Range"), rozmiar)
            if z == "zly":
                self.send_response(416)
                self.send_header("Content-Range", f"bytes */{rozmiar}")
                self.send_header("Content-Length", "0")
                self.end_headers()
                f.close()
                return None
            if z is None:
                od, dlugosc = 0, rozmiar
                self.send_response(200)
            else:
                od, do = z
                dlugosc = do - od + 1
                self.send_response(206)
                self.send_header("Content-Range", f"bytes {od}-{do}/{rozmiar}")
            self.send_header("Content-Type", self.guess_type(str(sciezka)))
            self.send_header("Accept-Ranges", "bytes")
            self.send_header("Content-Length", str(dlugosc))
            self.send_header("Last-Modified", self.date_time_string(st.st_mtime))
            self.end_headers()
            f.seek(od)
            self._zostalo = dlugosc
            return f
        except BaseException:
            f.close()
            raise

    def copyfile(self, source, outputfile):
        zostalo = getattr(self, "_zostalo", None)
        try:
            while zostalo is None or zostalo > 0:
                dane = source.read(KAWALEK if zostalo is None else min(KAWALEK, zostalo))
                if not dane:
                    break
                outputfile.write(dane)
                if zostalo is not None:
                    zostalo -= len(dane)
        except (BrokenPipeError, ConnectionResetError):
            pass  # przeglądarka przerwała pobieranie (np. przewinięcie filmu)


def serwuj(katalog, port=8765, przegladarka=True, cicho=False):
    """Serwuje katalog na 127.0.0.1 do Ctrl+C; zajęty port zastępuje wolnym losowym. Zwraca kod wyjścia.

    Z cicho=True na terminal idzie sam adres (jedna linia), a reszta komunikatów do logu strona.log.
    """
    katalog = Path(katalog).expanduser().resolve()
    log = plik_logu("strona") if cicho else None

    def pisz(tekst):
        if log is None:
            print(tekst, flush=True)
        else:
            dopisz_do_logu(log, tekst.strip("\n").splitlines())

    wybrany = wolny_port(port)
    if wybrany != port:
        pisz(f"Port {port} jest zajęty, używam {wybrany}.")
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", wybrany), partial(Obsluga, directory=str(katalog)))
    httpd.daemon_threads = True
    adres = f"http://127.0.0.1:{httpd.server_address[1]}/"
    if log is None:
        pisz(f"Strona: {adres}")
        pisz("Zatrzymasz serwer: Ctrl+C")
    else:
        dopisz_do_logu(log, [f"Strona: {adres} (folder {katalog})", "Zatrzymasz serwer: Ctrl+C"])
        print(adres, flush=True)
    if przegladarka:
        threading.Timer(0.3, webbrowser.open, args=(adres,)).start()
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pisz("\nKoniec.")
    finally:
        httpd.server_close()
    return 0


def main():
    ap = argparse.ArgumentParser(
        description="Serwuje folder z wynikami na 127.0.0.1 (z obsługą Range, żeby wideo działało w Safari).",
        epilog="Przykład: strona.py ~/AI-Wrapped --port 9000 --bez-przegladarki",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    ap.add_argument("katalog", help="folder do serwowania (z index.html)")
    ap.add_argument("--port", type=int, default=8765, help="port (domyślnie 8765; gdy zajęty, losowy wolny)")
    ap.add_argument("--bez-przegladarki", action="store_true", help="tylko serwer i adres, bez otwierania przeglądarki")
    ap.add_argument("--cicho", action="store_true",
                    help="na terminal tylko adres strony; reszta komunikatów do logu ~/.cache/rok-z-agentem/log/strona.log "
                         "(katalog zmienia ROK_Z_AGENTEM_LOGI)")
    a = ap.parse_args()
    if not Path(a.katalog).expanduser().is_dir():
        linia = f"Błąd: {a.katalog} nie jest folderem."
        if a.cicho:
            dopisz_do_logu(plik_logu("strona"), [linia])
        sys.exit(linia)
    sys.exit(serwuj(a.katalog, a.port, not a.bez_przegladarki, a.cicho))


if __name__ == "__main__":
    main()
