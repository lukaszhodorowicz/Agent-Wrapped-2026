#!/usr/bin/env python3
"""Porównanie z innymi (D-2026-12-18-05): wysyła liczbę tokenów na serwer porównania i zapisuje miejsce.

Wysyła WYŁĄCZNIE trzy pola: losowy numer tej instalacji, rok i liczbę tokenów (dane.tokeny.razem):
  {"instalacja": "<32 znaki hex>", "rok": 2026, "tokeny": 258285561967}
Nic więcej nie opuszcza komputera: ani nazwa użytkownika, ani agenci, ani polecenia.

Bez --zgoda nic nie wysyła, wypisuje jedną linię „Brak zgody: nic nie wysłano.” i kończy się kodem 2.
--zgoda oznacza wyraźne „tak” użytkownika: agent dodaje ją dopiero po nim.
--na-sucho pokazuje dokładnie, co poszłoby na serwer, i niczego nie wysyła (działa bez --zgoda).

Numer instalacji to 32 losowe znaki hex w pliku ~/.config/rok-z-agentem/instalacja (powstaje przy
pierwszym użyciu, uprawnienia 600). Dzięki niemu ponowne zgłoszenie nadpisuje poprzednie, a nie dodaje
nowego uczestnika. Usunięcie pliku = nowy uczestnik.

Wynik (odpowiedź serwera + rok i liczba tokenów) trafia do JSON-a (domyślnie porownanie.json obok --dane),
który bin/zloz_karty.py --porownanie dokłada jako DANE.porownanie.

Adres serwera: --adres, potem zmienna środowiska ROK_Z_AGENTEM_SERWER, potem stała ADRES_SERWERA
(pusta do czasu wdrożenia serwera na VPS; uzupełnij po wdrożeniu).

--cicho: nic na terminalu (stdout ani stderr) przy powodzeniu i przy braku zgody. Linia wyniku, uwagi i „Brak zgody”
(także pokazy --na-sucho) dopisują się do logu ~/.cache/rok-z-agentem/log/porownaj.log (katalog zmienia zmienna
ROK_Z_AGENTEM_LOGI, powstaje sam). Przy błędzie jedna linia „Błąd: …” na stderr (też do logu). Kody wyjścia bez zmian.

Przykłady:
  porownaj.py --dane dane.json                                   # kod 2: brak zgody, nic nie wysyła
  porownaj.py --dane dane.json --na-sucho                        # co by poszło, nic nie wysyła
  porownaj.py --dane dane.json --zgoda                           # wysyła, zapisuje porownanie.json
  porownaj.py --dane dane.json --zgoda --cicho                   # j.w., wynik tylko w logu i w porownanie.json
  porownaj.py --dane dane.json --zgoda --adres http://127.0.0.1:8913 --wyjscie /tmp/p.json

Kody wyjścia: 0 = wysłano (albo pokazano na sucho), 2 = brak zgody albo błąd danych, 3 = błąd serwera lub sieci.
"""

import argparse
import json
import os
import re
import secrets
import sys
import traceback
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path
from urllib.parse import urlparse

ADRES_SERWERA = "https://lukaszhodorowicz.pl/ai-wrapped"   # serwer porównania autora skilla
PLIK_INSTALACJI = Path.home() / ".config" / "rok-z-agentem" / "instalacja"
RE_INSTALACJA = re.compile(r"[0-9a-f]{32}")
POLA_WYNIKU = ("uczestnicy", "miejsce", "procent_wyzej", "top_procent")
TOKENY_MAX = 10 ** 14
LOGI_ZMIENNA = "ROK_Z_AGENTEM_LOGI"
_LOG = None   # plik logu, gdy działa --cicho; None = komunikaty idą na terminal jak zawsze


class Blad(Exception):
    """Błąd danych albo brak zgody: kod 2."""


class BladSerwera(Exception):
    """Serwer albo sieć zawiodły: kod 3."""


