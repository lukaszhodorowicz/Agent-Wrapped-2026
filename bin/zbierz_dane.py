#!/usr/bin/env python3
"""Zbiera liczby do podsumowania roku pracy z agentem AI ("AI Wrapped").

Czyta lokalną historię trzech agentów i zapisuje JSON z liczbami do kart:

  * Claude Code  - ~/.claude/history.jsonl (polecenia) oraz zapisy rozmów
                   ~/.claude/projects/**/*.jsonl (tokeny),
  * Codex        - ~/.codex/history.jsonl (polecenia) oraz najnowszy
                   ~/.codex/state_*.sqlite, tabela threads (tokeny),
  * Antigravity  - ~/.gemini/antigravity/conversation_summaries.db.

Do wyniku trafiają wyłącznie liczby, daty i klucze ze stałych list wpisanych
w skrypt (sekcje powiedzonka_surowe i rodzaj_typ_surowe, patrz niżej). Treść poleceń czyta tylko ten
skrypt, nie jest zapisywana ani wypisywana. Bazy sqlite są otwierane tylko do
odczytu (?immutable=1), pliki historii tylko do odczytu. Skrypt nie zmienia
niczego w katalogu domowym.

Wymagania: Python 3.9+, sama biblioteka standardowa (strefy czasowe z modułu
zoneinfo: potrzebna jest systemowa baza stref, jest na Macu i na Linuksie).

Przykłady:
  python3 zbierz_dane.py                          # bieżący rok, zapis do dane.json
  python3 zbierz_dane.py --rok 2026 --wyjscie -   # wynik na ekran
  python3 zbierz_dane.py --bez-tokenow-claude     # bez wolnego skanu zapisów rozmów
  python3 zbierz_dane.py --agenci claude_code,codex --dni-po-agencie
  python3 zbierz_dane.py --slowa-osobiste-json '{"Pisanie": ["mojnewsletter"]}'   # słowa osobiste do Rodzaju pracy
  python3 - --rok 2026 --wyjscie - < zbierz_dane.py   # przez stdin, np. po ssh
  python3 zbierz_dane.py --rok 2026 --cicho       # nic na terminal, postęp i uwagi do logu

--cicho: przy powodzeniu nic na terminalu (stdout ani stderr), kod 0. Postęp, uwagi i "Zapisano ..." dopisują się do
logu ~/.cache/rok-z-agentem/log/zbierz_dane.log (katalog zmienia zmienna ROK_Z_AGENTEM_LOGI, powstaje sam). Przy błędzie
jedna linia "Błąd: ..." na stderr i ten sam kod co bez --cicho. Wyjątek: z --wyjscie - dane (wynik, nie komunikat) idą
na stdout.

Jak liczone jest co:
  * Dzień = dzień kalendarzowy w strefie --strefa (domyślnie Europe/Warsaw).
  * Polecenie Claude Code = każda linia history.jsonl (także zaczynające się od
    "/"). Codex: każda linia history.jsonl. Antigravity: patrz niżej.
  * Sesja w dniu = liczba różnych identyfikatorów (Claude sessionId, Codex
    session_id, Antigravity conversation_id) z poleceniem w tym dniu, sumowana po
    agentach. "sesje_razem" to liczba różnych identyfikatorów w całym roku
    (sesja trwająca dwa dni liczy się raz), a nie suma dziennych.
  * Tokeny Claude Code = wejście + wyjście + odczyt z pamięci podręcznej + zapis
    do pamięci podręcznej, z dwóch źródeł złożonych bez liczenia dnia dwa razy:
    (1) ~/.claude/stats-cache.json do dnia lastComputedDate włącznie (modelUsage,
    gdy aktywność zaczęła się w badanym roku; w innym razie dailyModelTokens z dni
    roku, bez podziału na rodzaje, oznaczone jako niepełne), (2) zapisy rozmów
    (linie "assistant", message.usage) tylko z dni po lastComputedDate; bez pliku
    statystyk z całego roku. Ta sama odpowiedź (message.id + requestId) bywa
    zapisana wiele razy, także w różnych plikach: liczona jest raz.
    Claude Code usuwa zapisy rozmów po cleanupPeriodDays dniach (settings.json),
    więc dni po lastComputedDate bez zapisu (a z poleceniami) tworzą "lukę":
    tokeny z nich przepadły, wynik jest dolną granicą, "kompletne" = false.
    Szczegóły: tokeny.agenci.claude_code.zrodla i .luka.
  * Tokeny Codexa = suma tokens_used z wątków utworzonych w danym roku.
  * Antigravity: lokalnie nie ma czasu każdego polecenia ani tokenów. Rozmowa
    jest przypisana do dnia last_user_input_time (gdy brak: last_modified_time),
    więc dni Antigravity są przybliżone. Liczbę poleceń w rozmowie bierze się
    z tabeli FTS (user_step_byte_offsets), a gdy rozmowy tam nie ma, szacuje się
    ze współczynnika "poleceń na krok" wyliczonego z rozmów, które w FTS są
    (co najmniej 1 na rozmowę). Szczegóły w polu "uwagi" i "szczegoly".
  * Bieżący rok: dzisiejszy dzień jest niepełny, więc nie wchodzi do oceny
    urlopów i przerw (ale liczy się w poleceniach, sesjach i passie).
  * Urlop = co najmniej 5 dni z rzędu, w których polecenia < 15% typowej liczby
    (mediana dni z poleceniami); dni z zerem między pierwszym dniem a ostatnim
    ocenianym dniem też się liczą.
  * Polecenia z prawdziwym czasem (Claude Code i Codex) a Antigravity (P-9708): dzienne liczby
    Antigravity są szacowane, więc najlepszy dzień, najsłabszy dzień oraz typowa liczba i próg
    urlopu (łącznie z oceną, czy dzień jest poniżej progu) liczą się tylko z poleceń Claude Code i
    Codexa. Antigravity liczy się do tego, czy dzień był aktywny (dni z agentem, passa, pierwszy i
    ostatni dzień, przerwa), do sum poleceń i do udziału agentów. Gdy żaden agent z czasem nie ma
    poleceń, wszystkie te liczby biorą się z sum wszystkich agentów.
  * powiedzonka_surowe (karta Powiedzonka): same liczniki, które da się dodawać
    między komputerami (polacz_dane.py je sumuje, zloz_karty.py składa z nich
    DANE.powiedzonka). Teksty: Claude Code history.jsonl pole display (to, co osoba
    wpisała, wklejki pomija), Codex history.jsonl pole text, Antigravity user_body
    z lokalnej bazy (gdy jest). Z tekstu usuwane są znaczniki wklejeń i obrazków,
    polecenia zaczynające się od "/" i "!" nie wchodzą do analizy. Frazy: całe
    słowa, małe litery, każda fraza także bez polskich znaków, najdłuższe
    dopasowanie wygrywa. Do wyniku trafiają tylko klucze ze stałych list
    (ZWROTY, GRZECZNOSCI, PYTAJACE, rodziny przekleństw i obelg) i liczby.
  * rodzaj_typ_surowe (karty Rodzaj pracy i Typ): ten sam przebieg po tekstach. Liczniki do
    dodawania między komputerami: histogram godzin (24, bez poleceń Antigravity: baza nie ma
    godziny), dni tygodnia (7, poniedziałek = 0), najwcześniejsza minuta doby z poleceniem dla
    każdego dnia (-1 = brak; przy łączeniu minimum), polecenia z wklejką, linie złożone tylko z
    wklejki, polecenia złożone tylko z "dalej", "ok", "okej", "rób", /clear (i /new), /model
    oraz rozmowy (sesje) w kategoriach Rodzaju pracy. Rozmowa trafia do kategorii z największą
    liczbą trafień słów kluczowych (KATEGORIE_RODZAJU, początki słów, małe litery, także bez
    polskich znaków) we wszystkich jej poleceniach; najmniej 2 trafienia, remis albo mniej =
    nieprzypisana. Do rozmów liczą się tylko te z co najmniej jednym poleceniem wziętym do analizy.
    --slowa-osobiste-json dopisuje słowa do kategorii (tylko do liczenia, do wyniku nie trafiają).
"""

import argparse
import collections
import datetime as dt
import json
import os
import re
import sqlite3
import statistics
import sys
import time
import traceback
from pathlib import Path

try:
    from zoneinfo import ZoneInfo
except ImportError:  # Python < 3.9
    ZoneInfo = None

WERSJA = 1
AGENCI = ("claude_code", "codex", "antigravity")
# agenci, którzy zapisują czas każdego polecenia; Antigravity nie, więc jego liczby dzienne są szacowane (P-9708)
AGENCI_Z_CZASEM = ("claude_code", "codex")
UTC = dt.timezone.utc
PROG_URLOPU = 0.15
MIN_DNI_URLOPU = 5


LOGI_ZMIENNA = "ROK_Z_AGENTEM_LOGI"
_LOG = None   # plik logu, gdy działa --cicho; None = komunikaty idą na stderr jak zawsze


def plik_logu(nazwa, srodowisko=None):
    """Plik logu --cicho: <katalog logów>/<nazwa>.log; katalog z ROK_Z_AGENTEM_LOGI albo ~/.cache/rok-z-agentem/log.

    >>> plik_logu("zbierz_dane", {"ROK_Z_AGENTEM_LOGI": "/tmp/logi"}).parts[-2:]
    ('logi', 'zbierz_dane.log')
    >>> plik_logu("zbierz_dane", {}).parts[-4:]
    ('.cache', 'rok-z-agentem', 'log', 'zbierz_dane.log')
    """
    srodowisko = os.environ if srodowisko is None else srodowisko
    katalog = srodowisko.get(LOGI_ZMIENNA) or os.path.join("~", ".cache", "rok-z-agentem", "log")
    return Path(os.path.expanduser(katalog)) / (nazwa + ".log")


def dopisz_do_logu(plik, linie):
    """Dopisuje linie (każda z czasem z przodu) do logu; katalog powstaje sam. Błąd zapisu logu nie psuje przebiegu.

    >>> import tempfile
    >>> p = Path(tempfile.mkdtemp()) / "logi" / "x.log"
    >>> dopisz_do_logu(p, ["pierwsza", "druga"])
    >>> [l.split(" ", 1)[1] for l in p.read_text(encoding="utf-8").splitlines()]
    ['pierwsza', 'druga']
    """
    czas = dt.datetime.now().isoformat(timespec="seconds")
    try:
        plik.parent.mkdir(parents=True, exist_ok=True)
        with open(str(plik), "a", encoding="utf-8") as f:
            for linia in linie:
                f.write("%s %s\n" % (czas, linia))
    except OSError:
        pass


def info(tekst):
    """Komunikat dla człowieka: na stderr, a z --cicho do logu (na terminal nic)."""
    if _LOG is not None:
        dopisz_do_logu(_LOG, [tekst])
        return
    sys.stderr.write(tekst + "\n")
    sys.stderr.flush()


def blad(tekst):
    """Błąd kończący skrypt: jedna linia "Błąd: ..." na stderr także z --cicho (wtedy też do logu)."""
    linia = "Błąd: " + tekst
    if _LOG is not None:
        dopisz_do_logu(_LOG, [linia])
    sys.stderr.write(linia + "\n")
    sys.stderr.flush()


