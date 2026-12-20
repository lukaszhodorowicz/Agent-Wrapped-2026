#!/usr/bin/env python3
"""Serwer porównania AI Wrapped: ranking liczby tokenów bez żadnych innych danych (D-2026-12-18-05).

Przyjmuje tylko POST /zglos z JSON-em o dokładnie trzech polach:
  {"instalacja": "<32 znaki hex>", "rok": 2026, "tokeny": 258285561967}
Zapisuje albo nadpisuje jeden wiersz na instalację i rok (tabela: instalacja, rok, tokeny; nic więcej,
bez czasu, bez IP) i odpowiada:
  {"uczestnicy": 121, "miejsce": 4, "procent_wyzej": 96.6, "top_procent": 4}

  uczestnicy     ile instalacji zgłosiło liczbę za ten rok (z tą jedną)
  miejsce        1 + ile instalacji ma więcej tokenów (remis = to samo miejsce)
  procent_wyzej  jaki odsetek uczestników ma mniej tokenów, ucięty w dół do 0,1
  top_procent    miejsce / uczestnicy w procentach, zaokrąglone w górę: od 1% do całości, poniżej 1% do 0,1
                 (zaokrąglenia nigdy nie zawyżają wyniku na korzyść zgłaszającego)

Prywatność: w bazie nie ma adresów IP ani czasu. Limit zapytań na IP liczy się tylko w pamięci procesu
(znika przy restarcie). Serwer nie pisze żadnych logów zapytań (log_message jest wyciszony).
CORS niepotrzebny: zgłasza skrypt bin/porownaj.py, nie przeglądarka.

Uruchomienie (tylko biblioteka standardowa, Python 3.8+):
  python3 porownanie.py --baza /var/lib/porownanie/porownanie.db --port 8913
  python3 porownanie.py --host 127.0.0.1 --port 0 --baza /tmp/test.db --limit 1000   # port 0 = wolny
Za odwrotnym proxy (Caddy, nginx) na tym samym komputerze: --za-proxy (IP do limitu z X-Forwarded-For,
tylko gdy połączenie przychodzi z 127.0.0.1 / ::1).

Kody: 200 wynik, 400 złe dane, 404 inna ścieżka, 405 inna metoda, 411 brak długości, 413 za duże,
415 nie JSON, 429 limit zapytań. Błąd ma postać {"blad": "opis"}.
"""

import argparse
import datetime as dt
import json
import re
import sqlite3
import sys
import threading
import time
from collections import deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

POLA = ("instalacja", "rok", "tokeny")
RE_INSTALACJA = re.compile(r"[0-9a-f]{32}")
TOKENY_MIN = 1
TOKENY_MAX = 10 ** 14          # 100 bilionów; intensywny użytkownik: rzędu 10^11
ROK_MIN = 2024
MAKS_CIALO = 1024              # bajtów; poprawne zgłoszenie ma ok. 100
LIMIT_DOMYSLNY = 20            # zgłoszeń na IP w oknie
OKNO_DOMYSLNE = 3600           # sekund
MAKS_ADRESOW_W_PAMIECI = 50000


class ZleDane(ValueError):
    """Zgłoszenie nie przeszło walidacji (odpowiedź 400)."""


def sprawdz_zgloszenie(obj, rok_teraz=None):
    """Zwraca (instalacja, rok, tokeny) albo zgłasza ZleDane. Przyjmuje dokładnie trzy pola.

    >>> sprawdz_zgloszenie({"instalacja": "ab" * 16, "rok": 2026, "tokeny": 5}, 2026)
    ('abababababababababababababababab', 2026, 5)
    >>> sprawdz_zgloszenie({"instalacja": "ab" * 16, "rok": 2026, "tokeny": 5, "imie": "X"}, 2026)
    Traceback (most recent call last):
    ...
    porownanie.ZleDane: Zgłoszenie ma mieć dokładnie pola instalacja, rok, tokeny.
    >>> sprawdz_zgloszenie({"instalacja": "AB" * 16, "rok": 2026, "tokeny": 5}, 2026)
    Traceback (most recent call last):
    ...
    porownanie.ZleDane: Pole instalacja: 32 znaki 0-9a-f.
    >>> sprawdz_zgloszenie({"instalacja": "ab" * 16, "rok": 2026, "tokeny": 5.0}, 2026)
    Traceback (most recent call last):
    ...
    porownanie.ZleDane: Pole tokeny: liczba całkowita od 1 do 100000000000000.
    >>> sprawdz_zgloszenie({"instalacja": "ab" * 16, "rok": 2026, "tokeny": True}, 2026)
    Traceback (most recent call last):
    ...
    porownanie.ZleDane: Pole tokeny: liczba całkowita od 1 do 100000000000000.
    >>> sprawdz_zgloszenie({"instalacja": "ab" * 16, "rok": 2031, "tokeny": 5}, 2026)
    Traceback (most recent call last):
    ...
    porownanie.ZleDane: Pole rok: liczba całkowita od 2024 do 2027.
    """
    if rok_teraz is None:
        rok_teraz = dt.date.today().year
    if not isinstance(obj, dict) or set(obj) != set(POLA):
        raise ZleDane("Zgłoszenie ma mieć dokładnie pola instalacja, rok, tokeny.")
    inst, rok, tok = obj["instalacja"], obj["rok"], obj["tokeny"]
    if not isinstance(inst, str) or not RE_INSTALACJA.fullmatch(inst):
        raise ZleDane("Pole instalacja: 32 znaki 0-9a-f.")
    if type(rok) is not int or not ROK_MIN <= rok <= rok_teraz + 1:
        raise ZleDane("Pole rok: liczba całkowita od {} do {}.".format(ROK_MIN, rok_teraz + 1))
    if type(tok) is not int or not TOKENY_MIN <= tok <= TOKENY_MAX:
        raise ZleDane("Pole tokeny: liczba całkowita od {} do {}.".format(TOKENY_MIN, TOKENY_MAX))
    return inst, rok, tok