def plik_logu(nazwa, srodowisko=None):
    """Plik logu --cicho: <katalog logów>/<nazwa>.log; katalog z ROK_Z_AGENTEM_LOGI albo ~/.cache/rok-z-agentem/log.

    >>> plik_logu("porownaj", {"ROK_Z_AGENTEM_LOGI": "/tmp/logi"}).parts[-2:]
    ('logi', 'porownaj.log')
    >>> plik_logu("porownaj", {}).parts[-4:]
    ('.cache', 'rok-z-agentem', 'log', 'porownaj.log')
    """
    srodowisko = os.environ if srodowisko is None else srodowisko
    katalog = srodowisko.get(LOGI_ZMIENNA) or os.path.join("~", ".cache", "rok-z-agentem", "log")
    return Path(os.path.expanduser(katalog)) / (nazwa + ".log")


def dopisz_do_logu(plik, linie):
    """Dopisuje linie (każda z czasem z przodu) do logu; katalog powstaje sam. Błąd zapisu logu nie psuje przebiegu.

    >>> import tempfile
    >>> p = Path(tempfile.mkdtemp()) / "logi" / "x.log"
    >>> dopisz_do_logu(p, ["Brak zgody: nic nie wysłano."])
    >>> [l.split(" ", 1)[1] for l in p.read_text(encoding="utf-8").splitlines()]
    ['Brak zgody: nic nie wysłano.']
    """
    czas = datetime.now().isoformat(timespec="seconds")
    try:
        plik.parent.mkdir(parents=True, exist_ok=True)
        with open(str(plik), "a", encoding="utf-8") as f:
            for linia in linie:
                f.write("{} {}\n".format(czas, linia))
    except OSError:
        pass


def pisz(tekst, plik=None):
    """Linia dla człowieka: na stdout (albo na `plik`, np. sys.stderr), a z --cicho do logu (na terminal nic)."""
    if _LOG is not None:
        dopisz_do_logu(_LOG, [tekst])
        return
    print(tekst, file=plik)


def blad(linia):
    """Błąd kończący skrypt: jedna linia na stderr także z --cicho (wtedy też do logu)."""
    if _LOG is not None:
        dopisz_do_logu(_LOG, [linia])
    print(linia, file=sys.stderr)


def tresc_zgloszenia(instalacja, rok, tokeny):
    """Dokładne bajty wysyłane na serwer (te same pokazuje --na-sucho).

    >>> tresc_zgloszenia("ab" * 16, 2026, 5)
    b'{"instalacja": "abababababababababababababababab", "rok": 2026, "tokeny": 5}'
    """
    return json.dumps({"instalacja": instalacja, "rok": rok, "tokeny": tokeny}).encode("utf-8")


def tokeny_i_rok(dane):
    """Liczba tokenów (dane.tokeny.razem) i rok z wyniku zbierz_dane.py / polacz_dane.py.

    >>> tokeny_i_rok({"rok": 2026, "tokeny": {"razem": 258285561967}})
    (258285561967, 2026)
    >>> tokeny_i_rok({"rok": 2026, "tokeny": {"razem": 0}})
    Traceback (most recent call last):
    ...
    porownaj.Blad: W danych tokeny.razem musi być liczbą całkowitą od 1 do 100000000000000.
    """
    tok = (dane.get("tokeny") or {}).get("razem")
    rok = dane.get("rok")
    if type(tok) is not int or not 1 <= tok <= TOKENY_MAX:
        raise Blad("W danych tokeny.razem musi być liczbą całkowitą od 1 do {}.".format(TOKENY_MAX))
    if type(rok) is not int:
        raise Blad("W danych brakuje roku (pole rok).")
    return tok, rok