# ----------------------------------------------------------------- czas

_RE_CZAS = re.compile(
    r"^(\d{4})-(\d{2})-(\d{2})[T ](\d{2}):(\d{2}):(\d{2})(?:[.,](\d+))?\s*"
    r"(Z|[+-]\d{2}(?::?\d{2})?)?$"
)


def parsuj_czas(tekst):
    """Tekst daty (ISO z 'Z', ułamkiem o dowolnej długości lub bez) -> datetime z strefą.

    Własny parser, bo fromisoformat z Pythona 3.9 nie zna 'Z' ani ułamków
    o długości innej niż 3 i 6 cyfr. Brak daty albo rok < 1970
    ('0001-01-01 00:00:00+00:00' znaczy "brak") -> None.
    """
    if not tekst or not isinstance(tekst, str):
        return None
    m = _RE_CZAS.match(tekst.strip())
    if not m:
        return None
    rok, mies, dzien, godz, minuta, sek, ulamek, przes = m.groups()
    if int(rok) < 1970:
        return None
    mikro = int((ulamek + "000000")[:6]) if ulamek else 0
    if przes is None or przes == "Z":
        tz = UTC
    else:
        cyfry = przes[1:].replace(":", "")
        delta = dt.timedelta(hours=int(cyfry[:2]), minutes=int(cyfry[2:4] or 0))
        tz = dt.timezone(-delta if przes[0] == "-" else delta)
    try:
        return dt.datetime(int(rok), int(mies), int(dzien), int(godz), int(minuta),
                           int(sek), mikro, tzinfo=tz)
    except ValueError:
        return None


def dzien_z_tekstu(tekst, strefa):
    czas = parsuj_czas(tekst)
    return czas.astimezone(strefa).date() if czas else None


def dzien_z_epoki(sekundy, strefa):
    try:
        return dt.datetime.fromtimestamp(sekundy, strefa).date()
    except (OverflowError, OSError, ValueError, TypeError):
        return None


def czas_z_epoki(sekundy, strefa):
    """Chwila (datetime w strefie) albo None."""
    try:
        return dt.datetime.fromtimestamp(sekundy, strefa)
    except (OverflowError, OSError, ValueError, TypeError):
        return None


def liczba(x):
    return x if isinstance(x, (int, float)) and not isinstance(x, bool) else None


# ------------------------------------------------------- zbiór dzienny

class Dzienne(object):
    """Polecenia i sesje agenta w podziale na dni."""

    def __init__(self):
        self.pol = collections.Counter()
        self.ses = collections.defaultdict(set)
        self.wszystkie_sesje = set()

    def dodaj(self, dzien, sesja, ile=1):
        self.pol[dzien] += ile
        if sesja:
            self.ses[dzien].add(sesja)
            self.wszystkie_sesje.add(sesja)


def sqlite_tylko_do_odczytu(sciezka):
    uri = Path(sciezka).resolve().as_uri() + "?immutable=1"
    return sqlite3.connect(uri, uri=True)


# -------------------------------------------------------- Claude Code

def wczytaj_claude(dom, rok, strefa):
    plik = Path(dom) / ".claude" / "history.jsonl"
    wynik = {"znaleziony": plik.is_file(), "uwagi": []}
    dz = Dzienne()
    if not plik.is_file():
        wynik["uwagi"].append("Nie znaleziono pliku %s." % plik)
        return wynik, dz
    zle = bez_sesji = 0
    with open(str(plik), "rb") as f:
        for linia in f:
            linia = linia.strip()
            if not linia:
                continue
            try:
                j = json.loads(linia)
            except ValueError:
                zle += 1
                continue
            ms = liczba(j.get("timestamp")) if isinstance(j, dict) else None
            if ms is None:
                zle += 1
                continue
            dzien = dzien_z_epoki(ms / 1000.0, strefa)
            if dzien is None or dzien.year != rok:
                continue
            sid = j.get("sessionId")
            if not sid:
                bez_sesji += 1
            dz.dodaj(dzien, sid)
    if zle:
        wynik["uwagi"].append("Pominięto %d uszkodzonych linii w history.jsonl." % zle)
    if bez_sesji:
        wynik["uwagi"].append("%d poleceń bez sessionId liczy się w poleceniach, ale nie w sesjach." % bez_sesji)
    return wynik, dz


def _data_iso(tekst):
    try:
        return dt.date(*[int(x) for x in str(tekst)[:10].split("-")])
    except (ValueError, TypeError):
        return None


def _filtr_dat(rok, od_dnia):
    """Funkcja f(znacznik_ISO, strefa) -> True/False/None: czy dzień lokalny odpowiedzi leży w [max(1.01 roku, od_dnia), 31.12 roku].

    Szybka ścieżka po prefiksie daty UTC (dzień lokalny różni się od UTC najwyżej o 1);
    dokładne przeliczenie tylko dla dni granicznych. None = znacznik nieczytelny.
    """
    dolna = max(dt.date(rok, 1, 1), od_dnia)
    gorna = dt.date(rok, 12, 31)
    jeden = dt.timedelta(days=1)
    d1, d2 = (dolna - jeden).isoformat(), (dolna + jeden).isoformat()
    g1, g2 = (gorna - jeden).isoformat(), (gorna + jeden).isoformat()

    def f(ts, strefa):
        if not isinstance(ts, str) or len(ts) < 10:
            return None
        p = ts[:10]
        if p < d1 or p > g2:
            return False
        if d2 <= p <= g1:
            return True
        d = dzien_z_tekstu(ts, strefa)
        if d is None:
            return None
        return dolna <= d <= gorna
    return f


def _ustawienie_czyszczenia(dom):
    try:
        with open(str(Path(dom) / ".claude" / "settings.json"), "rb") as f:
            v = json.load(f).get("cleanupPeriodDays")
        return v if isinstance(v, int) and not isinstance(v, bool) else None
    except (OSError, ValueError, AttributeError):
        return None


def statystyki_claude(dom, rok, strefa, uwagi):
    """Odczyt ~/.claude/stats-cache.json (tylko liczby). None, gdy pliku nie ma albo nic nie wnosi dla roku.

    Zwraca słownik: pola (wejscie/wyjscie/pamiec_*), bez_rozbicia (tokeny bez podziału na pola),
    sposob, od, do (ostatni dzień objęty plikiem), niepelne, przyczyna.
    """
    plik = Path(dom) / ".claude" / "stats-cache.json"
    if not plik.is_file():
        return None
    try:
        with open(str(plik), "rb") as f:
            s = json.load(f)
    except (OSError, ValueError):
        uwagi.append("Nie udało się odczytać stats-cache.json, pominięto go.")
        return None
    if not isinstance(s, dict):
        return None
    ostatni = _data_iso(s.get("lastComputedDate"))
    kandydaci = []
    czas0 = parsuj_czas(s.get("firstSessionDate"))
    if czas0:
        kandydaci.append(czas0.astimezone(strefa).date())
    for w in (s.get("dailyActivity") or []):
        d = _data_iso(w.get("date")) if isinstance(w, dict) else None
        if d:
            kandydaci.append(d)
    if ostatni is None or not kandydaci:
        uwagi.append("stats-cache.json nie ma czytelnych dat (lastComputedDate / firstSessionDate), pominięto go.")
        return None
    pierwszy = min(kandydaci)
    start, koniec = dt.date(rok, 1, 1), dt.date(rok, 12, 31)
    if ostatni < start or pierwszy > koniec:
        return None  # plik statystyk nie dotyka tego roku
    wynik = {"pola": {"wejscie": 0, "wyjscie": 0, "pamiec_odczyt": 0, "pamiec_zapis": 0},
             "bez_rozbicia": 0, "do": min(ostatni, koniec), "niepelne": False, "przyczyna": None}
    if pierwszy.year == rok and ostatni.year == rok:
        wynik["sposob"] = "modelUsage"
        wynik["od"] = pierwszy
        mapa = (("inputTokens", "wejscie"), ("outputTokens", "wyjscie"),
                ("cacheReadInputTokens", "pamiec_odczyt"), ("cacheCreationInputTokens", "pamiec_zapis"))
        mu = s.get("modelUsage")
        if isinstance(mu, dict):
            for u in mu.values():
                if isinstance(u, dict):
                    for zrodlo, cel in mapa:
                        wynik["pola"][cel] += int(liczba(u.get(zrodlo)) or 0)
        return wynik
    # aktywność zaczęła się przed rokiem albo plik sięga za rok: modelUsage miesza lata
    wynik["sposob"] = "dailyModelTokens"
    wynik["niepelne"] = True
    wynik["przyczyna"] = ("stats-cache.json obejmuje więcej niż badany rok (modelUsage miesza lata), "
                          "użyto dailyModelTokens z dni roku: bez podziału na rodzaje tokenów i tylko od dnia, "
                          "od którego plik je ma.")
    dni = []
    for w in (s.get("dailyModelTokens") or []):
        d = _data_iso(w.get("date")) if isinstance(w, dict) else None
        if d is None or d < start or d > min(ostatni, koniec):
            continue
        tbm = w.get("tokensByModel")
        if isinstance(tbm, dict):
            wynik["bez_rozbicia"] += sum(int(liczba(v) or 0) for v in tbm.values())
            dni.append(d)
    wynik["od"] = min(dni) if dni else None
    return wynik