def _liczba(x):
    """Liczba do JSON-a: całkowita bez ',0'."""
    return int(x) if float(x).is_integer() else x


def wynik(uczestnicy, wyzej, nizej):
    """Odpowiedź z liczników: wyzej = ile ma więcej tokenów, nizej = ile ma mniej.

    >>> wynik(121, 3, 117)
    {'uczestnicy': 121, 'miejsce': 4, 'procent_wyzej': 96.6, 'top_procent': 4}
    >>> wynik(1000, 0, 999)
    {'uczestnicy': 1000, 'miejsce': 1, 'procent_wyzej': 99.9, 'top_procent': 0.1}
    >>> wynik(1, 0, 0)
    {'uczestnicy': 1, 'miejsce': 1, 'procent_wyzej': 0, 'top_procent': 100}
    >>> wynik(300, 2, 297)["top_procent"]
    1
    >>> wynik(30, 29, 0)
    {'uczestnicy': 30, 'miejsce': 30, 'procent_wyzej': 0, 'top_procent': 100}
    """
    miejsce = wyzej + 1
    procent_wyzej = (nizej * 1000 // uczestnicy) / 10                 # w dół do 0,1
    if miejsce * 100 >= uczestnicy:
        top = -(-miejsce * 100 // uczestnicy)                        # w górę do całości
    else:
        top = -(-miejsce * 1000 // uczestnicy) / 10                  # poniżej 1%: w górę do 0,1
    return {"uczestnicy": uczestnicy, "miejsce": miejsce,
            "procent_wyzej": _liczba(procent_wyzej), "top_procent": _liczba(top)}


class Baza:
    """Jedna tabela: instalacja, rok, tokeny. Jedno połączenie, zapisy i odczyty pod blokadą."""

    def __init__(self, sciezka):
        self.lock = threading.Lock()
        self.db = sqlite3.connect(sciezka, check_same_thread=False, isolation_level=None)
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute(
            "CREATE TABLE IF NOT EXISTS zgloszenia ("
            " instalacja TEXT NOT NULL, rok INTEGER NOT NULL, tokeny INTEGER NOT NULL,"
            " PRIMARY KEY (instalacja, rok)) WITHOUT ROWID")
        self.db.execute("CREATE INDEX IF NOT EXISTS rok_tokeny ON zgloszenia (rok, tokeny)")

    def zglos(self, instalacja, rok, tokeny):
        """Zapisuje albo nadpisuje wiersz i liczy miejsce w jednej transakcji."""
        with self.lock:
            c = self.db
            c.execute("BEGIN IMMEDIATE")
            try:
                c.execute("INSERT INTO zgloszenia (instalacja, rok, tokeny) VALUES (?, ?, ?) "
                          "ON CONFLICT (instalacja, rok) DO UPDATE SET tokeny = excluded.tokeny",
                          (instalacja, rok, tokeny))
                uczestnicy, wyzej, nizej = c.execute(
                    "SELECT COUNT(*), COALESCE(SUM(tokeny > ?), 0), COALESCE(SUM(tokeny < ?), 0) "
                    "FROM zgloszenia WHERE rok = ?", (tokeny, tokeny, rok)).fetchone()
                c.execute("COMMIT")
            except Exception:
                c.execute("ROLLBACK")
                raise
        return wynik(uczestnicy, wyzej, nizej)


class Limit:
    """Okno przesuwne: najwyżej `ile` zgłoszeń na adres w `okno` sekund. Tylko w pamięci."""

    def __init__(self, ile, okno):
        self.ile, self.okno = ile, okno
        self.lock = threading.Lock()
        self.adresy = {}

    def wolno(self, adres, teraz=None):
        """True, gdy adres mieści się w limicie (i liczy to zapytanie).

        >>> l = Limit(2, 60)
        >>> [l.wolno("a", 0), l.wolno("a", 1), l.wolno("a", 2), l.wolno("b", 2), l.wolno("a", 61)]
        [True, True, False, True, True]
        """
        teraz = time.monotonic() if teraz is None else teraz
        with self.lock:
            if len(self.adresy) > MAKS_ADRESOW_W_PAMIECI:
                self.adresy = {a: q for a, q in self.adresy.items() if q and q[-1] > teraz - self.okno}
            q = self.adresy.setdefault(adres, deque())
            while q and q[0] <= teraz - self.okno:
                q.popleft()
            if len(q) >= self.ile:
                return False
            q.append(teraz)
            return True


def zrob_obsluge(baza, limit, za_proxy):
    class Obsluga(BaseHTTPRequestHandler):
        server_version = "porownanie"
        sys_version = ""
        timeout = 10                     # wolne połączenia nie trzymają wątku w nieskończoność

        def log_message(self, *args):    # żadnych logów zapytań (adresów, ścieżek, treści)
            pass

        def _odpowiedz(self, kod, obiekt, naglowki=()):
            cialo = json.dumps(obiekt, ensure_ascii=False).encode("utf-8")
            self.send_response(kod)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(cialo)))
            self.send_header("Cache-Control", "no-store")
            for k, v in naglowki:
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(cialo)

        def _adres(self):
            ip = self.client_address[0]
            if za_proxy and ip in ("127.0.0.1", "::1"):
                # Za Cloudflare i Apache: prawdziwy adres klienta podaje Cloudflare w CF-Connecting-IP;
                # ostatni wpis X-Forwarded-For to wtedy adres serwera brzegowego Cloudflare.
                cf = self.headers.get("CF-Connecting-IP", "").strip()
                if cf:
                    return cf
                xff = self.headers.get("X-Forwarded-For", "")
                if xff.strip():
                    return xff.split(",")[-1].strip()
            return ip

        def _zla_metoda(self):
            self._odpowiedz(405, {"blad": "Tylko POST /zglos."}, [("Allow", "POST")])

        do_GET = do_PUT = do_DELETE = do_PATCH = do_HEAD = do_OPTIONS = _zla_metoda

        def do_POST(self):
            if self.path != "/zglos":
                return self._odpowiedz(404, {"blad": "Nie ma takiej ścieżki."})
            if not limit.wolno(self._adres()):
                return self._odpowiedz(429, {"blad": "Za dużo zgłoszeń z tego adresu. Spróbuj później."},
                                       [("Retry-After", str(limit.okno))])
            typ = self.headers.get("Content-Type", "").split(";")[0].strip().lower()
            if typ != "application/json":
                return self._odpowiedz(415, {"blad": "Treść ma być application/json."})
            dlugosc = self.headers.get("Content-Length")
            if dlugosc is None or not dlugosc.isdigit():
                return self._odpowiedz(411, {"blad": "Brak Content-Length."})
            if int(dlugosc) > MAKS_CIALO:
                return self._odpowiedz(413, {"blad": "Za duże zgłoszenie."})
            try:
                obj = json.loads(self.rfile.read(int(dlugosc)).decode("utf-8"))
                inst, rok, tok = sprawdz_zgloszenie(obj)
            except ZleDane as e:
                return self._odpowiedz(400, {"blad": str(e)})
            except (ValueError, UnicodeDecodeError):
                return self._odpowiedz(400, {"blad": "To nie jest poprawny JSON."})
            self._odpowiedz(200, baza.zglos(inst, rok, tok))

    return Obsluga


def main(argv=None):
    p = argparse.ArgumentParser(description="Serwer porównania AI Wrapped (POST /zglos, sama liczba tokenów).")
    p.add_argument("--host", default="127.0.0.1", help="adres nasłuchu (domyślnie 127.0.0.1, za proxy)")
    p.add_argument("--port", type=int, default=8913, help="port (0 = wolny, wypisany na starcie)")
    p.add_argument("--baza", required=True, help="plik bazy SQLite (powstanie, gdy go nie ma)")
    p.add_argument("--limit", type=int, default=LIMIT_DOMYSLNY, help="zgłoszeń na IP w oknie (domyślnie 20)")
    p.add_argument("--okno", type=int, default=OKNO_DOMYSLNE, help="okno limitu w sekundach (domyślnie 3600)")
    p.add_argument("--za-proxy", action="store_true",
                   help="IP do limitu z X-Forwarded-For, gdy połączenie przychodzi z 127.0.0.1")
    a = p.parse_args(argv)
    baza = Baza(a.baza)
    serwer = ThreadingHTTPServer((a.host, a.port), zrob_obsluge(baza, Limit(a.limit, a.okno), a.za_proxy))
    serwer.daemon_threads = True
    print("Porównanie słucha na {}:{} (baza {}).".format(a.host, serwer.server_address[1], a.baza), flush=True)
    try:
        serwer.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