def numer_instalacji(plik):
    """Czyta numer instalacji albo tworzy nowy (32 znaki hex, plik 600). Zwraca (numer, czy_nowy)."""
    plik = Path(plik)
    if plik.exists():
        numer = plik.read_text(encoding="ascii").strip()
        if not RE_INSTALACJA.fullmatch(numer):
            raise Blad("Plik {} nie zawiera numeru instalacji (32 znaki 0-9a-f). Usuń go, a powstanie nowy "
                       "(serwer policzy Cię wtedy jako nowego uczestnika).".format(plik))
        return numer, False
    plik.parent.mkdir(parents=True, exist_ok=True)
    try:
        os.chmod(plik.parent, 0o700)
    except OSError:
        pass
    numer = secrets.token_hex(16)
    fd = os.open(str(plik), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w", encoding="ascii") as f:
        f.write(numer + "\n")
    return numer, True


def adres_zglos(adres):
    """Pełny adres POST: dokleja /zglos, gdy go nie ma.

    >>> adres_zglos("https://p.example.pl/"), adres_zglos("http://127.0.0.1:8913/zglos")
    ('https://p.example.pl/zglos', 'http://127.0.0.1:8913/zglos')
    """
    adres = adres.strip().rstrip("/")
    return adres if adres.endswith("/zglos") else adres + "/zglos"


def sprawdz_wynik(odp):
    """Bierze z odpowiedzi tylko cztery liczby i sprawdza, czy mają sens.

    >>> sprawdz_wynik({"uczestnicy": 121, "miejsce": 4, "procent_wyzej": 96.6, "top_procent": 4, "x": 1})
    {'uczestnicy': 121, 'miejsce': 4, 'procent_wyzej': 96.6, 'top_procent': 4}
    """
    if not isinstance(odp, dict):
        raise BladSerwera("Serwer odpowiedział czymś innym niż obiekt JSON.")
    w = {}
    for k in POLA_WYNIKU:
        v = odp.get(k)
        if isinstance(v, bool) or not isinstance(v, (int, float)):
            raise BladSerwera("W odpowiedzi serwera brakuje liczby {}.".format(k))
        w[k] = v
    if not (isinstance(w["uczestnicy"], int) and isinstance(w["miejsce"], int)
            and 1 <= w["miejsce"] <= w["uczestnicy"]
            and 0 <= w["procent_wyzej"] <= 100 and 0 < w["top_procent"] <= 100):
        raise BladSerwera("Odpowiedź serwera nie ma sensu: {}.".format(w))
    return w


def wyslij(url, cialo, czas=15):
    req = urllib.request.Request(url, data=cialo, method="POST", headers={
        "Content-Type": "application/json", "User-Agent": "rok-z-agentem/1"})
    try:
        with urllib.request.urlopen(req, timeout=czas) as r:
            return json.loads(r.read(4096).decode("utf-8"))
    except urllib.error.HTTPError as e:
        try:
            opis = json.loads(e.read(2048).decode("utf-8")).get("blad", "")
        except (ValueError, AttributeError, UnicodeDecodeError):
            opis = ""
        raise BladSerwera("Serwer odrzucił zgłoszenie (HTTP {}){}".format(e.code, ": " + opis if opis else "."))
    except (urllib.error.URLError, OSError) as e:
        raise BladSerwera("Nie udało się połączyć z {}: {}".format(url, getattr(e, "reason", e)))
    except ValueError:
        raise BladSerwera("Serwer nie odpowiedział JSON-em.")


def main(argv=None):
    p = argparse.ArgumentParser(
        description="Porównanie z innymi: wysyła samą liczbę tokenów i losowy numer instalacji (tylko z --zgoda).")
    p.add_argument("--dane", required=True, help="dane.json z zbierz_dane.py albo dane-polaczone.json z polacz_dane.py")
    p.add_argument("--adres", default=None, help="adres serwera porównania (bez tego: ROK_Z_AGENTEM_SERWER, ADRES_SERWERA)")
    p.add_argument("--zgoda", action="store_true", help="użytkownik zgodził się na porównanie: wyślij")
    p.add_argument("--na-sucho", action="store_true", help="pokaż dokładnie, co poszłoby na serwer, i nic nie wysyłaj")
    p.add_argument("--wyjscie", default=None, help="plik wyniku (domyślnie porownanie.json obok --dane)")
    p.add_argument("--plik-instalacji", default=str(PLIK_INSTALACJI),
                   help="plik z numerem instalacji (domyślnie ~/.config/rok-z-agentem/instalacja)")
    p.add_argument("--cicho", action="store_true",
                   help="nic na terminal przy powodzeniu i przy braku zgody (kody jak dotąd): linia wyniku i uwagi idą do "
                        "logu ~/.cache/rok-z-agentem/log/porownaj.log (katalog zmienia ROK_Z_AGENTEM_LOGI); "
                        "błąd to jedna linia 'Błąd: ...' na stderr")
    a = p.parse_args(argv)
    global _LOG
    _LOG = plik_logu("porownaj") if a.cicho else None
    try:
        return _przebieg(a)
    except Exception as e:
        if _LOG is None:
            raise   # bez --cicho wszystko jak dotąd: ślad stosu na terminalu
        dopisz_do_logu(_LOG, traceback.format_exc().rstrip().splitlines())
        blad("Błąd: {}: {}".format(type(e).__name__, e))
        return 1
    finally:
        _LOG = None


def _przebieg(a):
    try:
        if not a.zgoda and not a.na_sucho:
            pisz("Brak zgody: nic nie wysłano.", sys.stderr)
            return 2
        try:
            with open(a.dane, encoding="utf-8") as f:
                dane = json.load(f)
        except (OSError, ValueError) as e:
            raise Blad("Nie mogę wczytać {}: {}".format(a.dane, e))
        tokeny, rok = tokeny_i_rok(dane)
        adres = a.adres or os.environ.get("ROK_Z_AGENTEM_SERWER") or ADRES_SERWERA
        url = adres_zglos(adres) if adres else ""
        if url and urlparse(url).scheme not in ("http", "https"):
            raise Blad("Adres serwera ma zaczynać się od https:// (albo http:// przy próbie lokalnej): {}".format(adres))
        numer, nowy = numer_instalacji(a.plik_instalacji)
        cialo = tresc_zgloszenia(numer, rok, tokeny)
        if (dane.get("tokeny") or {}).get("kompletne") is False:
            pisz("Uwaga: liczba tokenów jest dolną granicą (tokeny.kompletne = false).", sys.stderr)

        if a.na_sucho:
            pisz("Na sucho: nic nie wysłano.")
            pisz("Adres:  POST {}".format(url or "(nieustawiony: --adres albo ROK_Z_AGENTEM_SERWER)"))
            pisz("Nagłówki: Content-Type: application/json, User-Agent: rok-z-agentem/1")
            pisz("Treść:  {}".format(cialo.decode("utf-8")))
            pisz("Numer instalacji {} w {}.".format("utworzony teraz" if nowy else "z pliku", a.plik_instalacji))
            return 0

        if not url:
            raise Blad("Brak adresu serwera: podaj --adres albo ustaw ROK_Z_AGENTEM_SERWER (serwer nie jest jeszcze "
                       "wdrożony, ADRES_SERWERA w bin/porownaj.py jest pusty).")
        u = urlparse(url)
        if u.scheme == "http" and u.hostname not in ("127.0.0.1", "localhost", "::1"):
            pisz("Uwaga: adres bez https, zgłoszenie idzie otwartym tekstem.", sys.stderr)
        wynik = sprawdz_wynik(wyslij(url, cialo))
        zapis = dict(wersja=1, rok=rok, tokeny=tokeny, **wynik,
                     serwer=adres, zgloszono=datetime.now().astimezone().isoformat(timespec="seconds"))
        wyjscie = Path(a.wyjscie) if a.wyjscie else Path(a.dane).resolve().with_name("porownanie.json")
        wyjscie.write_text(json.dumps(zapis, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    except Blad as e:
        blad("Błąd: {}".format(e))
        return 2
    except BladSerwera as e:
        blad("{}: {}".format("Błąd" if _LOG is not None else "Błąd serwera", e))   # z --cicho zawsze „Błąd: …”
        return 3
    pisz("Wysłano {} tokenów za {}. Uczestników: {}, miejsce: {}, top {}%. Zapisano {}.".format(
        tokeny, rok, wynik["uczestnicy"], wynik["miejsce"], wynik["top_procent"], wyjscie))
    return 0


if __name__ == "__main__":
    sys.exit(main())