def tokeny_claude(dom, rok, strefa, pierwszy_dzien=None, do_dnia=None, dz_polecenia=None):
    """Tokeny Claude Code z dwóch źródeł, bez liczenia dnia dwa razy. Zwraca (słownik, uwagi).

    1. stats-cache.json (jeśli jest): do dnia lastComputedDate włącznie (patrz statystyki_claude).
    2. Zapisy rozmów ~/.claude/projects/**/*.jsonl: tylko dni PO lastComputedDate (bez pliku
       statystyk: wszystkie dni roku).
    Dni po lastComputedDate bez żadnego zapisu rozmowy (zapisy usuwa Claude Code po
    cleanupPeriodDays dniach) to "luka": tokeny z nich przepadły. Raportowana, gdy w tych
    dniach były polecenia w history.jsonl.

    pierwszy_dzien: pierwszy dzień z poleceniem (date); do_dnia: ostatni dzień danych;
    dz_polecenia: Dzienne Claude Code (do policzenia poleceń w luce).
    """
    uwagi = []
    korzen = Path(dom) / ".claude" / "projects"
    stat = statystyki_claude(dom, rok, strefa, uwagi)
    odcieto = stat["do"] if stat else None  # zapisy tylko z dni po tej dacie
    if not korzen.is_dir() and stat is None:
        return None, ["Nie znaleziono katalogu %s, tokenów Claude Code nie policzono." % korzen] + uwagi
    od_dnia = (odcieto + dt.timedelta(days=1)) if odcieto else dt.date(rok, 1, 1)
    w_zakresie = _filtr_dat(rok, od_dnia)
    start_ts = dt.datetime.combine(od_dnia if od_dnia.year == rok else dt.date(rok, 1, 1),
                                   dt.time(0, 0), tzinfo=strefa).timestamp()
    pliki = []
    pominiete = 0
    if korzen.is_dir():
        for katalog, _podkatalogi, nazwy in os.walk(str(korzen)):
            for n in nazwy:
                if not n.endswith(".jsonl"):
                    continue
                p = os.path.join(katalog, n)
                try:
                    if os.path.getmtime(p) < start_ts - 86400:
                        pominiete += 1  # ostatni zapis przed początkiem badanego zakresu
                        continue
                except OSError:
                    continue
                pliki.append(p)
    info("Skan tokenów Claude Code: %d plików do przeczytania (%d starszych pominięto)%s."
         % (len(pliki), pominiete,
            ", tylko dni po %s" % odcieto.isoformat() if odcieto else ""))
    t0 = time.time()
    widziane = set()
    suma = {"wejscie": 0, "wyjscie": 0, "pamiec_odczyt": 0, "pamiec_zapis": 0}
    odpowiedzi = zle = bez_czasu = 0
    dni_odp = set()
    pierwsza_lok = None  # najwcześniejszy dzień lokalny odpowiedzi w zakresie
    for i, p in enumerate(pliki, 1):
        if i % 200 == 0:
            info("  ... %d/%d plików, %.0f s" % (i, len(pliki), time.time() - t0))
        try:
            f = open(p, "rb")
        except OSError:
            continue
        with f:
            for linia in f:
                if b'"usage"' not in linia:
                    continue
                try:
                    j = json.loads(linia)
                except ValueError:
                    zle += 1
                    continue
                if not isinstance(j, dict) or j.get("type") != "assistant":
                    continue
                msg = j.get("message")
                u = msg.get("usage") if isinstance(msg, dict) else None
                if not isinstance(u, dict):
                    continue
                mid = msg.get("id")
                if mid:
                    klucz = hash((mid, j.get("requestId") or ""))
                    if klucz in widziane:
                        continue
                    widziane.add(klucz)
                ts = j.get("timestamp")
                w_roku = w_zakresie(ts, strefa)
                if w_roku is None:
                    bez_czasu += 1
                    continue
                if not w_roku:
                    continue
                odpowiedzi += 1
                dni_odp.add(ts[:10])
                if pierwsza_lok is None or ts[:10] <= (pierwsza_lok + dt.timedelta(days=2)).isoformat():
                    d = dzien_z_tekstu(ts, strefa)
                    if d is not None and (pierwsza_lok is None or d < pierwsza_lok):
                        pierwsza_lok = d
                suma["wejscie"] += liczba(u.get("input_tokens")) or 0
                suma["wyjscie"] += liczba(u.get("output_tokens")) or 0
                suma["pamiec_odczyt"] += liczba(u.get("cache_read_input_tokens")) or 0
                suma["pamiec_zapis"] += liczba(u.get("cache_creation_input_tokens")) or 0
    czas = time.time() - t0
    z_zapisow = dict((k, int(v)) for k, v in suma.items())
    z_zapisow_razem = sum(z_zapisow.values())
    wynik = dict(z_zapisow)
    bez_rozbicia = 0
    if stat:
        for k, v in stat["pola"].items():
            wynik[k] += v
        bez_rozbicia = stat["bez_rozbicia"]
    z_pliku_razem = (sum(stat["pola"].values()) + bez_rozbicia) if stat else 0
    wynik["razem"] = sum(wynik[k] for k in ("wejscie", "wyjscie", "pamiec_odczyt", "pamiec_zapis")) + bez_rozbicia
    if bez_rozbicia:
        wynik["bez_rozbicia"] = bez_rozbicia
    wynik["odpowiedzi"] = odpowiedzi
    wynik["pliki"] = len(pliki)
    wynik["czas_skanu_s"] = round(czas, 1)
    wynik["pokrycie"] = {
        "pierwsza_odpowiedz": min(dni_odp) if dni_odp else None,  # data UTC z zapisu
        "ostatnia_odpowiedz": max(dni_odp) if dni_odp else None,
        "dni_z_odpowiedziami": len(dni_odp),
    }
    wynik["zrodla"] = {
        "plik_statystyk": None,
        "zapisy_rozmow": {
            "tylko_dni_po": odcieto.isoformat() if odcieto else None,
            "pierwsza_odpowiedz": pierwsza_lok.isoformat() if pierwsza_lok else None,
            "ostatnia_odpowiedz": max(dni_odp) if dni_odp else None,
            "razem": z_zapisow_razem,
            "odpowiedzi": odpowiedzi,
        },
    }
    if stat:
        wynik["zrodla"]["plik_statystyk"] = {
            "sposob": stat["sposob"],
            "od": stat["od"].isoformat() if stat["od"] else None,
            "do": stat["do"].isoformat(),
            "razem": z_pliku_razem,
            "niepelne": stat["niepelne"],
        }
        if stat["przyczyna"]:
            uwagi.append(stat["przyczyna"])

    # luka: dni po dacie obliczenia statystyk bez zapisu rozmów
    luka = None
    if stat and do_dnia is not None and stat["do"] < do_dnia:
        od_luki = stat["do"] + dt.timedelta(days=1)
        do_luki = (pierwsza_lok - dt.timedelta(days=1)) if pierwsza_lok else do_dnia
        if do_luki >= od_luki:
            pol_w_luce = 0
            if dz_polecenia is not None:
                d = od_luki
                while d <= do_luki:
                    pol_w_luce += dz_polecenia.pol.get(d, 0)
                    d += dt.timedelta(days=1)
            if pol_w_luce > 0:
                luka = {"od": od_luki.isoformat(), "do": do_luki.isoformat(),
                        "dni": (do_luki - od_luki).days + 1,
                        "polecenia_w_luce": pol_w_luce,
                        "cleanupPeriodDays": _ustawienie_czyszczenia(dom)}
    wynik["luka"] = luka
    if luka:
        uwagi.append(
            "Luka w tokenach Claude Code: dni %s do %s (%d dni, %d poleceń) są po dacie obliczenia "
            "stats-cache.json, a zapisy rozmów z nich usunięto (cleanupPeriodDays w settings.json: %s). "
            "Tokeny z tych dni przepadły, suma to dolna granica."
            % (luka["od"], luka["do"], luka["dni"], luka["polecenia_w_luce"],
               luka["cleanupPeriodDays"] if luka["cleanupPeriodDays"] is not None else "brak"))

    if stat:
        pelne = (luka is None) and not stat["niepelne"]
    else:
        pelne = bool(dni_odp)
        if dni_odp and pierwszy_dzien is not None:
            pierwsza = _data_iso(min(dni_odp))
            if (pierwsza - pierwszy_dzien).days > 7:
                pelne = False
                uwagi.append(
                    "Zapisy rozmów Claude Code obejmują tylko część roku: najstarsza odpowiedź z %s, "
                    "a pierwsze polecenie z %s (stare zapisy zapewne zostały usunięte, a pliku "
                    "stats-cache.json nie ma). Tokeny Claude Code to więc dolna granica, a nie suma "
                    "całego roku." % (min(dni_odp), pierwszy_dzien.isoformat()))
        if not dni_odp:
            uwagi.append("W zapisach rozmów nie ma odpowiedzi z roku %d." % rok)
    wynik["pelne_pokrycie"] = pelne
    if zle:
        uwagi.append("Pominięto %d uszkodzonych linii w zapisach rozmów." % zle)
    if bez_czasu:
        uwagi.append("Pominięto %d odpowiedzi bez czytelnego znacznika czasu." % bez_czasu)
    return wynik, uwagi



# --------------------------------------------------------------- Codex

def wczytaj_codex(dom, rok, strefa):
    plik = Path(dom) / ".codex" / "history.jsonl"
    wynik = {"znaleziony": plik.is_file(), "uwagi": []}
    dz = Dzienne()
    if not plik.is_file():
        wynik["uwagi"].append("Nie znaleziono pliku %s." % plik)
        return wynik, dz
    zle = 0
    with open(str(plik), "rb") as f:
        for linia in f:
            linia = linia.strip()
            if not linia:
                continue
            try:
                j = json.loads(linia)
            except ValueError:
                zle += 1
                continue
            ts = liczba(j.get("ts")) if isinstance(j, dict) else None
            if ts is None:
                zle += 1
                continue
            if ts > 1e11:  # milisekundy
                ts = ts / 1000.0
            dzien = dzien_z_epoki(ts, strefa)
            if dzien is None or dzien.year != rok:
                continue
            dz.dodaj(dzien, j.get("session_id"))
    if zle:
        wynik["uwagi"].append("Pominięto %d uszkodzonych linii w history.jsonl Codexa." % zle)
    return wynik, dz


def tokeny_codex(dom, rok, strefa):
    """Zwraca (słownik {razem, watki} albo None, uwagi)."""
    katalog = Path(dom) / ".codex"
    kandydaci = []
    if katalog.is_dir():
        for p in katalog.glob("state_*.sqlite"):
            m = re.match(r"^state_(\d+)\.sqlite$", p.name)
            if m:
                kandydaci.append((int(m.group(1)), p))
    if not kandydaci:
        return None, ["Nie znaleziono bazy state_*.sqlite w %s, tokenów Codexa nie policzono." % katalog]
    kandydaci.sort()
    baza = kandydaci[-1][1]
    od = dt.datetime(rok, 1, 1, tzinfo=strefa).timestamp()
    do = dt.datetime(rok + 1, 1, 1, tzinfo=strefa).timestamp()
    try:
        con = sqlite_tylko_do_odczytu(baza)
        try:
            kolumny = [r[1] for r in con.execute("PRAGMA table_info(threads)")]
            if "created_at" not in kolumny or "tokens_used" not in kolumny:
                return None, ["Baza %s nie ma tabeli threads z kolumnami created_at i tokens_used." % baza.name]
            n, s = con.execute(
                "SELECT COUNT(*), COALESCE(SUM(tokens_used), 0) FROM threads "
                "WHERE created_at >= ? AND created_at < ?", (od, do)).fetchone()
        finally:
            con.close()
    except sqlite3.Error as e:
        return None, ["Nie udało się odczytać %s: %s" % (baza.name, e)]
    return {"razem": int(s), "watki": int(n)}, []


# --------------------------------------------------------- Antigravity

def _policz_pary(blob):
    """Liczba wpisów w user_step_byte_offsets (JSON: [[krok, przesunięcie], ...])."""
    if blob is None:
        return 0
    try:
        tekst = blob.decode("utf-8", "replace") if isinstance(blob, (bytes, bytearray)) else str(blob)
        if not tekst.strip():
            return 0
        lista = json.loads(tekst)
    except ValueError:
        return 0
    return len(lista) if isinstance(lista, list) else 0


def wczytaj_antigravity(dom, rok, strefa):
    plik = Path(dom) / ".gemini" / "antigravity" / "conversation_summaries.db"
    wynik = {"znaleziony": plik.is_file(), "uwagi": [], "szczegoly": {}}
    dz = Dzienne()
    if not plik.is_file():
        wynik["uwagi"].append("Nie znaleziono pliku %s." % plik)
        return wynik, dz
    try:
        con = sqlite_tylko_do_odczytu(plik)
    except sqlite3.Error as e:
        wynik["uwagi"].append("Nie udało się otworzyć bazy Antigravity: %s" % e)
        return wynik, dz
    try:
        try:
            rozmowy = con.execute(
                "SELECT conversation_id, step_count, last_modified_time, last_user_input_time "
                "FROM conversation_summaries").fetchall()
        except sqlite3.Error as e:
            wynik["uwagi"].append("Baza Antigravity nie ma oczekiwanej tabeli conversation_summaries: %s" % e)
            return wynik, dz
        # Liczba poleceń z FTS: wpis na każde polecenie użytkownika, rozmowa może mieć kilka chunków.
        fts_polecenia = collections.defaultdict(int)
        fts_kroki = {}
        fts_ok = False
        try:
            for cid, chunk, kroki, blob in con.execute(
                    "SELECT conversation_id, chunk_index, step_count, user_step_byte_offsets "
                    "FROM conversations_fts"):
                fts_ok = True
                if chunk == -1:
                    fts_kroki[cid] = kroki if isinstance(kroki, int) else 0
                else:
                    fts_polecenia[cid] += _policz_pary(blob)
        except sqlite3.Error as e:
            wynik["uwagi"].append("Tabeli FTS Antigravity nie dało się odczytać (%s), polecenia oszacowano z liczby kroków." % e)
    finally:
        con.close()

    # współczynnik "poleceń na krok" z rozmów, które mają dane w FTS
    probka_pol = sum(fts_polecenia[c] for c in fts_kroki if fts_kroki[c] > 0)
    probka_krokow = sum(k for k in fts_kroki.values() if k > 0)
    probka_rozmow = sum(1 for k in fts_kroki.values() if k > 0)
    wspolczynnik = (probka_pol / float(probka_krokow)) if probka_rozmow >= 20 and probka_krokow else 0.0

    dokladnych = szacowanych = bez_czasu = poza_rokiem = 0
    dolna = 0
    for cid, kroki, lmt, lui in rozmowy:
        dzien = dzien_z_tekstu(lui, strefa) or dzien_z_tekstu(lmt, strefa)
        if dzien is None:
            bez_czasu += 1
            continue
        if dzien.year != rok:
            poza_rokiem += 1
            continue
        kroki = kroki if isinstance(kroki, int) else 0
        if fts_polecenia.get(cid, 0) > 0:
            n = fts_polecenia[cid]
            dokladnych += 1
        else:
            n = max(1, int(round(wspolczynnik * kroki)))
            szacowanych += 1
        dolna += 1
        dz.dodaj(dzien, cid, n)

    wynik["szczegoly"] = {
        "rozmow_w_roku": dokladnych + szacowanych,
        "rozmow_z_dokladna_liczba": dokladnych,
        "rozmow_z_szacunkiem": szacowanych,
        "rozmow_bez_zadnej_daty": bez_czasu,
        "wspolczynnik_polecen_na_krok": round(wspolczynnik, 4),
        "rozmow_w_probce_wspolczynnika": probka_rozmow,
        "polecenia_dolna_granica": dolna,
    }
    wynik["uwagi"].append(
        "Antigravity nie zapisuje czasu każdego polecenia: rozmowa jest przypisana do dnia "
        "ostatniego polecenia (gdy brak: ostatniej zmiany), więc dni Antigravity są przybliżone.")
    if szacowanych:
        if wspolczynnik > 0:
            opis = ("Liczba poleceń w %d z %d rozmów jest szacunkiem: kroki rozmowy razy %.3f polecenia na krok "
                    "(współczynnik z %d rozmów, które mają dokładne dane w FTS), co najmniej 1 na rozmowę."
                    % (szacowanych, dokladnych + szacowanych, wspolczynnik, probka_rozmow))
        else:
            opis = ("Liczba poleceń w %d z %d rozmów jest dolną granicą: 1 polecenie na rozmowę "
                    "(w FTS za mało rozmów, by wyliczyć współczynnik)." % (szacowanych, dokladnych + szacowanych))
        wynik["uwagi"].append(opis)
        wynik["uwagi"].append("Dolna granica poleceń Antigravity (1 na rozmowę z datą): %d." % dolna)
    if bez_czasu:
        wynik["uwagi"].append("%d rozmów bez żadnej daty pominięto." % bez_czasu)
    wynik["uwagi"].append("Tokenów Antigravity nie ma w lokalnych danych, więc ich nie policzono.")
    return wynik, dz


# ------------------------------------------------------------ składanie

def lata_dni(rok):
    start = dt.date(rok, 1, 1)
    n = (dt.date(rok + 1, 1, 1) - start).days
    return start, n


def zloz_dzienne(listy_dzienne, start, n):
    pol = [0] * n
    ses = [0] * n
    for dz in listy_dzienne:
        for d, c in dz.pol.items():
            i = (d - start).days
            if 0 <= i < n:
                pol[i] += c
        for d, s in dz.ses.items():
            i = (d - start).days
            if 0 <= i < n:
                ses[i] += len(s)
    return pol, ses


def _obiekt_dnia(start, i, **pola):
    d = {"data": (start + dt.timedelta(days=i)).isoformat()}
    d.update(pola)
    return d


def _ciagi(warunek, od, do):
    """Maksymalne ciągi indeksów [od, do], dla których warunek(i) jest prawdą: lista (a, b)."""
    wynik = []
    a = None
    for i in range(od, do + 1):
        if warunek(i):
            if a is None:
                a = i
        elif a is not None:
            wynik.append((a, i - 1))
            a = None
    if a is not None:
        wynik.append((a, do))
    return wynik


def _zakres(start, a, b):
    return {"dni": b - a + 1, "od": (start + dt.timedelta(days=a)).isoformat(),
            "do": (start + dt.timedelta(days=b)).isoformat()}


def _calkowita(x):
    return int(x) if float(x) == int(x) else x


def licz_kalendarz(pol, ses, start, idx_do, idx_oceny, pol_dokladne=None):
    """pol, ses: listy na dni roku (wszyscy agenci); idx_do: indeks do_dnia; idx_oceny: ostatni dzień oceniany
    jako zakończony; pol_dokladne: polecenia na dni roku tylko agentów z prawdziwym czasem (Claude Code i Codex).

    Antigravity nie zapisuje czasu poleceń, jego liczby dzienne są szacowane (P-9708). Dlatego z `pol` (wszyscy
    agenci) liczą się: dni z agentem, passa, pierwszy i ostatni dzień, przerwa, sumy. Z `pol_dokladne` liczą się
    najlepszy dzień, najsłabszy dzień (tylko dni z prawdziwym poleceniem), typowa liczba (mediana tych dni) i
    próg urlopu razem z oceną, czy dzień jest poniżej progu. Bez `pol_dokladne` (albo gdy jest same zera)
    wszystko liczy się z `pol`.

    Dzień 3: Antigravity ma 500 poleceń (szacunek), dzień 6: tylko Antigravity (40), dzień 8: rekord Claude Code.

    >>> start = dt.date(2026, 1, 1)
    >>> dokl = [10, 12, 8, 11, 9, 10, 0, 7, 14, 10]
    >>> ag = [0, 0, 0, 500, 0, 0, 40, 0, 0, 0]
    >>> pol = [a + b for a, b in zip(dokl, ag)]
    >>> kal = licz_kalendarz(pol, [0] * 10, start, 9, 9, dokl)
    >>> kal["najlepszy_dzien"]
    {'data': '2026-01-09', 'polecenia': 14}
    >>> kal["najslabszy_dzien"]
    {'data': '2026-01-08', 'polecenia': 7}
    >>> kal["dni_z_agentem"], kal["najdluzsza_passa"]["dni"], kal["polecenia_razem"]
    (10, 10, 631)
    >>> kal["typowa_liczba_polecen"]
    10
    >>> stary = licz_kalendarz(pol, [0] * 10, start, 9, 9)
    >>> stary["najlepszy_dzien"]
    {'data': '2026-01-04', 'polecenia': 511}

    Dni 10-14 prawie bez poleceń Claude Code (po 1); w dniu 12 Antigravity ma 400 poleceń (szacunek). Z szacunkiem
    ten dzień przerywa urlop, bez szacunku urlop trwa pięć dni, a dzień nadal liczy się do passy:

    >>> dokl = [100] * 10 + [1] * 5 + [100] * 5
    >>> pol = list(dokl)
    >>> pol[12] += 400
    >>> kal = licz_kalendarz(pol, [0] * 20, start, 19, 19, dokl)
    >>> [(u["od"], u["do"], u["dni"]) for u in kal["urlopy"]]
    [('2026-01-11', '2026-01-15', 5)]
    >>> kal["najdluzsza_passa"]["dni"]
    20
    >>> licz_kalendarz(pol, [0] * 20, start, 19, 19)["urlopy"]
    []

    Bez agentów z czasem (same zera) liczby biorą się ze wszystkich agentów:

    >>> licz_kalendarz([0, 5, 9], [0] * 3, start, 2, 2, [0, 0, 0])["najlepszy_dzien"]
    {'data': '2026-01-03', 'polecenia': 9}
    """
    if pol_dokladne is None or not any(v > 0 for v in pol_dokladne):
        pol_dokladne = pol
    aktywne = [i for i in range(len(pol)) if pol[i] > 0]
    aktywne_dokl = [i for i in range(len(pol_dokladne)) if pol_dokladne[i] > 0]
    razem = sum(pol)
    kal = {
        "dni_z_agentem": len(aktywne),
        "pierwszy_dzien": None, "ostatni_dzien": None,
        "najdluzsza_passa": {"dni": 0, "od": None, "do": None},
        "najlepszy_dzien": None, "najslabszy_dzien": None, "rekord_sesji": None,
        "typowa_liczba_polecen": 0, "urlopy": [],
        "najdluzsza_przerwa": {"dni": 0, "od": None, "do": None},
        "polecenia_razem": razem, "sesje_razem": None,
        "srednio_polecen_dziennie": 0, "srednio_sesji_dziennie": 0,
    }
    if not aktywne:
        return kal
    kal["pierwszy_dzien"] = (start + dt.timedelta(days=aktywne[0])).isoformat()
    kal["ostatni_dzien"] = (start + dt.timedelta(days=aktywne[-1])).isoformat()
    # passa: najdłuższy ciąg dni z poleceniem (przy remisie wcześniejsza)
    ciagi = _ciagi(lambda i: pol[i] > 0, aktywne[0], idx_do)
    a, b = max(ciagi, key=lambda ab: (ab[1] - ab[0], -ab[0]))
    kal["najdluzsza_passa"] = _zakres(start, a, b)
    # najlepszy / najsłabszy dzień (przy remisie wcześniejszy): tylko polecenia z prawdziwym czasem
    naj = min(aktywne_dokl, key=lambda i: (-pol_dokladne[i], i))
    kal["najlepszy_dzien"] = _obiekt_dnia(start, naj, polecenia=pol_dokladne[naj])
    sl = min(aktywne_dokl, key=lambda i: (pol_dokladne[i], i))
    kal["najslabszy_dzien"] = _obiekt_dnia(start, sl, polecenia=pol_dokladne[sl])
    rs = min(aktywne, key=lambda i: (-ses[i], i))
    kal["rekord_sesji"] = _obiekt_dnia(start, rs, sesje=ses[rs])
    typowa = statistics.median([pol_dokladne[i] for i in aktywne_dokl])
    kal["typowa_liczba_polecen"] = _calkowita(typowa)
    kal["srednio_polecen_dziennie"] = round(razem / float(len(aktywne)), 1)
    kal["srednio_sesji_dziennie"] = round(sum(ses[i] for i in aktywne) / float(len(aktywne)), 1)
    # urlopy i przerwa: od pierwszego dnia do ostatniego zakończonego dnia
    od, do = aktywne[0], idx_oceny
    if do >= od:
        prog = PROG_URLOPU * typowa
        for a, b in _ciagi(lambda i: pol_dokladne[i] < prog, od, do):
            if b - a + 1 >= MIN_DNI_URLOPU:
                u = _zakres(start, a, b)
                u["polecenia"] = sum(pol[a:b + 1])
                kal["urlopy"].append(u)
        zera = _ciagi(lambda i: pol[i] == 0, od, do)
        if zera:
            a, b = max(zera, key=lambda ab: (ab[1] - ab[0], -ab[0]))
            kal["najdluzsza_przerwa"] = _zakres(start, a, b)
    return kal


def procenty(polecenia):
    """Procenty całkowite sumujące się dokładnie do 100 (metoda największych reszt). Suma 0 -> same zera."""
    razem = sum(polecenia.values())
    if razem <= 0:
        return dict((k, 0) for k in polecenia)
    podloga = {}
    reszty = []
    for k, v in polecenia.items():
        p = v * 100.0 / razem
        podloga[k] = int(p)
        reszty.append((p - int(p), v, k))
    brak = 100 - sum(podloga.values())
    reszty.sort(key=lambda t: (-t[0], -t[1], t[2]))
    for _, _, k in reszty[:brak]:
        podloga[k] += 1
    return podloga


def formatuj_json(dane):
    tekst = json.dumps(dane, ensure_ascii=False, indent=2)
    # tablice liczb w jednej linii (dni.polecenia, dni.sesje)
    return re.sub(
        r"\[\s*(-?\d+(?:\s*,\s*-?\d+)*)\s*\]",
        lambda m: "[" + ", ".join(x.strip() for x in m.group(1).split(",")) + "]",
        tekst)


# ---------------------------------------------------------- Powiedzonka
#
# Karta Powiedzonka liczy, jak osoba pisze do agenta. Treść poleceń czyta tylko ten
# skrypt; do wyniku (powiedzonka_surowe) trafiają wyłącznie liczby i KLUCZE ZE STAŁYCH
# LIST poniżej, nigdy słowa wyłowione z cudzych poleceń (karta idzie do sieci, a w
# poleceniach są nazwiska klientów). Listy są wpisane tutaj, bo skrypt ma działać sam,
# puszczony przez stdin na innym komputerze.

POWIEDZONKA_WERSJA = 1
MAKS_DLUGOSC = 5000  # dłuższe polecenia trafiają do jednego koszyka "5001+"

_OGONKI = str.maketrans("ąćęłńóśźż", "acelnoszz")
# Przekleństwa i obelgi liczymy po zamianie polskich znaków oprócz "ł": "pierdoły" (łagodne) nie
# może zlać się z "pierdolą".
_OGONKI_BEZ_L = str.maketrans("ąćęńóśźż", "acenoszz")


def bez_ogonkow(tekst):
    return tekst.translate(_OGONKI)


# Powiedzonka: wtrącenia, reakcje i nawyki mowy (bez słów poleceń, czyli czasowników w trybie
# rozkazującym, którymi zleca się zadanie: sprawdź, przeczytaj, zrób, napisz, "czy możesz zrobić";
# bez słów funkcyjnych w rodzaju i, w, to, się, na, że; bez przekleństw i obelg). Każda fraza jest
# liczona też bez polskich znaków i trafia do wyniku w formie z polskimi znakami.
ZWROTY = (
    # reakcje i wtrącenia
    "ok", "okej", "okay", "dobra", "dobrze", "super", "świetnie", "fajnie", "spoko", "jasne",
    "rozumiem", "nie rozumiem", "nie wiem", "hmm", "aha", "wow", "ups", "brawo",
    "dzięki", "proszę", "no ale", "no dobra", "no to", "no i", "nie no", "w sumie", "w zasadzie",
    "w ogóle", "po prostu", "chyba", "raczej", "oczywiście", "naprawdę", "dokładnie", "właśnie",
    "zresztą", "przecież", "trochę", "wreszcie", "w końcu", "tak naprawdę", "innymi słowy",
    "to znaczy", "czyli", "a więc", "słuchaj", "wiesz co", "niestety", "na szczęście", "jakoś",
    "i tak dalej", "itd", "i tak", "i co", "i jak", "a co", "a jak", "a teraz", "a potem",
    "a jeszcze", "a może", "i potem", "i jeszcze",
    # kolejność i tempo
    "dalej", "od razu", "od nowa", "od początku", "krok po kroku", "po kolei", "jeszcze raz",
    "jeszcze jedno", "znowu", "ponownie", "na razie", "najpierw", "potem", "później", "zaraz",
    "natychmiast", "szybko", "szybciej", "powoli", "na końcu", "na początku", "tym razem",
    "tak samo", "tak jak", "jedziemy", "lecimy",
    # pytania
    "co to znaczy", "o co chodzi", "o co ci chodzi", "co to jest", "jak to działa",
    "jak to zrobić", "jak zrobić", "jak myślisz", "co myślisz", "co dalej", "co teraz",
    "co z tym", "co z tego", "dlaczego", "czemu", "po co",
    "czy mogę", "czy da się", "czy można", "czy to", "chodzi mi o", "mam na myśli",
    # początek zdania i oceny
    "jeżeli chodzi o", "jeśli chodzi o", "w sprawie", "w kwestii", "w takim razie",
    "jeżeli tak", "jeżeli nie", "jeśli tak", "jeśli nie", "załóżmy", "na przykład",
    "nie działa", "gotowe", "zgadza się", "tak jest", "wygląda dobrze",
)

# Grzeczności: "dziękuję" i "przepraszam" są tylko tutaj (nie w ZWROTY), reszta jest w obu listach.
GRZECZNOSCI = ("super", "dzięki", "dziękuję", "proszę", "przepraszam", "brawo")

# Frazy pytające (jednoznacznie pytają, dlatego nie ma tu samych "gdzie", "kiedy", "ile", "jak").
# Wszystkie są też w ZWROTY (zliczane osobno do pola pytajace).
PYTAJACE = (
    "co to znaczy", "o co chodzi", "o co ci chodzi", "co to jest", "dlaczego", "czemu", "po co",
    "jak to działa", "jak to zrobić", "jak zrobić", "jak myślisz", "co myślisz",
    "co dalej", "co teraz", "co z tym", "co z tego", "czy da się", "czy można",
)

# Słowa, od których może zaczynać się polecenie, poza frazami z ZWROTY, GRZECZNOSCI i PYTAJACE.
# Bez jednoliterowych spójników ("a", "i"): nie są powiedzonkiem.
POCZATKI_DODATKOWE = ("co to",)

# Rodziny przekleństw i obelg: identyfikator rodziny i wzorzec całego słowa (po zamianie
# polskich znaków na zwykłe, oprócz ł). Łagodnych słów (kurde, kurczę, cholera, pierdoły) nie liczymy.
_PRZ = "(?:s|z|za|po|wy|roz|prze|od|do|u|na|ob|pod|nad|przy)?"
PRZEKLENSTWA = (
    ("kurwa", r"kurw\w*|kurew\w*"),
    ("chuj", r"(?:ch|h)u+j\w*"),
    ("pierdolic", _PRZ + r"pierd(?:ol|al)\w*"),
    ("jebac", _PRZ + r"w?jeb(?:a|n|i|ie|ia|al|la|lo|ly|li)\w*"),
    ("pizda", _PRZ + r"pizd\w*"),
    ("skurwysyn", r"skurw\w*"),
)
OBELGI = (
    ("debil", r"debil(?:a|u|owi|em|e|i|ow|om|ami|ach|ka|ki|ke|ce)?"),
    ("idiota", r"idio(?:ta|to|ty|te|cie|ci|tow|tom|tami|tach|tka|tki|tke|tce|tek)"),
    ("kretyn", r"kretyn(?:a|ie|owi|em|u|i|y|ow|om|ami|ach|ka|ki|ke|ce)?"),
    ("duren", r"duren|durni(?:a|u|owi|em|e|ow|om|ami|ach)?"),
    ("matol", r"mato[łl](?:a|e|owi|em|y|ow|om|ami|ach)?"),
    ("imbecyl", r"imbecyl(?:a|u|owi|em|e|i|ow|om|ami|ach|ka|ki|ke|ce)?"),
)

# Znacznik wklejenia albo obrazka w tekście polecenia: [Pasted text #1 +20 lines], [Image #1].
RE_ZNACZNIK = re.compile(r"\[(?:\.\.\.)?[A-Za-z][A-Za-z ]{2,30} #\d+[^\]\n]{0,40}\]")
RE_SLOWO = re.compile(r"\w+")
RE_ODSTEP = re.compile(r"[ \t\u00a0]+")
RE_PODEJRZANE = re.compile(
    "kurw|kurew|huj|pierd|pizd|jeb|skurw|debil|idiot|kretyn|duren|durni|mato[łl]|imbecyl")


def _mapa_fraz(listy):
    """Forma tekstu (z polskimi znakami i bez) -> fraza kanoniczna (z polskimi znakami)."""
    mapa = {}
    for lista in listy:
        for kanon in lista:
            for forma in (kanon, bez_ogonkow(kanon)):
                if mapa.setdefault(forma, kanon) != kanon:
                    raise ValueError("Dwie frazy mają tę samą formę bez polskich znaków: %r" % forma)
    return mapa


MAPA_FRAZ = _mapa_fraz((ZWROTY, GRZECZNOSCI, PYTAJACE))
MAPA_POCZATKOW = _mapa_fraz((ZWROTY, GRZECZNOSCI, PYTAJACE, POCZATKI_DODATKOWE))
PIERWSZE_SLOWA = frozenset(f.split(" ")[0] for f in MAPA_FRAZ)
PIERWSZE_SLOWA_POCZ = frozenset(f.split(" ")[0] for f in MAPA_POCZATKOW)
MAKS_SLOW = max(len(f.split(" ")) for f in MAPA_POCZATKOW)
RE_RODZINY = re.compile("|".join(
    "(?P<%s>%s)" % (nazwa, wzor) for nazwa, wzor in PRZEKLENSTWA + OBELGI))
IDY_PRZEKLENSTW = frozenset(n for n, _ in PRZEKLENSTWA)
ZBIOR_ZWROTOW = frozenset(ZWROTY)
ZBIOR_GRZECZNOSCI = frozenset(GRZECZNOSCI)
ZBIOR_PYTAJACYCH = frozenset(PYTAJACE)


def _kandydaci(tekst, slowa, mapa, pierwsze, tylko_pierwsze=False):
    """Wszystkie dopasowania fraz do słów: lista (liczba znaków, od, do, fraza kanoniczna).

    Całe słowa; słowa frazy mogą dzielić tylko spacje i tabulatory (przecinek, kropka,
    nowa linia rozdzielają frazę).
    """
    wynik = []
    n = len(slowa)
    for i in (range(min(n, 1)) if tylko_pierwsze else range(n)):
        if slowa[i][2] not in pierwsze:
            continue
        fraza = slowa[i][2]
        j = i
        while True:
            kanon = mapa.get(fraza)
            if kanon is not None:
                wynik.append((len(fraza), i, j, kanon))
            if j + 1 >= n or j - i + 1 >= MAKS_SLOW:
                break
            przerwa = tekst[slowa[j][1]:slowa[j + 1][0]]
            if not RE_ODSTEP.fullmatch(przerwa):
                break
            j += 1
            fraza = fraza + " " + slowa[j][2]
    return wynik


def _bez_nakladania(kandydaci, ile_slow):
    """Najdłuższe dopasowanie wygrywa: lista wybranych fraz kanonicznych bez nakładania się słów."""
    zajete = [False] * ile_slow
    wybrane = []
    for _dl, od, do, kanon in sorted(kandydaci, key=lambda k: (-k[0], k[1])):
        if any(zajete[od:do + 1]):
            continue
        for x in range(od, do + 1):
            zajete[x] = True
        wybrane.append(kanon)
    return wybrane


class LicznikPowiedzonek(object):
    """Liczniki jednej osoby z jednego komputera. Wszystko da się dodawać między komputerami."""

    def __init__(self, n_dni):
        self.polecenia = 0
        self.po_dniach = [0] * n_dni
        self.pytania = 0
        self.caps = 0
        self.dlugosci = collections.Counter()
        self.zwroty = collections.Counter()
        self.grzecznosci = collections.Counter()
        self.pytajace = collections.Counter()
        self.poczatki = collections.Counter()
        self.przeklenstwa = collections.Counter()
        self.obelgi = collections.Counter()
        self.pominiete = collections.Counter()

    def dodaj(self, idx_dnia, surowy):
        """Jedno polecenie wpisane przez osobę. Treść jest tylko czytana, do liczników trafiają liczby."""
        t = RE_ZNACZNIK.sub(" ", surowy).strip()
        if not t:
            self.pominiete["puste"] += 1
            return
        if t[0] == "/":
            self.pominiete["ukosnik"] += 1
            return
        if t[0] == "!":
            self.pominiete["wykrzyknik"] += 1
            return
        self.polecenia += 1
        self.po_dniach[idx_dnia] += 1
        dl = len(t)
        self.dlugosci[dl if dl <= MAKS_DLUGOSC else MAKS_DLUGOSC + 1] += 1
        if "?" in t:
            self.pytania += 1
        litery = [c for c in t if c.isalpha()]
        if len(litery) >= 10 and 5 * sum(1 for c in litery if c.isupper()) >= 4 * len(litery):
            self.caps += 1
        maly = t.lower()
        slowa = [(m.start(), m.end(), m.group()) for m in RE_SLOWO.finditer(maly)]
        if not slowa:
            return
        if any(s[2] in PIERWSZE_SLOWA for s in slowa):
            for kanon in _bez_nakladania(_kandydaci(maly, slowa, MAPA_FRAZ, PIERWSZE_SLOWA), len(slowa)):
                if kanon in ZBIOR_ZWROTOW:
                    self.zwroty[kanon] += 1
                if kanon in ZBIOR_GRZECZNOSCI:
                    self.grzecznosci[kanon] += 1
                if kanon in ZBIOR_PYTAJACYCH:
                    self.pytajace[kanon] += 1
        if slowa[0][2] in PIERWSZE_SLOWA_POCZ:
            poczatek = _kandydaci(maly, slowa, MAPA_POCZATKOW, PIERWSZE_SLOWA_POCZ, True)
            if poczatek:
                self.poczatki[max(poczatek, key=lambda k: (k[0], k[2]))[3]] += 1
        zwykly = maly.translate(_OGONKI_BEZ_L)
        if RE_PODEJRZANE.search(zwykly):
            for slowo in RE_SLOWO.findall(zwykly):
                m = RE_RODZINY.fullmatch(slowo)
                if m:
                    (self.przeklenstwa if m.lastgroup in IDY_PRZEKLENSTW else self.obelgi)[m.lastgroup] += 1


def sortuj_licznik(licznik):
    """Słownik klucz -> liczba (>0), malejąco po liczbie, przy remisie alfabetycznie."""
    return collections.OrderedDict(
        sorted(((k, int(v)) for k, v in licznik.items() if v > 0), key=lambda kv: (-kv[1], kv[0])))


# ------------------------------------------------- Rodzaj pracy i Typ
#
# Karty Rodzaj pracy i Typ liczą z tych samych tekstów poleceń co Powiedzonki, w tym samym przebiegu.
# Do wyniku (rodzaj_typ_surowe) trafiają same liczniki, które da się dodawać między komputerami:
# histogram godzin, dni tygodnia, minuty pierwszego polecenia dnia, liczniki do cech i liczby
# rozmów (sesji) w kategoriach. Rozmowa trafia do kategorii z największą liczbą trafień słów
# kluczowych we wszystkich jej poleceniach (najmniej 2 trafienia, remis albo mniej = nieprzypisana).
# Słowa kluczowe i słowa osobiste (--slowa-osobiste-json) czyta tylko ten skrypt: do wyniku idą
# identyfikatory kategorii i liczby, nigdy słowa.

RODZAJ_TYP_WERSJA = 1
MIN_TRAFIEN_KATEGORII = 2

# (id, nazwa na karcie, słowa kluczowe: początki słów, małe litery; polskie znaki są liczone też bez ogonków).
# Z „Ustawiania agenta” usunięto claude, codex, model, agent, token: padają w prawie każdej rozmowie
# i zgarniały 40% (test z 18.12).
KATEGORIE_RODZAJU = (
    ("ustawianie", "Ustawianie agenta",
     ("skill", "hook", "mcp", "prompt", "sesj", "pamię", "kontekst")),
    ("kod", "Kod i automaty",
     ("kod", "skrypt", "python", "błąd", "repo", "git", "wdroż", "serwer", "api", "n8n", "test", "json")),
    ("pisanie", "Pisanie",
     ("post", "napisz", "mail", "artyku", "newsletter", "tekst", "szkic", "tytuł", "linkedin", "scenariusz")),
    ("obraz", "Obraz i wideo",
     ("grafik", "obraz", "zdjęc", "wideo", "film", "rolk", "miniatur", "slajd", "karuzel", "nagran", "podcast")),
    ("research", "Szukanie i research",
     ("znajdź", "wyszukaj", "poszukaj", "źródł", "porównaj", "cennik", "konkurenc")),
    ("nauka", "Nauka i wyjaśnienia",
     ("co to znaczy", "wyjaśnij", "wytłumacz", "jak działa", "lekcj", "kurs", "kohort", "szkoleni")),
    ("plan", "Plan i organizacja",
     ("plan", "kalendarz", "termin", "zadani", "przypomn", "harmonogram")),
    ("pieniadze", "Pieniądze i dokumenty",
     ("faktur", "przelew", "księgow", "podatk", "umow", "koszt", "płatno", "tabel")),
    ("zycie", "Życie codzienne",
     ("obiad", "diet", "trening", "dziec", "zakup", "wakacj", "lekarz", "zdrow")),
)
IDY_KATEGORII = tuple(k[0] for k in KATEGORIE_RODZAJU)

# Polecenie złożone tylko z „dalej”, „ok”, „okej”, „rób” (z interpunkcją, także po kilka naraz).
RE_POGANIACZ = re.compile(r"(?:\W*(?<!\w)(?:dalej|okej|ok|rob)(?!\w))+\W*")
# Pierwsze słowo polecenia zaczynającego się od ukośnika.
RE_UKOSNIK = re.compile(r"/([a-z][a-z-]*)")
DLUGOSC_DELEGUJACEGO = 300     # pierwsze polecenie rozmowy co najmniej tyle znaków
MAKS_POLECEN_DELEGUJACEGO = 3  # rozmowa z najwyżej tyloma poleceniami


def _slowo_klucz(slowo):
    """Słowo kluczowe w postaci, w której porównujemy: małe litery, bez polskich znaków."""
    return bez_ogonkow(slowo.lower()).strip()


# Wyjątki przy dopasowaniu: słowo kluczowe nie łapie wyrazów, które tylko tak się zaczynają
# (klucz po normalizacji -> dalszy ciąg wyrazu, który wyklucza trafienie). Lista słów kluczowych się nie zmienia.
WYJATKI_SLOW = {
    "termin": "al",       # terminal, terminale
    "plan": "sz",         # plansza, plansze, planszy
    "kod": "eks|ex",      # kodeks (tak bywa zapisywany Codex), kodex
}


def _regex_kategorii(slowa):
    """Początki słów (całe frazy od granicy słowa, spacje we frazie = dowolny odstęp), z wyjątkami WYJATKI_SLOW."""
    klucze = sorted(set(_slowo_klucz(x) for x in slowa if _slowo_klucz(x)), key=lambda x: (-len(x), x))
    return re.compile(r"(?<!\w)(?:%s)" % "|".join(
        r"\s+".join(re.escape(w) for w in k.split()) + ("(?!%s)" % WYJATKI_SLOW[k] if k in WYJATKI_SLOW else "")
        for k in klucze))


def wczytaj_slowa_osobiste(napis):
    """JSON {"nazwa kategorii albo id": ["słowo", ...]} -> {id kategorii: [słowa]}. ValueError z komunikatem po polsku.

    Słowa osobiste dopisuje agent skilla z tego, co wie o użytkowniku; do wyniku nie trafiają."""
    if not napis:
        return {}
    try:
        surowe = json.loads(napis)
    except ValueError as e:
        raise ValueError("--slowa-osobiste-json nie jest poprawnym JSON-em (%s)." % e)
    if not isinstance(surowe, dict):
        raise ValueError("--slowa-osobiste-json ma być obiektem {\"Kategoria\": [\"słowo\", ...]}.")
    po_nazwach = dict((nazwa.lower(), idk) for idk, nazwa, _ in KATEGORIE_RODZAJU)
    po_nazwach.update((idk, idk) for idk in IDY_KATEGORII)
    wynik = {}
    for klucz, lista in surowe.items():
        idk = po_nazwach.get(str(klucz).strip().lower())
        if idk is None:
            raise ValueError("--slowa-osobiste-json: nieznana kategoria. Są: %s." % ", ".join(
                nazwa for _, nazwa, _ in KATEGORIE_RODZAJU))
        if not isinstance(lista, list) or not all(isinstance(x, str) and len(_slowo_klucz(x)) >= 3 for x in lista):
            raise ValueError("--slowa-osobiste-json: kategoria %s ma mieć listę słów po co najmniej 3 znaki." % idk)
        wynik.setdefault(idk, []).extend(lista)
    return wynik


class LicznikRodzajuTypu(object):
    """Liczniki jednej osoby z jednego komputera do kart Rodzaj pracy i Typ. Wszystko da się dodawać."""

    def __init__(self, n_dni, slowa_osobiste=None):
        osobiste = slowa_osobiste or {}
        self.regexy = [_regex_kategorii(slowa + tuple(osobiste.get(idk, ())))
                       for idk, _nazwa, slowa in KATEGORIE_RODZAJU]
        self.n_osobistych = sum(len(v) for v in osobiste.values())
        self.polecenia = 0        # jak powiedzonka_surowe.polecenia (bez "/", "!" i pustych)
        self.godziny = [0] * 24
        self.bez_godziny = 0
        self.dni_tygodnia = [0] * 7   # poniedziałek = 0
        self.pierwsze_minuty = [-1] * n_dni  # najwcześniejsza minuta doby z poleceniem, -1 = brak
        self.wklejki = 0          # polecenia z wklejką (pastedContents albo znacznik w tekście)
        self.wklejki_same = 0     # linie złożone tylko z wklejki (nie są w `polecenia`)
        self.poganiacz = 0
        self.clear = 0            # /clear i /new
        self.model = 0            # /model
        self.sesje = {}           # id rozmowy -> [liczba poleceń, długość pierwszego, trafienia na kategorię]
        self.bez_sesji = 0

    def dodaj(self, agent, dzien, idx_dnia, surowy, sesja, czas, wklejka):
        """Jedna linia historii. Treść jest tylko czytana, do liczników trafiają liczby."""
        t = RE_ZNACZNIK.sub(" ", surowy).strip()
        wklejka = bool(wklejka) or t != surowy.strip()
        if not t:
            if wklejka:
                self.wklejki_same += 1
            return
        if t[0] == "/":
            m = RE_UKOSNIK.match(t.lower())
            if m and (len(t) == m.end() or not (t[m.end()].isalnum() or t[m.end()] == "-")):
                if m.group(1) in ("clear", "new"):
                    self.clear += 1
                elif m.group(1) == "model":
                    self.model += 1
            return
        if t[0] == "!":
            return
        self.polecenia += 1
        if wklejka:
            self.wklejki += 1
        if czas is None:
            self.bez_godziny += 1
        else:
            self.godziny[czas.hour] += 1
            minuta = czas.hour * 60 + czas.minute
            if self.pierwsze_minuty[idx_dnia] < 0 or minuta < self.pierwsze_minuty[idx_dnia]:
                self.pierwsze_minuty[idx_dnia] = minuta
        self.dni_tygodnia[dzien.weekday()] += 1
        norm = bez_ogonkow(t.lower())
        if RE_POGANIACZ.fullmatch(norm):
            self.poganiacz += 1
        if not sesja:
            self.bez_sesji += 1
            return
        klucz = agent + ":" + sesja
        wpis = self.sesje.get(klucz)
        if wpis is None:
            wpis = self.sesje[klucz] = [0, len(t), [0] * len(self.regexy)]
        wpis[0] += 1
        for i, wzor in enumerate(self.regexy):
            trafienia = len(wzor.findall(norm))
            if trafienia:
                wpis[2][i] += trafienia

    def rozmowy(self):
        kategorie = collections.Counter()
        nieprzypisane = delegujace = 0
        for ile, pierwsze, trafienia in self.sesje.values():
            if ile <= MAKS_POLECEN_DELEGUJACEGO and pierwsze >= DLUGOSC_DELEGUJACEGO:
                delegujace += 1
            najwiecej = max(trafienia)
            if najwiecej >= MIN_TRAFIEN_KATEGORII and trafienia.count(najwiecej) == 1:
                kategorie[IDY_KATEGORII[trafienia.index(najwiecej)]] += 1
            else:
                nieprzypisane += 1
        return collections.OrderedDict([
            ("razem", len(self.sesje)),
            ("kategorie", collections.OrderedDict((k, kategorie.get(k, 0)) for k in IDY_KATEGORII)),
            ("nieprzypisane", nieprzypisane),
            ("delegujace", delegujace),
            ("bez_sesji", self.bez_sesji),
        ])

    def wynik(self, uwagi):
        return collections.OrderedDict([
            ("wersja", RODZAJ_TYP_WERSJA),
            ("polecenia", self.polecenia),
            ("godziny", self.godziny),
            ("bez_godziny", self.bez_godziny),
            ("dni_tygodnia", self.dni_tygodnia),
            ("pierwsze_minuty", self.pierwsze_minuty),
            ("wklejki", self.wklejki),
            ("wklejki_same", self.wklejki_same),
            ("poganiacz", self.poganiacz),
            ("clear", self.clear),
            ("model", self.model),
            ("rozmowy", self.rozmowy()),
            ("uwagi", uwagi),
        ])


def _teksty_claude(dom, rok, strefa):
    """(dzień, tekst, id rozmowy, chwila, czy wklejka) z ~/.claude/history.jsonl: pole display, wklejki (pastedContents) pomijane."""
    plik = Path(dom) / ".claude" / "history.jsonl"
    if not plik.is_file():
        return
    with open(str(plik), "rb") as f:
        for linia in f:
            linia = linia.strip()
            if not linia:
                continue
            try:
                j = json.loads(linia)
            except ValueError:
                continue
            if not isinstance(j, dict):
                continue
            ms = liczba(j.get("timestamp"))
            if ms is None:
                continue
            czas = czas_z_epoki(ms / 1000.0, strefa)
            if czas is None or czas.year != rok:
                continue
            tekst = j.get("display")
            if isinstance(tekst, str):
                sesja = j.get("sessionId")
                yield (czas.date(), tekst, sesja if isinstance(sesja, str) and sesja else None, czas,
                       bool(j.get("pastedContents")))


def _teksty_codex(dom, rok, strefa):
    """(dzień, tekst, id rozmowy, chwila, czy wklejka) z ~/.codex/history.jsonl: pole text."""
    plik = Path(dom) / ".codex" / "history.jsonl"
    if not plik.is_file():
        return
    with open(str(plik), "rb") as f:
        for linia in f:
            linia = linia.strip()
            if not linia:
                continue
            try:
                j = json.loads(linia)
            except ValueError:
                continue
            if not isinstance(j, dict):
                continue
            ts = liczba(j.get("ts"))
            if ts is None:
                continue
            if ts > 1e11:  # milisekundy
                ts = ts / 1000.0
            czas = czas_z_epoki(ts, strefa)
            if czas is None or czas.year != rok:
                continue
            tekst = j.get("text")
            if isinstance(tekst, str):
                sesja = j.get("session_id")
                yield (czas.date(), tekst, sesja if isinstance(sesja, str) and sesja else None, czas, False)


def _teksty_antigravity(dom, rok, strefa, info_ag):
    """(dzień, tekst, id rozmowy, chwila, czy wklejka) poleceń z bazy Antigravity: conversations_fts.user_body pocięte według
    user_step_byte_offsets (jedno polecenie = jeden odcinek). Dzień polecenia = dzień rozmowy
    (last_user_input_time, a gdy brak: last_modified_time), więc jest przybliżony.
    info_ag: słownik, do którego trafiają liczby do uwag."""
    plik = Path(dom) / ".gemini" / "antigravity" / "conversation_summaries.db"
    info_ag.update({"baza": plik.is_file(), "rozmow_z_tekstem": 0, "rozmow_bez_tekstu": 0,
                    "rozmow_bez_wpisu": 0, "polecenia": 0})
    if not plik.is_file():
        return
    try:
        con = sqlite_tylko_do_odczytu(plik)
    except sqlite3.Error:
        info_ag["blad"] = True
        return
    wynik = []
    try:
        try:
            dni_rozmow = {}
            wszystkie_id = set()
            for cid, lmt, lui in con.execute(
                    "SELECT conversation_id, last_modified_time, last_user_input_time FROM conversation_summaries"):
                wszystkie_id.add(cid)
                dzien = dzien_z_tekstu(lui, strefa) or dzien_z_tekstu(lmt, strefa)
                if dzien is not None and dzien.year == rok:
                    dni_rozmow[cid] = dzien
            z_tekstem = set()
            bez_wpisu = set()
            for cid, offsety, tekst in con.execute(
                    "SELECT conversation_id, user_step_byte_offsets, user_body FROM conversations_fts "
                    "WHERE chunk_index != -1"):
                if cid not in wszystkie_id:
                    bez_wpisu.add(cid)
                if cid not in dni_rozmow or not tekst or offsety is None:
                    continue
                try:
                    surowe = offsety.decode("utf-8", "replace") if isinstance(offsety, (bytes, bytearray)) else str(offsety)
                    start = sorted(int(p[1]) for p in json.loads(surowe))
                except (ValueError, TypeError, IndexError):
                    continue
                if not start:
                    continue
                bajty = tekst.encode("utf-8") if isinstance(tekst, str) else bytes(tekst)
                for i, od in enumerate(start):
                    do = start[i + 1] if i + 1 < len(start) else len(bajty)
                    wynik.append((dni_rozmow[cid], bajty[od:do].decode("utf-8", "replace"), str(cid)))
                z_tekstem.add(cid)
            info_ag["rozmow_z_tekstem"] = len(z_tekstem)
            info_ag["rozmow_bez_tekstu"] = len(set(dni_rozmow) - z_tekstem)
            info_ag["rozmow_bez_wpisu"] = len(bez_wpisu)
        except sqlite3.Error:
            info_ag["blad"] = True
    finally:
        con.close()
    info_ag["polecenia"] = len(wynik)
    for dzien, tekst, cid in wynik:
        yield dzien, tekst, cid, None, False  # baza nie ma godziny polecenia ani oddziela wklejek


def zbierz_teksty(dom, rok, strefa, wybrani, start, n_dni, slowa_osobiste=None):
    """Jeden przebieg po tekstach poleceń wybranych agentów. Zwraca (powiedzonka_surowe, rodzaj_typ_surowe)."""
    lic = LicznikPowiedzonek(n_dni)
    rt = LicznikRodzajuTypu(n_dni, slowa_osobiste)
    zrodla = collections.OrderedDict()
    uwagi = []
    uwagi_rt = []
    info_ag = {}
    zrodla_tekstow = (
        ("claude_code", lambda: _teksty_claude(dom, rok, strefa)),
        ("codex", lambda: _teksty_codex(dom, rok, strefa)),
        ("antigravity", lambda: _teksty_antigravity(dom, rok, strefa, info_ag)),
    )
    for nazwa, gen in zrodla_tekstow:
        if nazwa not in wybrani:
            continue
        info("Zbieram twoje fascynujące wyniki: %s ..." % nazwa)
        przed = lic.polecenia
        for dzien, tekst, sesja, czas, wklejka in gen():
            idx = (dzien - start).days
            lic.dodaj(idx, tekst)
            rt.dodaj(nazwa, dzien, idx, tekst, sesja, czas, wklejka)
        zrodla[nazwa] = lic.polecenia - przed
    if "antigravity" in wybrani:
        if not info_ag.get("baza"):
            uwagi.append("Antigravity: nie ma lokalnej bazy, tekstów poleceń nie ma.")
        elif info_ag.get("blad") and not info_ag.get("polecenia"):
            uwagi.append("Antigravity: nie udało się odczytać tekstu poleceń z lokalnej bazy, pominięto.")
        else:
            uwagi.append(
                "Antigravity: lokalna baza ma tekst poleceń (user_body) dla %d rozmów, a %d rozmów z roku %d nie ma tam "
                "tekstu i nie weszło do liczenia (do tego %d rozmów ma tekst, ale nie ma wpisu w conversation_summaries, "
                "więc nie da się ustalić ich dnia). Baza nie oddziela tego, co osoba wpisała, od wklejonych fragmentów. "
                "Dzień polecenia = dzień rozmowy, więc dni są przybliżone."
                % (info_ag.get("rozmow_z_tekstem", 0), info_ag.get("rozmow_bez_tekstu", 0), rok,
                   info_ag.get("rozmow_bez_wpisu", 0)))
    for klucz, opis in (("ukosnik", "zaczynających się od \"/\""), ("wykrzyknik", "zaczynających się od \"!\""),
                        ("puste", "bez tekstu po usunięciu znaczników wklejeń i obrazków")):
        if lic.pominiete.get(klucz):
            uwagi.append("Pominięto %d poleceń %s." % (lic.pominiete[klucz], opis))
    if "antigravity" in wybrani and zrodla.get("antigravity"):
        uwagi_rt.append(
            "Antigravity: %d poleceń bez godziny (baza jej nie ma), więc nie wchodzą do godzin ani do minut pierwszego "
            "polecenia dnia; wklejek baza nie oddziela. Rozmowa Antigravity = conversation_id." % zrodla["antigravity"])
    if rt.bez_sesji:
        uwagi_rt.append("%d poleceń bez identyfikatora rozmowy nie weszło do kategorii rozmów." % rt.bez_sesji)
    if rt.n_osobistych:
        uwagi_rt.append("Do kategorii dopisano %d słów osobistych (same słowa nie trafiają do wyniku)." % rt.n_osobistych)
    uwagi_rt.append("Rozmowa liczy się, gdy ma co najmniej jedno polecenie wzięte do analizy (bez \"/\", \"!\" i pustych).")
    powiedzonka = collections.OrderedDict([
        ("wersja", POWIEDZONKA_WERSJA),
        ("polecenia", lic.polecenia),
        ("po_dniach", lic.po_dniach),
        ("zrodla", zrodla),
        ("pominiete", sortuj_licznik(lic.pominiete)),
        ("pytania", lic.pytania),
        ("caps", lic.caps),
        ("dlugosci", collections.OrderedDict(
            ("%d+" % (MAKS_DLUGOSC + 1) if k > MAKS_DLUGOSC else str(k), v) for k, v in sorted(lic.dlugosci.items()))),
        ("zwroty", sortuj_licznik(lic.zwroty)),
        ("grzecznosci", sortuj_licznik(lic.grzecznosci)),
        ("pytajace", sortuj_licznik(lic.pytajace)),
        ("poczatki", sortuj_licznik(lic.poczatki)),
        ("przeklenstwa", sortuj_licznik(lic.przeklenstwa)),
        ("obelgi", sortuj_licznik(lic.obelgi)),
        ("uwagi", uwagi),
    ])
    return powiedzonka, rt.wynik(uwagi_rt)


# ----------------------------------------------------------------- main

def main(argv=None):
    ap = argparse.ArgumentParser(
        prog="zbierz_dane.py",
        description="Zbiera liczby do podsumowania roku z agentem AI (Claude Code, Codex, Antigravity).")
    ap.add_argument("--rok", type=int, default=None, help="rok do podsumowania (domyślnie bieżący)")
    ap.add_argument("--dom", default=os.path.expanduser("~"), help="katalog domowy z historią agentów (domyślnie ~)")
    ap.add_argument("--strefa", default="Europe/Warsaw", help="strefa czasowa, w której liczone są dni (domyślnie Europe/Warsaw)")
    ap.add_argument("--wyjscie", default="dane.json", help="plik wyniku; '-' = na ekran (domyślnie dane.json)")
    ap.add_argument("--bez-tokenow-claude", action="store_true", help="pomija wolny skan zapisów rozmów Claude Code")
    ap.add_argument("--agenci", default=",".join(AGENCI),
                    help="agenci po przecinku: %s (domyślnie wszyscy)" % ", ".join(AGENCI))
    ap.add_argument("--dni-po-agencie", action="store_true", help="dopisuje dzienne liczby każdego agenta")
    ap.add_argument("--slowa-osobiste-json", default="",
                    help="słowa kluczowe dopisane do kategorii Rodzaju pracy, JSON jako napis (nie plik, bo skrypt "
                         "bywa puszczany przez stdin), np. '{\"Pisanie\": [\"mojnewsletter\"]}'; do wyniku nie trafiają")
    ap.add_argument("--cicho", action="store_true",
                    help="przy powodzeniu nic na terminal (kod 0): postęp, uwagi i 'Zapisano' idą do logu "
                         "~/.cache/rok-z-agentem/log/zbierz_dane.log (katalog zmienia ROK_Z_AGENTEM_LOGI); "
                         "błąd to jedna linia 'Błąd: ...' na stderr. Z --wyjscie - dane nadal idą na stdout")
    a = ap.parse_args(argv)
    global _LOG
    _LOG = plik_logu("zbierz_dane") if a.cicho else None
    try:
        return _przebieg(a)
    except Exception as e:
        if _LOG is None:
            raise   # bez --cicho wszystko jak dotąd: ślad stosu na terminalu
        dopisz_do_logu(_LOG, traceback.format_exc().rstrip().splitlines())
        blad("%s: %s" % (type(e).__name__, e))
        return 1
    finally:
        _LOG = None


def _przebieg(a):
    wybrani = [x.strip() for x in a.agenci.split(",") if x.strip()]
    nieznani = [x for x in wybrani if x not in AGENCI]
    if nieznani or not wybrani:
        blad("nieznany agent %s. Dozwolone: %s." % (", ".join(nieznani) or "(pusta lista)", ", ".join(AGENCI)))
        return 2
    if ZoneInfo is None:
        blad("potrzebny jest Python 3.9 lub nowszy (moduł zoneinfo).")
        return 2
    try:
        strefa = ZoneInfo(a.strefa)
    except Exception:
        blad("nieznana strefa czasowa '%s' (albo system nie ma bazy stref)." % a.strefa)
        return 2
    try:
        osobiste = wczytaj_slowa_osobiste(a.slowa_osobiste_json)
    except ValueError as e:
        blad("%s" % e)
        return 2
    dom = os.path.expanduser(a.dom)
    if not os.path.isdir(dom):
        blad("katalog domowy %s nie istnieje." % dom)
        return 2

    teraz = dt.datetime.now(strefa)
    dzis = teraz.date()
    rok = a.rok if a.rok is not None else dzis.year
    if rok > dzis.year or rok < 2000:
        blad("rok %d jest poza zakresem (2000..%d)." % (rok, dzis.year))
        return 2
    biezacy = (rok == dzis.year)
    start, n_dni = lata_dni(rok)
    do_dnia = dzis if biezacy else dt.date(rok, 12, 31)
    idx_do = (do_dnia - start).days
    idx_oceny = idx_do - 1 if biezacy else idx_do

    agenci = {}
    dzienne = {}
    loadery = {"claude_code": wczytaj_claude, "codex": wczytaj_codex, "antigravity": wczytaj_antigravity}
    for nazwa in AGENCI:
        if nazwa in wybrani:
            info("Czytam statystyki: %s ..." % nazwa)
            wynik, dz = loadery[nazwa](dom, rok, strefa)
            wynik["wybrany"] = True
        else:
            dz = Dzienne()
            wynik = {"znaleziony": None, "wybrany": False, "uwagi": ["Pominięty parametrem --agenci."]}
        dzienne[nazwa] = dz
        agenci[nazwa] = wynik
        agenci[nazwa]["polecenia"] = sum(dz.pol.values())
        agenci[nazwa]["dni_z_poleceniami"] = sum(1 for v in dz.pol.values() if v > 0)
        agenci[nazwa]["sesje"] = len(dz.wszystkie_sesje)
        if wynik.get("wybrany") and wynik.get("znaleziony") and not dz.pol:
            wynik["uwagi"].append("Brak poleceń z roku %d." % rok)

    pol, ses = zloz_dzienne([dzienne[x] for x in wybrani], start, n_dni)
    pol_dokladne, _ = zloz_dzienne([dzienne[x] for x in wybrani if x in AGENCI_Z_CZASEM], start, n_dni)
    kal = licz_kalendarz(pol, ses, start, idx_do, idx_oceny, pol_dokladne)
    kal["sesje_razem"] = sum(len(dzienne[x].wszystkie_sesje) for x in wybrani)

    # tokeny
    tok_agenci = {"claude_code": None, "codex": None}
    uwagi_tokenow = []
    czas_skanu = None
    if "claude_code" in wybrani:
        if a.bez_tokenow_claude:
            uwagi_tokenow.append("Tokeny Claude Code pominięte parametrem --bez-tokenow-claude.")
        elif agenci["claude_code"]["znaleziony"]:
            pd = kal["pierwszy_dzien"]
            suma, uw = tokeny_claude(dom, rok, strefa, _data_iso(pd) if pd else None, do_dnia,
                                     dzienne["claude_code"])
            tok_agenci["claude_code"] = suma
            uwagi_tokenow.extend(uw)
            if suma:
                czas_skanu = suma["czas_skanu_s"]
    if "codex" in wybrani and agenci["codex"]["znaleziony"] is not None:
        t, uw = tokeny_codex(dom, rok, strefa)
        tok_agenci["codex"] = t
        uwagi_tokenow.extend(uw)
    if "antigravity" in wybrani:
        uwagi_tokenow.append("Tokenów Antigravity nie ma w lokalnych danych.")
    razem_tok = 0
    for v in tok_agenci.values():
        if v:
            razem_tok += v["razem"]
    tokeny = {
        "razem": razem_tok,
        "kompletne": all(tok_agenci.get(x) is not None and tok_agenci[x].get("pelne_pokrycie", True)
                         for x in wybrani if x in tok_agenci),
        "czas_skanu_s": czas_skanu,
        "agenci": tok_agenci,
        "uwagi": uwagi_tokenow,
    }

    # udział agentów
    pol_agentow = dict((x, agenci[x]["polecenia"]) for x in wybrani)
    udzial = {
        "miara": "polecenia",
        "polecenia": pol_agentow,
        "procent": procenty(pol_agentow),
        "agentow_w_uzyciu": sum(1 for v in pol_agentow.values() if v > 0),
    }

    dni = {"od": start.isoformat(), "polecenia": pol, "sesje": ses}
    if a.dni_po_agencie:
        dni["po_agencie"] = {}
        for x in wybrani:
            p, s = zloz_dzienne([dzienne[x]], start, n_dni)
            dni["po_agencie"][x] = {"polecenia": p, "sesje": s}

    wynik = {
        "wersja": WERSJA,
        "rok": rok,
        "strefa": a.strefa,
        "policzono": teraz.isoformat(timespec="seconds"),
        "do_dnia": do_dnia.isoformat(),
        "do_dnia_niepelny": biezacy,
        "agenci": agenci,
        "kalendarz": kal,
        "tokeny": tokeny,
        "udzial_agentow": udzial,
        "dni": dni,
    }
    wynik["powiedzonka_surowe"], wynik["rodzaj_typ_surowe"] = zbierz_teksty(
        dom, rok, strefa, wybrani, start, n_dni, osobiste)
    tekst = formatuj_json(wynik) + "\n"
    if a.wyjscie == "-":
        sys.stdout.write(tekst)
        sys.stdout.flush()
    else:
        sciezka = Path(a.wyjscie).expanduser()
        if sciezka.parent and not sciezka.parent.exists():
            sciezka.parent.mkdir(parents=True, exist_ok=True)
        with open(str(sciezka), "w", encoding="utf-8") as f:
            f.write(tekst)
        info("Zapisano %s." % sciezka)
    return 0


if __name__ == "__main__":
    sys.exit(main())
