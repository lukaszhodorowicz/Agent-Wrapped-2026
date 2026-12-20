#!/usr/bin/env python3
"""Składa plik danych kart AI Wrapped (window.DANE) z wyniku zbierz_dane.py i z tekstów.

Wejście: JSON z `bin/zbierz_dane.py` albo `bin/polacz_dane.py` oraz `dane/teksty.json`
(szablony tekstów z polami {N}, {S}, {LIDER} itd.). Wyjście: plik JS `window.DANE = {...};`
zgodny z umową z `references/dane-kart.md`. Karta niczego nie liczy: dostaje gotowe liczby
i gotowe teksty z podstawionymi liczbami i formą płci.
Domyślnie wynik trafia do ~/.cache/rok-z-agentem/dane.js (katalog powstaje sam), nie do skilla:
karty/dane.js zostaje przykładem. Dopiero --wyjscie karty/dane.js nadpisuje przykład.
Każdy wariant tekstu ma trzy pola (etykieta, tytul, tresc) i złożony z nich `tekst`; w żadnym
polu nie może zostać znak « ani » (skrypt odmawia, kod 2).

Przykłady:
  # pierwszy pasujący wariant każdego tekstu, płeć męska
  zloz_karty.py --dane dane-mac.json --plec m --uzytkownik @twojanazwa

  # losowy z pasujących wariantów
  zloz_karty.py --dane dane-polaczone.json --plec k --losuj

  # wybór ręczny: wariant tokenów o id 7, wariant udziału o id 3, nagłówek nr 2
  zloz_karty.py --dane dane-mac.json --wybor tokeny=7,udzial=3,naglowek=2

  # karta Seria (nagłówek nr 1) i Okładka (wariant 3)
  zloz_karty.py --dane dane-mac.json --plec m --wybor seria=1,okladka=3

  # karta Polecenia dziennie (wariant 8)
  zloz_karty.py --dane dane-mac.json --plec m --wybor polecenia=8

  # karta Powiedzonka: układ nr 7 (musi być na liście pasuje, patrz --lista)
  zloz_karty.py --dane dane-polaczone.json --plec m --wybor powiedzonka=7

  # karty Rodzaj pracy i Typ: nagłówek 2 z 3 Rodzaju, nagłówek 1 z 3 Typu
  zloz_karty.py --dane dane-polaczone.json --plec m --wybor rodzaj_naglowek=2,typ_naglowek=1

  # wymuszony atrybut karty końcowej (domyślnie wygrywa najsilniejszy, bez cechy zwierzęcia)
  zloz_karty.py --dane dane-polaczone.json --plec m --wybor atrybut=od-nowa

  # tylko podgląd pasujących wariantów, nic nie zapisuje
  zloz_karty.py --dane dane-mac.json --lista

  # losowanie bez podglądu: na terminal nic (kod 0), a wylosowane numery (wybor, wybor_tekst do --wybor) i wszystkie
  # komunikaty trafiają do dane-losowanie.json obok pliku wyjściowego, komunikaty także do logu zloz_karty.log
  # (~/.cache/rok-z-agentem/log, katalog zmienia ROK_Z_AGENTEM_LOGI); --ziarno 7 powtarza ten sam wybór
  zloz_karty.py --dane dane-mac.json --plec m --losuj --cicho --ziarno 7

  # inny plik wyjściowy
  zloz_karty.py --dane dane-mac.json --wyjscie /tmp/dane-test.js

Pola w szablonach:
  tokeny:  {N} {S} {LUDZIE} {TYLE_OSOB} {KSIEZYC} {SERCE}
  udział:  {LIDER} {LIDER_PROC} {DRUGI} {DRUGI_PROC} {TRZECI} {TRZECI_PROC}
           {RESZTA_PROC} {AGENTOW} {AGENTOW_Z} (dwoma, trzema, ...) {LIDER_POLECENIA} (sama liczba)
           {LIDER_POLECEN} (liczba z formą: "1 polecenie", "22 polecenia", "96 079 poleceń")
  nagłówki udziału: obiekty {"tekst", "warunek": {"lider_min", "lider_max"}}; numer = pozycja
           w pliku od 1 (--wybor naglowek=2 to drugi nagłówek z pliku, o ile pasuje)
  seria / okładka: {ROK} {PASSA_DNI} {PASSA_OD} {PASSA_DO} {URLOP_ZAKRES} {NAJLEPSZY_POLECENIA}
           {NAJSLABSZY_POLECENIA} {NAJSLABSZY_DATA}; "warunek": {"plec": ["m", "k"]} ogranicza do płci
  polecenia dziennie: {N} (liczba z formą: "339 poleceń") {L} (sama liczba) {LS} (liczba słownie,
           z wielkiej litery: "Trzysta trzydzieści dziewięć"; brak powyżej 9999, wariant znika)
           {ROZKAZOW} (rozkaz / rozkazy / rozkazów); "warunek": {"plec": [...]}; --wybor polecenia=<id>
  płeć:    {{plec:forma m|forma k|forma nieznana}}

Karta Powiedzonka (umowa 1.3): z sekcji `powiedzonka_surowe` (zbierz_dane.py, sumowanej przez
polacz_dane.py) powstaje DANE.powiedzonka w kształcie z references/dane-kart.md oraz lista `pasuje`
(numery układów 1-20, których reguła „Dla kogo” jest spełniona). --wybor powiedzonka=N zapisuje
DANE.powiedzonka_uklad = N i odmawia (kod 2), gdy N nie ma w `pasuje`; --losuj bez tego losuje N spośród `pasuje`.
Formy przekleństw i obelg
z gwiazdką są w stałych FORMY_PRZEKLENSTW i FORMY_OBELG.

Karty Rodzaj pracy i Typ (umowa 1.4): z sekcji `rodzaj_typ_surowe` (i `powiedzonka_surowe`) powstają DANE.rodzaj_pracy
(9 kategorii liczonych wśród rozmów z rozpoznanym rodzajem, razem 100; nieprzypisane tylko jako liczba w
rozmowy_nieprzypisane) oraz DANE.typ (zwierzę z 27 cech, siła, ranking) z tekstami w DANE.teksty.rodzaj_pracy
i DANE.teksty.typ. Wariant tekstu Rodzaju (kategoria z pierwszego miejsca, a przy mniej niż 20% „Mydło i powidło”) i zwierzę
Typu wybiera skrypt; agent losuje tylko nagłówki: --wybor rodzaj_naglowek=N,typ_naglowek=N (N od 1 do 3; rodzaj=N wymusza
wariant 1-10).
DANE.typ.plik to nazwa znaku zwierzęcia z tabeli cech, a DANE.typ.znak to nazwa pikselowego znaku karty/znaki/<znak>.svg,
pokazywanego na kartach Typ i końcowej (D-2026-12-19-63); "" gdy pliku znaku nie ma (typ.odznaka_brak = True, karty bez znaku).
DANE.atrybut = {id, nazwa, plik, sila} to drugi znak karty końcowej, mała odznaka przy znaku zwierzęcia: spośród 6 atrybutów
(seria, przeklenstwa, od-nowa, pora, polecenia, slowo; stała ATRYBUTY) wygrywa ten o największej sile, liczonej jak siła cech
typu, z pominięciem atrybutu, który powtarza cechę zwierzęcia (Mrówka: seria, Smok: przeklenstwa, Jaszczurka: od-nowa,
Skowronek i Sowa: pora, Owczarek: slowo). Remis wygrywa wcześniejszy na liście, atrybut bez danych jest pomijany;
--wybor atrybut=<id> wymusza jeden z nich. `plik` = nazwa znaku karty/znaki/atrybuty/<plik>.svg, "" gdy pliku nie ma.
Pola szablonów Rodzaju: {P}; Typu: {ZWIERZE} {W} {PASSA} {GODZINA} {UDZIAL} {ZNAKI} {PROSZE_DZIEKUJE} {POCHWAL}
{PRZEKLENSTW} {POCHWAL_TYLKO} {DALEJ} {CLEAR} {ZMIAN_MODELU} {CO_ILE} (opis w dane/teksty.json, typ._opis).

Karta Porównanie (D-2026-12-18-05): tylko z --porownanie <wynik bin/porownaj.py>, bez tej opcji DANE.porownanie nie
powstaje. DANE.porownanie = {tryb ("procent" od prog_uczestnikow = 100 uczestników, poniżej "miejsce"), uczestnicy, miejsce,
procent_wyzej, top_procent, tokeny (zgłoszone), tekst (krótka wartość wiersza Ranking karty końcowej: „top 3%”, „4. miejsce
na 30”), naglowek, wariant {etykieta, tytul, tresc, tekst, status}, pokaz}. status „do akceptu” = tekst zaproponowany, nie
zatwierdzony (skrypt ostrzega). pokaz = false przy słabym wyniku (tryb procent, top powyżej 50%): karta Porównanie jest
wtedy pusta, a karta końcowa nie ma wiersza Ranking; tryb miejsce ma zawsze pokaz = true. Pola szablonów: {TOP} {MIEJSCE} {U} {UCZESTNICY} (teksty.json, porownanie._opis).
  zloz_karty.py --dane dane-polaczone.json --plec m --porownanie porownanie.json

Liczby powyżej 999 mają odstęp tysięcy w postaci twardej spacji (U+00A0), żeby karta nie
łamała liczby w pół. Zmienia to stała SPACJA_TYS.

Kody wyjścia: 0 = zapisano (albo wypisano listę), 2 = błąd wejścia lub wyboru (też --cicho razem z --lista).
Z --cicho przy powodzeniu nic na terminalu (stdout ani stderr); przy błędzie jedna linia „Błąd: …” na stderr (też do logu).
"""

import argparse
import datetime as dt
import json
import math
import os
import random
import re
import sys
import traceback
from pathlib import Path

KATALOG_SKILLA = Path(__file__).resolve().parent.parent
DANE_UZYTKOWNIKA = Path.home() / ".cache" / "rok-z-agentem" / "dane.js"   # domyślne --wyjscie
SPACJA_TYS = "\u00a0"

NAZWY_AGENTOW = {
    "claude_code": "Claude Code",
    "codex": "Codex",
    "antigravity": "Antigravity",
}
PLIKI_IKON = {
    "claude_code": "claudecode",
    "codex": "codex",
    "antigravity": "antigravity",
}

# Jednostki od największej: (wielkość, skrót, (1, ułamek, 2-4, reszta)).
JEDNOSTKI = [
    (10 ** 9, "mld", ("miliard", "miliarda", "miliardy", "miliardów")),
    (10 ** 6, "mln", ("milion", "miliona", "miliony", "milionów")),
    (10 ** 3, "tys.", ("tysiąc", "tysiąca", "tysiące", "tysięcy")),
]

# Stałe reguł wariantów tokenów.
KROK_M = 0.7
ODLEGLOSC_DO_SLONCA_M = 149.6e9
LUDZIE_KIEDYKOLWIEK = 117.02e9
SLOW_NA_TOKEN = 0.75
SLOW_NA_OSOBE = 448e6
TOKENOW_NA_KSIEZYC = 62e9
TOKENOW_NA_SERCE = 2.89e9
PROG_AUDIOBOOKA = 115e9

LICZEBNIKI_NARZEDNIK = {1: "jednym", 2: "dwoma", 3: "trzema", 4: "czterema", 5: "pięcioma",
                        6: "sześcioma", 7: "siedmioma", 8: "ośmioma", 9: "dziewięcioma", 10: "dziesięcioma"}
NAWIASY_FRANCUSKIE = ("\u00ab", "\u00bb")
INTERPUNKCJA = ".!?:;,\u2026"

MIESIACE_DOP = ["stycznia", "lutego", "marca", "kwietnia", "maja", "czerwca",
                "lipca", "sierpnia", "września", "października", "listopada", "grudnia"]
MIN_DNI_PASSY = 3          # krótsza passa nie dostaje podpisu
MIN_DNI_NAJSLABSZY = 5     # przy mniejszej liczbie dni z agentem nie ma "najsłabszego dnia"
DNI_ROZRUCHU = 14          # urlop zaczynający się w ciągu tylu dni od pierwszego dnia to rozruch
UJECIA_SERII = ("wejscie", "passa", "urlop", "najlepszy", "najslabszy")

SLOWA_LICZB = {1: "raz", 2: "dwa", 3: "trzy", 4: "cztery", 5: "pięć", 6: "sześć",
               7: "siedem", 8: "osiem", 9: "dziewięć"}


class Blad(Exception):
    """Błąd wejścia albo wyboru: kończy skrypt kodem 2 z komunikatem po polsku."""


# --------------------------------------------------------------------------- liczby

def z_odstepem(n):
    """1234567 -> '1 234 567' (twarda spacja); poniżej tysiąca bez zmian."""
    return "{:,}".format(int(n)).replace(",", SPACJA_TYS)


def forma_liczby(calkowita, formy):
    """Wybiera formę rzeczownika przy liczbie całkowitej (1 / 2-4 bez 12-14 / reszta)."""
    if calkowita == 1:
        return formy[0]
    if 2 <= calkowita % 10 <= 4 and not 12 <= calkowita % 100 <= 14:
        return formy[2]
    return formy[3]


def _zaokraglij(n, u, dziesiate):
    """Zaokrągla n/u (połówki w górę) do całości albo do dziesiątych, na liczbach całkowitych."""
    if dziesiate:
        return (n * 20 + u) // (2 * u)
    return (n * 2 + u) // (2 * u)


def liczba_slownie(n):
    """Zamienia liczbę całkowitą na składniki do kart.

    Zwraca słownik: liczba ("227", "2,5"), jednostka ("mld", "mln", "tys.", ""),
    jednostka_slownie ("miliardów", "miliarda", ""), slownie ("227 miliardów").
    Poniżej 10 jednostek jedno miejsce po przecinku, od 10 do całości; ",0" odpada.

    >>> liczba_slownie(2500000000)["slownie"]
    '2,5 miliarda'
    >>> liczba_slownie(227084112715)["slownie"]
    '227 miliardów'
    >>> liczba_slownie(3000000000)["slownie"]
    '3 miliardy'
    """
    n = int(n)
    if n < 1000:
        return {"liczba": str(n), "jednostka": "", "jednostka_slownie": "", "slownie": str(n)}
    idx = 0
    for i, (u, _, _) in enumerate(JEDNOSTKI):
        if n >= u:
            idx = i
            break
    while True:
        u, skrot, formy = JEDNOSTKI[idx]
        calosci = _zaokraglij(n, u, False)
        if calosci >= 1000 and idx > 0:
            idx -= 1  # 999,6 mln -> 1 miliard
            continue
        break
    dziesiate = _zaokraglij(n, u, True)
    if dziesiate < 100:  # poniżej 10 jednostek
        calkowite, ulamek = divmod(dziesiate, 10)
        if ulamek == 0:
            liczba = str(calkowite)
            forma = forma_liczby(calkowite, formy)
        else:
            liczba = "{},{}".format(calkowite, ulamek)
            forma = formy[1]
    else:
        liczba = z_odstepem(calosci)
        forma = forma_liczby(calosci, formy)
    return {"liczba": liczba, "jednostka": skrot, "jednostka_slownie": forma,
            "slownie": "{} {}".format(liczba, forma)}


def skrot_liczby(x):
    """Skrót do napisów typu '2,2 mln', '23 tys.', '950' (od 10 do całości, poniżej 10 jedno miejsce).

    >>> skrot_liczby(2164000)
    '2,2 mln'
    >>> skrot_liczby(23463)
    '23 tys.'
    """
    n = int(math.floor(x + 0.5))
    if n < 1000:
        return str(n)
    idx = 0
    for i, (u, _, _) in enumerate(JEDNOSTKI):
        if n >= u:
            idx = i
            break
    while True:
        u, skrot, _ = JEDNOSTKI[idx]
        if _zaokraglij(n, u, False) >= 1000 and idx > 0:
            idx -= 1
            continue
        break
    dziesiate = _zaokraglij(n, u, True)
    if dziesiate < 100:
        calkowite, ulamek = divmod(dziesiate, 10)
        liczba = str(calkowite) if ulamek == 0 else "{},{}".format(calkowite, ulamek)
    else:
        liczba = z_odstepem(_zaokraglij(n, u, False))
    return "{} {}".format(liczba, skrot)


def zaokraglij_int(x):
    """Zaokrąglenie połówek w górę (Python domyślnie zaokrągla połówki do parzystych)."""
    return int(math.floor(x + 0.5))


# --------------------------------------------------------------------------- pola tokenów

def tekst_ksiezyc(k):
    """Ile razy do Księżyca i z powrotem: zaokrąglenie do 0,5, np. 'Trzy i pół raza.'"""
    k2 = int(math.floor(k * 2 + 0.5))
    calosci, pol = divmod(k2, 2)
    if pol == 0:
        if calosci == 1:
            return "Raz."
        return "{} razy.".format(SLOWA_LICZB[calosci].capitalize())
    if calosci == 1:
        return "Półtora raza."
    return "{} i pół raza.".format(SLOWA_LICZB[calosci].capitalize())


def tekst_ludzie(r):
    """Porównanie z liczbą ludzi, którzy żyli na Ziemi (r = N / 117,02 mld)."""
    if r < 1.35:
        return "więcej"
    if r < 1.65:
        return "półtora raza więcej"
    if r < 1.95:
        return "prawie dwa razy więcej"
    if r < 2.05:
        return "dwa razy więcej"
    return "ponad {} razy więcej".format(SLOWA_LICZB[int(r)])


def tekst_tyle_osob(osoby):
    """'tyle wypowiada 380 osób' albo 'tyle wypowiadają 22 osoby'."""
    if 2 <= osoby % 10 <= 4 and not 12 <= osoby % 100 <= 14:
        return "tyle wypowiadają {} osoby".format(z_odstepem(osoby))
    return "tyle wypowiada {} osób".format(z_odstepem(osoby))


def pola_tokenow(n):
    """Pola szablonów tokenów i znaczniki reguł dla N tokenów."""
    slowa = SLOW_NA_TOKEN * n
    osoby = zaokraglij_int(slowa / SLOW_NA_OSOBE)
    r = n / LUDZIE_KIEDYKOLWIEK
    k = n / TOKENOW_NA_KSIEZYC
    serce = int(n // TOKENOW_NA_SERCE) if n >= TOKENOW_NA_SERCE else 0
    droga_m = KROK_M * n
    pola = {
        "N": liczba_slownie(n)["slownie"],
        "S": liczba_slownie(zaokraglij_int(slowa))["slownie"],
        "LUDZIE": tekst_ludzie(r) if 1 <= r < 10 else None,
        "TYLE_OSOB": tekst_tyle_osob(osoby) if osoby >= 17 else None,
        "KSIEZYC": tekst_ksiezyc(k) if 1 <= k <= 8 else None,
        "SERCE": str(serce) if serce >= 2 else None,
    }
    reguly = {
        "slonce": ODLEGLOSC_DO_SLONCA_M <= droga_m < 2 * ODLEGLOSC_DO_SLONCA_M,
        "ludzie": 1 <= r < 10,
        "audiobook": n >= PROG_AUDIOBOOKA,
        "gaduła": osoby >= 17,
        "ksiezyc": 1 <= k <= 8,
        "serce": serce >= 2,
        "zawsze": True,
    }
    return pola, reguly


# --------------------------------------------------------------------------- szablony

RE_PLEC = re.compile(r"\{\{plec:([^}]*)\}\}")
RE_POLE = re.compile(r"\{([A-Z_]+)\}")


def forma_plci(tekst, plec):
    """Podstawia {{plec:m|k|nieznana}}; przy dwóch formach 'nieznana' = pierwsza."""
    def podstaw(m):
        formy = m.group(1).split("|")
        if plec == "m":
            return formy[0]
        if plec == "k":
            return formy[1] if len(formy) > 1 else formy[0]
        return formy[2] if len(formy) > 2 else formy[0]
    return RE_PLEC.sub(podstaw, tekst)


def wypelnij(szablon, pola, plec):
    """Podstawia płeć i pola. Zwraca None, gdy szablon wymaga pola, którego nie ma.

    >>> wypelnij("{N} tokenów", {"N": "5 miliardów"}, "?")
    '5 miliardów tokenów'
    >>> wypelnij("Był{{plec:em|am|o}} {X}", {"X": "tu"}, "k")
    'Byłam tu'
    >>> wypelnij("{DRUGI}", {"DRUGI": None}, "?") is None
    True
    """
    tekst = forma_plci(szablon, plec)
    brak = []

    def podstaw(m):
        nazwa = m.group(1)
        if nazwa not in pola:
            raise Blad("Szablon używa nieznanego pola {{{}}}: {!r}".format(nazwa, szablon[:60]))
        if pola[nazwa] is None:
            brak.append(nazwa)
            return ""
        return str(pola[nazwa])

    wynik = RE_POLE.sub(podstaw, tekst)
    return None if brak else wynik


# --------------------------------------------------------------------------- dane

def _wymagane(slownik, sciezka):
    """Wyciąga zagnieżdżoną wartość albo zgłasza błąd z nazwą brakującego pola."""
    x = slownik
    for klucz in sciezka:
        if not isinstance(x, dict) or klucz not in x:
            raise Blad("W danych brakuje pola {}.".format(".".join(sciezka)))
        x = x[klucz]
    return x


def nazwa_agenta(agent_id):
    return NAZWY_AGENTOW.get(agent_id, agent_id.replace("_", " ").title())


def _data_krotka(iso):
    """'2026-11-11' -> '11.11'"""
    czesci = str(iso).split("-")
    if len(czesci) == 3:
        return "{}.{}".format(czesci[2], czesci[1])
    return str(iso)


def _dni(n):
    return "1 dzień" if n == 1 else "{} dni".format(n)


def zbierz_luki(tokeny):
    """Luki w tokenach: z `tokeny.luki` (polacz_dane.py) albo z `luka` przy agentach (zbierz_dane.py)."""
    luki = []
    zrodlo = tokeny.get("luki")
    if not zrodlo:
        zrodlo = [a["luka"] for a in (tokeny.get("agenci") or {}).values()
                  if isinstance(a, dict) and a.get("luka")]
    for l in zrodlo:
        if isinstance(l, dict) and l.get("od") and l.get("do"):
            klucz = (l["od"], l["do"])
            if klucz not in [(x["od"], x["do"]) for x in luki]:
                luki.append({"od": l["od"], "do": l["do"], "dni": l.get("dni")})
    return luki


def uwaga_tokenow(dane, tokeny_agenci_id, polecenia):
    """Zwykłe zdanie po polsku o niepełnych danych tokenów (pusty napis, gdy komplet)."""
    tokeny = dane["tokeny"]
    if tokeny.get("kompletne", True):
        return ""
    luki = zbierz_luki(tokeny)
    if luki:
        opisy = []
        for l in luki:
            opis = "{}–{}".format(_data_krotka(l["od"]), _data_krotka(l["do"]))
            if l.get("dni"):
                opis += " ({})".format(_dni(l["dni"]))
            opisy.append(opis)
        zdanie = "Brak zapisów rozmów z {} {}: liczba jest dolną granicą.".format(
            "okresu" if len(opisy) == 1 else "okresów", " i ".join(opisy))
    else:
        zdanie = "Brak zapisów rozmów z części roku: liczba jest dolną granicą."
    bez_tokenow = [a for a, p in polecenia.items() if p > 0 and a not in tokeny_agenci_id]
    if "antigravity" in bez_tokenow:
        zdanie += " Tokenów Antigravity nie ma w lokalnych danych."
    return zdanie


def tokeny_do_dane(dane, polecenia_razem, polecenia):
    """Sekcja DANE.tokeny."""
    t = _wymagane(dane, ["tokeny"])
    agenci_wej = t.get("agenci") or {}
    razem = t.get("razem")
    if razem is None:
        razem = sum(int(a.get("razem", 0)) for a in agenci_wej.values())
    razem = int(razem)
    agenci = []
    for agent_id, a in agenci_wej.items():
        if isinstance(a, dict) and int(a.get("razem", 0)) > 0:
            agenci.append({
                "id": agent_id,
                "nazwa": nazwa_agenta(agent_id),
                "razem": int(a["razem"]),
                "slownie": liczba_slownie(a["razem"])["slownie"],
            })
    agenci.sort(key=lambda a: -a["razem"])
    sl = liczba_slownie(razem)
    na_pol = skrot_liczby(razem / polecenia_razem) if polecenia_razem > 0 else ""
    return {
        "razem": razem,
        "liczba": sl["liczba"],
        "jednostka": sl["jednostka"],
        "jednostka_slownie": sl["jednostka_slownie"],
        "slownie": sl["slownie"],
        "polecenia_razem": polecenia_razem,
        "na_polecenie": na_pol,
        "agenci": agenci,
        "kompletne": bool(t.get("kompletne", True)),
        "uwaga": uwaga_tokenow(dane, set(a["id"] for a in agenci), polecenia),
    }


def _agent_szacowany(a):
    """Agent liczony szacunkowo: szczegóły z rozmowami szacowanymi albo uwaga o szacunku."""
    def szukaj(x):
        if isinstance(x, dict):
            if x.get("rozmow_z_szacunkiem", 0) and x["rozmow_z_szacunkiem"] > 0:
                return True
            return any(szukaj(v) for v in x.values())
        return False
    if szukaj(a.get("szczegoly")):
        return True
    return any("szacunk" in str(u) for u in a.get("uwagi", []))


def _procenty(polecenia, z_danych):
    """Procenty całkowite razem 100: z danych, a gdy nie sumują się do 100, metodą największych reszt.

    Korekta na kartę: każdy agent z poleceniami ma co najmniej 1%, więc przy dwóch lub trzech
    agentach lider ma najwyżej 99% (98%); brakujące punkty odbiera się największemu.

    >>> _procenty({"a": 996, "b": 4}, {"a": 100, "b": 0})
    {'a': 99, 'b': 1}
    >>> _procenty({"a": 92, "b": 6, "c": 2}, {})
    {'a': 92, 'b': 6, 'c': 2}
    """
    ids = list(polecenia)
    if all(i in z_danych for i in ids) and sum(int(z_danych[i]) for i in ids) == 100:
        wynik = dict((i, int(z_danych[i])) for i in ids)
    else:
        suma = sum(polecenia.values())
        dokladne = dict((i, 100.0 * polecenia[i] / suma) for i in ids)
        wynik = dict((i, int(dokladne[i])) for i in ids)
        reszta = 100 - sum(wynik.values())
        for i in sorted(ids, key=lambda i: -(dokladne[i] - wynik[i]))[:reszta]:
            wynik[i] += 1
    for i in ids:
        if wynik[i] < 1:
            najwiekszy = max(ids, key=lambda j: wynik[j])
            wynik[najwiekszy] -= 1 - wynik[i]
            wynik[i] = 1
    return wynik


def udzial_do_dane(dane):
    """Sekcja DANE.udzial_agentow i lista agentów (malejąco)."""
    u = _wymagane(dane, ["udzial_agentow"])
    wszystkie = u.get("polecenia") or {}
    polecenia = dict((i, int(p)) for i, p in wszystkie.items() if int(p) > 0)
    agenci_wej = dane.get("agenci") or {}
    procenty = _procenty(polecenia, u.get("procent") or {}) if polecenia else {}
    agenci = []
    for agent_id, p in polecenia.items():
        info = agenci_wej.get(agent_id, {})
        plik = PLIKI_IKON.get(agent_id, agent_id.replace("_", ""))
        agenci.append({
            "id": agent_id,
            "nazwa": nazwa_agenta(agent_id),
            "procent": procenty[agent_id],
            "polecenia": p,
            "dni": int(info.get("dni_z_poleceniami", 0)),
            "ikona": "ikony/{}-color.svg".format(plik),
            "ikona_mono": "ikony/{}.svg".format(plik),
        })
    agenci.sort(key=lambda a: (-a["procent"], -a["polecenia"]))
    szacowani = [nazwa_agenta(i) for i in polecenia if _agent_szacowany(agenci_wej.get(i, {}))]
    if not szacowani:
        uwaga = ""
    elif len(szacowani) == 1:
        uwaga = "{} liczony szacunkowo.".format(szacowani[0])
    else:
        uwaga = "{} liczone szacunkowo.".format(" i ".join(szacowani))
    return {
        "agentow_w_uzyciu": len(agenci),
        "szacunek": bool(szacowani),
        "uwaga": uwaga,
        "agenci": agenci,
    }, polecenia


def polecenia_z_forma(n):
    """Liczba poleceń z odstępem tysięcy i formą rzeczownika.

    >>> polecenia_z_forma(1)
    '1 polecenie'
    >>> polecenia_z_forma(22).replace("\\u00a0", " ")
    '22 polecenia'
    >>> polecenia_z_forma(96079).replace("\\u00a0", " ")
    '96 079 poleceń'
    """
    return "{} {}".format(z_odstepem(n), forma_liczby(int(n), ("polecenie", "polecenia", "polecenia", "poleceń")))


def pola_udzialu(agenci):
    """Pola szablonów udziału agentów."""
    def agent(i):
        return agenci[i] if i < len(agenci) else None
    a1, a2, a3 = agent(0), agent(1), agent(2)
    return {
        "LIDER": a1["nazwa"] if a1 else None,
        "LIDER_PROC": str(a1["procent"]) if a1 else None,
        "LIDER_POLECENIA": z_odstepem(a1["polecenia"]) if a1 else None,
        "LIDER_POLECEN": polecenia_z_forma(a1["polecenia"]) if a1 else None,
        "DRUGI": a2["nazwa"] if a2 else None,
        "DRUGI_PROC": str(a2["procent"]) if a2 else None,
        "TRZECI": a3["nazwa"] if a3 else None,
        "TRZECI_PROC": str(a3["procent"]) if a3 else None,
        "RESZTA_PROC": str(100 - a1["procent"]) if a1 else None,
        "AGENTOW": str(len(agenci)),
        "AGENTOW_Z": LICZEBNIKI_NARZEDNIK.get(len(agenci), str(len(agenci))),
    }


# --------------------------------------------------------------------------- kalendarz (Seria, Okładka)

def liczba_dnia(n):
    """Liczba poleceń z jednego dnia: 1000-9999 bez odstępu, od 10 000 z twardą spacją.

    >>> liczba_dnia(1588)
    '1588'
    >>> liczba_dnia(96)
    '96'
    >>> liczba_dnia(12345).replace("\\u00a0", " ")
    '12 345'
    """
    n = int(n)
    return str(n) if 1000 <= n <= 9999 else z_odstepem(n)


def polecenia_dnia(n):
    """Polecenia z jednego dnia z formą rzeczownika.

    >>> [polecenia_dnia(n) for n in (1, 3, 22, 1588, 12, 0)]
    ['1 polecenie', '3 polecenia', '22 polecenia', '1588 poleceń', '12 poleceń', '0 poleceń']
    """
    return "{} {}".format(liczba_dnia(n), forma_liczby(int(n), ("polecenie", "polecenia", "polecenia", "poleceń")))


def data_slownie(iso):
    """'2026-01-27' -> '27 stycznia' (dopełniacz miesiąca, bez zera z przodu).

    >>> data_slownie("2026-01-27")
    '27 stycznia'
    >>> data_slownie("2026-12-05")
    '5 grudnia'
    """
    d = dt.date.fromisoformat(str(iso))
    return "{} {}".format(d.day, MIESIACE_DOP[d.month - 1])


def zakres_dat(od, do):
    """Zakres dat słownie: '13–19 lutego' (półpauza) w jednym miesiącu, '28 lutego – 5 marca' w dwóch.

    >>> zakres_dat("2026-02-13", "2026-02-19")
    '13–19 lutego'
    >>> zakres_dat("2026-02-28", "2026-03-05")
    '28 lutego – 5 marca'
    >>> zakres_dat("2026-03-05", "2026-03-05")
    '5 marca'
    """
    a, b = dt.date.fromisoformat(str(od)), dt.date.fromisoformat(str(do))
    if a == b:
        return data_slownie(od)
    if (a.year, a.month) == (b.year, b.month):
        return "{}\u2013{} {}".format(a.day, b.day, MIESIACE_DOP[b.month - 1])
    return "{} \u2013 {}".format(data_slownie(od), data_slownie(do))


def wybierz_urlop(urlopy, pierwszy_dzien):
    """Najdłuższy urlop (przy remisie późniejszy) bez rozruchu: `od` mniej niż 14 dni po pierwszym dniu.

    >>> u = [{"dni": 12, "od": "2026-01-17", "do": "2026-01-28"}, {"dni": 7, "od": "2026-02-13", "do": "2026-02-19"},
    ...      {"dni": 7, "od": "2026-05-01", "do": "2026-05-07"}]
    >>> wybierz_urlop(u, "2026-01-16")["od"]
    '2026-05-01'
    >>> wybierz_urlop(u[:1], "2026-01-16") is None
    True
    """
    start = dt.date.fromisoformat(str(pierwszy_dzien))
    wazne = [u for u in urlopy or []
             if (dt.date.fromisoformat(u["od"]) - start).days >= DNI_ROZRUCHU]
    if not wazne:
        return None
    return max(wazne, key=lambda u: (u["dni"], u["od"]))


def progi_natezenia(wartosci):
    """Tercyle liczby poleceń dni z agentem: [do_1, do_2]; poziom 3 powyżej. Zawsze progi[1] > progi[0].

    >>> progi_natezenia(list(range(1, 10)))
    [3, 6]
    >>> progi_natezenia([5, 5, 5])
    [5, 6]
    """
    s = sorted(w for w in wartosci if w > 0)
    if not s:
        return [0, 1]
    n = len(s)
    p0 = s[-(-n // 3) - 1]
    p1 = s[-(-2 * n // 3) - 1]
    return [p0, max(p1, p0 + 1)]


def kalendarz_do_dane(dane, polecenia_razem):
    """Sekcja DANE.kalendarz z pól wejściowych `kalendarz` i `dni` (umowa 1.1)."""
    kal = _wymagane(dane, ["kalendarz"])
    dni = _wymagane(dane, ["dni", "polecenia"])
    start = dt.date.fromisoformat(_wymagane(dane, ["dni", "od"]))
    pierwszy = kal.get("pierwszy_dzien")
    if not pierwszy:
        raise Blad("W danych nie ma dni z agentem (kalendarz.pierwszy_dzien jest pusty): karta Seria nie ma z czego powstać.")
    do_dnia = dane.get("do_dnia") or kal.get("ostatni_dzien") or pierwszy

    def idx(iso):
        return (dt.date.fromisoformat(str(iso)) - start).days

    do_idx = min(idx(do_dnia), len(dni) - 1)
    polecenia = [int(x) if i <= do_idx and x is not None else None for i, x in enumerate(dni)]
    aktywne = [x for x in polecenia if x]
    dni_z_agentem = int(kal.get("dni_z_agentem", len(aktywne)))

    p = kal.get("najdluzsza_passa") or {}
    passa = None
    if p.get("dni") and p.get("od"):
        passa = {"dni": p["dni"], "od": p["od"], "do": p["do"], "od_idx": idx(p["od"]), "do_idx": idx(p["do"])}
    n = kal.get("najlepszy_dzien")
    najlepszy = None
    if n and n.get("data"):
        najlepszy = {"data": n["data"], "idx": idx(n["data"]), "polecenia": int(n["polecenia"])}
    s = kal.get("najslabszy_dzien")
    najslabszy = None
    if s and s.get("data") and dni_z_agentem >= MIN_DNI_NAJSLABSZY and (not najlepszy or s["data"] != najlepszy["data"]):
        najslabszy = {"data": s["data"], "idx": idx(s["data"]), "polecenia": int(s["polecenia"])}
    u = wybierz_urlop(kal.get("urlopy"), pierwszy)
    urlop = None
    if u:
        urlop = {"od": u["od"], "do": u["do"], "od_idx": idx(u["od"]), "do_idx": idx(u["do"]), "dni": u["dni"]}
    return {
        "dni_w_roku": len(dni),
        "do_dnia": str(do_dnia),
        "do_dnia_idx": do_idx,
        "pierwszy_dzien": pierwszy,
        "pierwszy_idx": idx(pierwszy),
        "dni_z_agentem": dni_z_agentem,
        "polecenia": polecenia,
        "progi": progi_natezenia(aktywne),
        "passa": passa,
        "najlepszy": najlepszy,
        "najslabszy": najslabszy,
        "urlop": urlop,
        "polecenia_razem": int(polecenia_razem),
    }


def pola_serii(kalendarz, rok):
    """Pola szablonów Serii i Okładki; brakujące ujęcie = pole None (ujęcie znika)."""
    passa, urlop = kalendarz["passa"], kalendarz["urlop"]
    naj, slab = kalendarz["najlepszy"], kalendarz["najslabszy"]
    passa_ok = bool(passa) and passa["dni"] >= MIN_DNI_PASSY
    return {
        "ROK": str(rok),
        "PASSA_DNI": _dni(passa["dni"]) if passa_ok else None,
        "PASSA_OD": data_slownie(passa["od"]) if passa_ok else None,
        "PASSA_DO": data_slownie(passa["do"]) if passa_ok else None,
        "URLOP_ZAKRES": zakres_dat(urlop["od"], urlop["do"]) if urlop else None,
        "NAJLEPSZY_POLECENIA": polecenia_dnia(naj["polecenia"]) if naj else None,
        "NAJSLABSZY_DATA": data_slownie(slab["data"]) if slab else None,
        "NAJSLABSZY_POLECENIA": polecenia_dnia(slab["polecenia"]) if slab else None,
    }


def _plec_pasuje(warunek, plec):
    """warunek.plec = lista płci, przy których wpis pasuje (brak klucza = każda)."""
    dozwolone = (warunek or {}).get("plec")
    return dozwolone is None or plec in dozwolone


def pasujaca_seria(teksty, pola, plec):
    """Nagłówki Serii (numer = pozycja w pliku od 1) i pięć ujęć po podstawieniu (None = brak)."""
    sekcja = teksty.get("seria") or {}
    naglowki = []
    for numer, w in enumerate(sekcja.get("naglowki") or [], 1):
        if not _plec_pasuje(w.get("warunek"), plec):
            continue
        z = zloz_wariant(dict(w, id=numer), pola, plec)
        if z is not None:
            naglowki.append({"numer": numer, "etykieta": z["etykieta"], "tytul": z["tytul"],
                             "tresc": z["tresc"], "tekst": z["tekst"]})
    ujecia = {}
    for nazwa in UJECIA_SERII:
        w = (sekcja.get("ujecia") or {}).get(nazwa)
        z = zloz_wariant(dict(w, id=nazwa), pola, plec) if w else None
        ujecia[nazwa] = None if z is None else {"tytul": z["tytul"], "tresc": z["tresc"], "tekst": z["tekst"]}
    return naglowki, ujecia


def pasujaca_okladka(teksty, pola, plec):
    """Warianty Okładki pasujące do płci, z podstawionym rokiem."""
    wynik = []
    for w in (teksty.get("okladka") or {}).get("warianty") or []:
        if not _plec_pasuje(w.get("warunek"), plec):
            continue
        z = zloz_wariant(w, pola, plec)
        if z is not None:
            wynik.append(z)
    return wynik


# --------------------------------------------------------------------------- polecenia dziennie

JEDNOSCI = ["zero", "jeden", "dwa", "trzy", "cztery", "pięć", "sześć", "siedem", "osiem", "dziewięć"]
NASTKI = ["dziesięć", "jedenaście", "dwanaście", "trzynaście", "czternaście", "piętnaście",
          "szesnaście", "siedemnaście", "osiemnaście", "dziewiętnaście"]
DZIESIATKI = ["", "", "dwadzieścia", "trzydzieści", "czterdzieści", "pięćdziesiąt",
              "sześćdziesiąt", "siedemdziesiąt", "osiemdziesiąt", "dziewięćdziesiąt"]
SETKI = ["", "sto", "dwieście", "trzysta", "czterysta", "pięćset", "sześćset", "siedemset",
         "osiemset", "dziewięćset"]
MAX_SLOWNIE = 9999


def liczebnik_slownie(n):
    """Liczba całkowita 0-9999 słownie po polsku (mianownik, małe litery).

    >>> [liczebnik_slownie(n) for n in (0, 1, 12, 33, 339, 1000, 1588, 2000, 5012, 9999)]
    ['zero', 'jeden', 'dwanaście', 'trzydzieści trzy', 'trzysta trzydzieści dziewięć', 'tysiąc', \
'tysiąc pięćset osiemdziesiąt osiem', 'dwa tysiące', 'pięć tysięcy dwanaście', \
'dziewięć tysięcy dziewięćset dziewięćdziesiąt dziewięć']
    >>> liczebnik_slownie(10000)
    Traceback (most recent call last):
    ...
    ValueError: liczebnik_slownie obsługuje 0-9999, jest 10000
    """
    n = int(n)
    if not 0 <= n <= MAX_SLOWNIE:
        raise ValueError("liczebnik_slownie obsługuje 0-{}, jest {}".format(MAX_SLOWNIE, n))
    if n == 0:
        return JEDNOSCI[0]
    slowa = []
    tysiace, reszta = divmod(n, 1000)
    if tysiace:
        if tysiace == 1:
            slowa.append("tysiąc")
        else:
            slowa.append(JEDNOSCI[tysiace])
            slowa.append(forma_liczby(tysiace, ("tysiąc", "tysiące", "tysiące", "tysięcy")))
    setki, reszta = divmod(reszta, 100)
    if setki:
        slowa.append(SETKI[setki])
    if 10 <= reszta <= 19:
        slowa.append(NASTKI[reszta - 10])
    else:
        dz, j = divmod(reszta, 10)
        if dz:
            slowa.append(DZIESIATKI[dz])
        if j:
            slowa.append(JEDNOSCI[j])
    return " ".join(slowa)


def polecenia_dziennie_do_dane(polecenia_razem, dni_z_agentem):
    """Sekcja DANE.polecenia_dziennie (umowa 1.2): średnia dzienna z dni z agentem.

    >>> d = polecenia_dziennie_do_dane(111425, 329)
    >>> (d["srednio"], d["liczba"], d["slownie"])
    (338.7, 339, '339 poleceń')
    >>> d = polecenia_dziennie_do_dane(2140, 65)
    >>> (d["srednio"], d["liczba"], d["slownie"])
    (32.9, 33, '33 polecenia')
    """
    razem, dni = int(polecenia_razem), int(dni_z_agentem)
    dokladnie = razem / dni if dni > 0 else 0.0
    liczba = zaokraglij_int(dokladnie)
    return {
        "srednio": math.floor(dokladnie * 10 + 0.5) / 10,
        "liczba": liczba,
        "slownie": polecenia_dnia(liczba),
        "polecenia_razem": razem,
        "dni_z_agentem": dni,
    }


def pola_polecen_dziennie(pd):
    """Pola szablonów karty Polecenia dziennie; {LS} jest None powyżej 9999 (wariant znika).

    >>> p = pola_polecen_dziennie({"liczba": 339, "slownie": "339 poleceń"})
    >>> (p["L"], p["LS"], p["ROZKAZOW"])
    ('339', 'Trzysta trzydzieści dziewięć', 'rozkazów')
    >>> pola_polecen_dziennie({"liczba": 33, "slownie": "33 polecenia"})["ROZKAZOW"]
    'rozkazy'
    >>> pola_polecen_dziennie({"liczba": 12000, "slownie": "x"})["LS"] is None
    True
    """
    liczba = int(pd["liczba"])
    slownie = liczebnik_slownie(liczba) if liczba <= MAX_SLOWNIE else None
    return {
        "N": pd["slownie"],
        "L": liczba_dnia(liczba),
        "LS": slownie[0].upper() + slownie[1:] if slownie else None,
        "ROZKAZOW": forma_liczby(liczba, ("rozkaz", "rozkazy", "rozkazy", "rozkazów")),
    }


def pasujace_polecenia(teksty, pola, plec):
    """Nagłówek i warianty karty Polecenia dziennie pasujące do płci, po podstawieniu (nagłówek None, gdy go brak)."""
    sekcja = teksty.get("polecenia_dziennie") or {}
    naglowek = None
    if sekcja.get("naglowek"):
        z = zloz_wariant(dict(sekcja["naglowek"], id="naglowek"), pola, plec)
        if z is not None:
            naglowek = {"etykieta": z["etykieta"], "tytul": z["tytul"], "tresc": z["tresc"], "tekst": z["tekst"]}
    warianty = []
    for w in sekcja.get("warianty") or []:
        if not _plec_pasuje(w.get("warunek"), plec):
            continue
        z = zloz_wariant(w, pola, plec)
        if z is not None:
            warianty.append(z)
    return naglowek, warianty


# --------------------------------------------------------------------------- powiedzonka

# Formy przekleństw i obelg na karcie (z gwiazdką). Klucze to identyfikatory rodzin ze zbierz_dane.py.
# Zatwierdzone przez autora: k*@wa, d*bilu, id*oto. Pozostałe to PROPOZYCJE (zasada: pierwszą
# samogłoskę po pierwszej spółgłosce zastępuje gwiazdka; obelgi w wołaczu jak "d*bilu"), czekają
# na akcept autora.
FORMY_PRZEKLENSTW = {
    "kurwa": "k*@wa",
    "chuj": "ch*j",
    "pierdolic": "p*erdolić",
    "jebac": "j*bać",
    "pizda": "p*zda",
    "skurwysyn": "sk*rwysyn",
}
FORMY_OBELG = {
    "debil": "d*bilu",
    "idiota": "id*oto",
    "kretyn": "kr*tynie",
    "duren": "d*rniu",
    "matol": "m*tole",
    "imbecyl": "imb*cylu",
}

# Pula tłumaczeń ze Słownika polsko-agentowego (układ 11), zatwierdzona. Nic się tu nie dopisuje.
# (rodzaj klucza, klucz, tłumaczenie); kolejność jak w zatwierdzonym tekście karty.
TLUMACZENIA_SLOWNIKA = (
    ("zwrot", "no ale", "mam drobną uwagę"),
    ("zwrot", "i co", "czy mogę prosić o raport?"),
    ("przeklenstwo", "kurwa", "proszę o poprawkę"),
    ("zwrot", "nie wiem", "decyzję zostawiam Tobie"),
)
SLOWNIK_TOP = 30        # zwrot musi być w tylu najczęstszych (zwroty i przekleństwa razem)
SLOWNIK_MIN_LICZBA = 10
SLOWNIK_MIN_WIERSZY = 3

MAKS_ZWROTOW = 30       # tyle najczęstszych zwrotów trafia do DANE.powiedzonka.zwroty
MAKS_POCZATKOW = 8
MAKS_PYTAJACYCH = 5
TYPY_ROZMOWCY = ("BEZ OGRÓDEK", "Śledczy", "Poganiacz", "Dżentelmen", "Konkretny")
POGANIACZ_ZWROTY = ("dalej", "ok", "od razu")
GRUPA_NO_ALE = ("no ale", "nie wiem", "o co chodzi")   # środek skali termometru (układ 7)
LICZNIKI_POWIEDZONEK = ("zwroty", "grzecznosci", "pytajace", "poczatki", "przeklenstwa", "obelgi")


def _lista_liczb(licznik, maks=None, nazwy=None, co=""):
    """{klucz: liczba} -> [{tekst, liczba}] malejąco (remis alfabetycznie), tylko liczby > 0.

    nazwy: słownik id -> forma na karcie; nieznany klucz to błąd (na kartę trafiają tylko klucze
    ze stałych list)."""
    wynik = []
    for klucz, liczba in (licznik or {}).items():
        liczba = int(liczba)
        if liczba <= 0:
            continue
        if nazwy is not None:
            if klucz not in nazwy:
                raise Blad("W powiedzonka_surowe.{} jest nieznany klucz {!r} (spoza stałych list).".format(co, klucz))
            tekst = nazwy[klucz]
        else:
            tekst = str(klucz)
        wynik.append({"tekst": tekst, "liczba": liczba})
    wynik.sort(key=lambda w: (-w["liczba"], w["tekst"]))
    return wynik[:maks] if maks else wynik


def mediana_z_histogramu(histogram):
    """Mediana długości polecenia z histogramu {"12": 3, "5001+": 1}; parzysta liczba: średnia dwóch środkowych, połówka w górę."""
    pary = sorted((int(str(k).rstrip("+")), int(v)) for k, v in (histogram or {}).items() if int(v) > 0)
    n = sum(v for _, v in pary)
    if n == 0:
        return 0

    def kty(k):
        suma = 0
        for dlugosc, ile in pary:
            suma += ile
            if k < suma:
                return dlugosc
        return pary[-1][0]
    return zaokraglij_int((kty((n - 1) // 2) + kty(n // 2)) / 2.0)


def typ_rozmowcy(n, k, o, g, pytania_procent, zwrot1, k_najczestsze=None):
    """Typ rozmówcy (układ 12): pierwszy spełniony warunek wygrywa; pokrewne = do 2 kolejnych typów ze spełnionym warunkiem.

    Warunki po kolei: K/N >= 3% (BEZ OGRÓDEK), pytajnik >= 35% (Śledczy), zwrot nr 1 to dalej / ok / od razu
    (Poganiacz), G > K+O (Dżentelmen), w pozostałych przypadkach Konkretny (jego warunek jest zawsze spełniony,
    więc bywa typem pokrewnym).

    co_ktore_przeklenstwo = N / liczba NAJCZĘSTSZEGO przekleństwa (k_najczestsze, domyślnie K), bo karta
    pisze ją obok nazwy tego jednego przekleństwa: „k*@wa: co 15. polecenie”. null, gdy go nie ma.

    >>> t = typ_rozmowcy(85365, 5110, 146, 1081, 37.5, "dalej"); (t["nazwa"], t["pokrewne"], t["co_ktore_przeklenstwo"])
    ('BEZ OGRÓDEK', ['Śledczy', 'Poganiacz'], 17)
    >>> t = typ_rozmowcy(2140, 0, 0, 101, 44.0, "ok"); (t["nazwa"], t["pokrewne"], t["co_ktore_przeklenstwo"])
    ('Śledczy', ['Poganiacz', 'Dżentelmen'], None)
    >>> typ_rozmowcy(89179, 7739, 216, 1331, 41.2, "ok", 6126)["co_ktore_przeklenstwo"]
    15
    """
    spelnione = [
        n > 0 and k * 100 >= 3 * n,
        pytania_procent >= 35,
        zwrot1 in POGANIACZ_ZWROTY,
        g > k + o,
        True,
    ]
    wygrany = spelnione.index(True)
    pokrewne = [TYPY_ROZMOWCY[i] for i in range(wygrany + 1, len(TYPY_ROZMOWCY)) if spelnione[i]][:2]
    return {
        "nazwa": TYPY_ROZMOWCY[wygrany],
        "pokrewne": pokrewne,
        "co_ktore_przeklenstwo": (zaokraglij_int(n / float(k_najczestsze if k_najczestsze is not None else k))
                                  if (k_najczestsze if k_najczestsze is not None else k) > 0 else None),
    }


def slownik_powiedzonek(zwroty_wszystkie, przeklenstwa_wszystkie):
    """Wiersze Słownika polsko-agentowego: zwroty z gotowej puli, które są w top 30 (zwroty i przekleństwa razem)
    i mają co najmniej 10 wystąpień. Gdy takich wierszy jest mniej niż 3, układ 11 nie pasuje i lista jest pusta."""
    ranking = [(int(l), FORMY_PRZEKLENSTW.get(k, k) if rodzaj == "przeklenstwo" else k, rodzaj, k)
               for rodzaj, licznik in (("zwrot", zwroty_wszystkie), ("przeklenstwo", przeklenstwa_wszystkie))
               for k, l in (licznik or {}).items() if int(l) > 0]
    ranking.sort(key=lambda r: (-r[0], r[1]))
    liczby = dict(((rodzaj, k), l) for l, _t, rodzaj, k in ranking[:SLOWNIK_TOP])
    wiersze = []
    for rodzaj, klucz, tlumaczenie in TLUMACZENIA_SLOWNIKA:
        l = liczby.get((rodzaj, klucz), 0)
        if l >= SLOWNIK_MIN_LICZBA:
            wiersze.append({"mowisz": FORMY_PRZEKLENSTW[klucz] if rodzaj == "przeklenstwo" else klucz,
                            "liczba": l, "agent_slyszy": tlumaczenie})
    return wiersze if len(wiersze) >= SLOWNIK_MIN_WIERSZY else []


def uklady_powiedzonek(p, zwroty_wszystkie=None):
    """Numery układów karty Powiedzonka (1-20), których reguła „Dla kogo” jest spełniona (references/powiedzonka-uklady.md).

    p: DANE.powiedzonka bez pola pasuje; zwroty_wszystkie: pełna lista zwrotów (domyślnie p["zwroty"]).
    Zwraca listę posortowaną rosnąco.

    >>> p = {"polecenia": 2140, "zwroty": [{"tekst": "ok", "liczba": 64}], "przeklenstwa": [], "obelgi": [], "K": 0,
    ...      "O": 0, "G": 101, "przepraszam": 4, "podziekowania": 52, "pytania_procent": 44.0, "pytajace": [{"tekst": "x", "liczba": 6}],
    ...      "caps": 2, "poczatki": [{"tekst": "ok", "liczba": 64}, {"tekst": "a", "liczba": 21}, {"tekst": "zrób", "liczba": 18}],
    ...      "mediana_znakow": 54, "slownik": [], "grzecznosci": []}
    >>> uklady_powiedzonek(p)
    [1, 6, 8, 12, 14, 15, 18, 20]
    """
    z = [w["liczba"] for w in p["zwroty"]]
    t1 = z[0] if z else 0
    zwroty_od = lambda minimum: sum(1 for l in z if l >= minimum)
    przekl = p["przeklenstwa"][0]["liczba"] if p["przeklenstwa"] else 0
    n, k, o, g = p["polecenia"], p["K"], p["O"], p["G"]
    liczby = dict((w["tekst"], w["liczba"]) for w in (zwroty_wszystkie or p["zwroty"]))
    # układ 7: słowa z grup (grzeczności, środek skali, przekleństwa i obelgi), każde z co najmniej 10 wystąpieniami;
    # co najmniej 5 słów, z co najmniej dwóch grup
    grupy = [
        [w for w in p["grzecznosci"] if w["liczba"] >= 10],
        [t for t in GRUPA_NO_ALE if liczby.get(t, 0) >= 10],
        [w for w in p["przeklenstwa"] + p["obelgi"] if w["liczba"] >= 10],
    ]
    poczatki = p["poczatki"]
    warunki = {
        1: t1 >= 10,
        2: len(z) >= 5 and z[4] >= 20,
        3: zwroty_od(30) >= 7,
        4: zwroty_od(3) >= 4,
        5: k >= 20 and przekl > t1,
        6: g >= 10,
        7: sum(len(x) for x in grupy) >= 5 and sum(1 for x in grupy if x) >= 2,
        8: n >= 2000,
        9: zwroty_od(3) >= 3,
        10: zwroty_od(10) >= 4,
        11: len(p["slownik"]) >= SLOWNIK_MIN_WIERSZY,
        12: True,
        13: p["caps"] >= 5,
        14: bool(poczatki) and poczatki[0]["liczba"] >= 5 and len(poczatki) >= 3,
        15: 10 <= p["pytania_procent"] <= 90 and bool(p["pytajace"]),
        16: k + o >= 50,
        17: zwroty_od(10) >= 12,
        18: p["przepraszam"] + p["podziekowania"] >= 5,
        19: zwroty_od(3) >= 4,
        20: 10 <= p["mediana_znakow"] <= 500 and bool(z),
    }
    return [numer for numer in sorted(warunki) if warunki[numer]]


def powiedzonka_do_dane(s):
    """DANE.powiedzonka z powiedzonka_surowe (kształt jak dawna próbka karty) plus `pasuje`."""
    for pole in ("polecenia", "po_dniach", "pytania", "caps", "dlugosci") + LICZNIKI_POWIEDZONEK:
        if pole not in s:
            raise Blad("W powiedzonka_surowe brakuje pola {}.".format(pole))
    n = int(s["polecenia"])
    zwroty_wszystkie = _lista_liczb(s["zwroty"])
    przekl_wszystkie = _lista_liczb(s["przeklenstwa"], nazwy=FORMY_PRZEKLENSTW, co="przeklenstwa")
    obelgi = _lista_liczb(s["obelgi"], nazwy=FORMY_OBELG, co="obelgi")
    grzecznosci = _lista_liczb(s["grzecznosci"])
    k = sum(w["liczba"] for w in przekl_wszystkie)
    o = sum(w["liczba"] for w in obelgi)
    g = sum(w["liczba"] for w in grzecznosci)
    gl = dict((w["tekst"], w["liczba"]) for w in grzecznosci)
    pytania_procent = math.floor(100.0 * int(s["pytania"]) / n * 10 + 0.5) / 10 if n > 0 else 0.0
    zwroty = zwroty_wszystkie[:MAKS_ZWROTOW]
    p = {
        "polecenia": n,
        "dni": sum(1 for x in s["po_dniach"] if x > 0),
        "zwroty": zwroty,
        "przeklenstwa": przekl_wszystkie,
        "K": k,
        "obelgi": obelgi,
        "O": o,
        "grzecznosci": grzecznosci,
        "G": g,
        "przepraszam": gl.get("przepraszam", 0),
        "podziekowania": gl.get("dzięki", 0) + gl.get("dziękuję", 0),
        "pytania_procent": pytania_procent,
        "pytajace": _lista_liczb(s["pytajace"], MAKS_PYTAJACYCH),
        "caps": int(s["caps"]),
        "poczatki": _lista_liczb(s["poczatki"], MAKS_POCZATKOW),
        "mediana_znakow": mediana_z_histogramu(s["dlugosci"]),
        "typ": typ_rozmowcy(n, k, o, g, pytania_procent, zwroty[0]["tekst"] if zwroty else "",
                            przekl_wszystkie[0]["liczba"] if przekl_wszystkie else 0),
        "slownik": slownik_powiedzonek(s["zwroty"], s["przeklenstwa"]),
    }
    p["pasuje"] = uklady_powiedzonek(p, zwroty_wszystkie)
    return p


# --------------------------------------------------------------------------- rodzaj pracy i typ

# Kategorie Rodzaju pracy: identyfikatory ze zbierz_dane.py (IDY_KATEGORII), nazwy na karcie i numer wariantu
# tekstu (kolejność zatwierdzonej listy z 18.12). Wariant 10 („Mydło i powidło”) bierze ten, u kogo pierwsza
# kategoria ma mniej niż PROG_MYDLA procent.
KATEGORIE_RODZAJU = (
    ("ustawianie", "Ustawianie agenta"),
    ("kod", "Kod i automaty"),
    ("pisanie", "Pisanie"),
    ("obraz", "Obraz i wideo"),
    ("research", "Szukanie i research"),
    ("nauka", "Nauka i wyjaśnienia"),
    ("plan", "Plan i organizacja"),
    ("pieniadze", "Pieniądze i dokumenty"),
    ("zycie", "Życie codzienne"),
)
WARIANT_MYDLO = 10
PROG_MYDLA = 20
NAGLOWKI_RODZAJU = 3
NAGLOWKI_TYPU = 3
KATALOG_ZNAKOW = KATALOG_SKILLA / "karty" / "znaki"

OKNA_GODZIN = {
    "ranny_ptak": (4, 5, 6, 7, 8),
    "dzienny": (9, 10, 11, 12, 13, 14, 15, 16),
    "wieczorny": (17, 18, 19, 20, 21),
    "nocny_marek": (22, 23, 0, 1, 2, 3),
}
PROG_TELEGRAFISTY = 25          # polecenia krótsze niż tyle znaków
UDZIAL_ZRYWOWCA = 0.2           # najbardziej pracowite dni (ułamek dni z poleceniem)
PROSZE_DZIEKUJE = ("proszę", "dziękuję")
GRZECZNE = ("proszę", "dzięki", "dziękuję", "przepraszam")
POCHWALY = ("super", "brawo")   # plus „świetnie” z listy zwrotów

# 27 cech: (id, nazwa cechy, zwierzę, nazwa znaku zwierzęcia bez polskich znaków, „przeciętnie”, „bardzo mocno”, napis wartości).
# Granice i zwierzęta z tabeli „4. Typ: 27 cech” (listy-i-teksty-2026-12-18.html). Kolejność jak w tabeli:
# przy remisie siły wygrywa cecha wyżej. {W} = wartość cechy jako procent albo liczba. Napis wartości jak w tekście
# zwierzęcia (Jeż: „po 17:00”, choć liczone jest 17:00-22:00).
CECHY = (
    ("ranny_ptak", "ranny ptak", "Skowronek", "skowronek", 12, 35, "{W} poleceń między 4:00 a 9:00"),
    ("dzienny", "dzienny", "Pszczoła", "pszczola", 60, 85, "{W} poleceń między 9:00 a 17:00"),
    ("wieczorny", "wieczorny", "Jeż", "jez", 25, 50, "{W} poleceń po 17:00"),
    ("nocny_marek", "nocny marek", "Sowa", "sowa", 10, 35, "{W} poleceń między 22:00 a 4:00"),
    ("codzienny", "codzienny", "Mrówka", "mrowka", 50, 90, "{W} dni z pracą"),
    ("zrywowiec", "zrywowiec", "Zając", "zajac", 45, 75, "{W} poleceń w 20% dni"),
    ("weekendowiec", "weekendowiec", "Wydra", "wydra", 35, 60, "{W} poleceń w weekend"),
    ("pon_pt", "od poniedziałku do piątku", "Koń", "kon", 12, 1, "{W} poleceń w weekend"),
    ("telegrafista", "telegrafista", "Dzięcioł", "dzieciol", 30, 60, "{W} poleceń poniżej 25 znaków"),
    ("gawedziarz", "gawędziarz", "Słowik", "slowik", 120, 350, "{W} znaków w typowym poleceniu"),
    ("pytacz", "pytacz", "Kot", "kot", 40, 65, "{W} poleceń z pytajnikiem"),
    ("wklejacz", "wklejacz", "Sroka", "sroka", 20, 45, "{W} poleceń z wklejonym tekstem"),
    ("nerwy", "nerwy", "Smok", "smok", 1, 8, "{W} przekleństw i poleceń WIELKIMI LITERAMI na 100 poleceń"),
    ("dyplomata", "dyplomata", "Gołąb", "golab", 3, 15, "{W} grzeczności na 100 poleceń"),
    ("kibic", "kibic", "Foka", "foka", 2, 8, "{W} pochwał na 100 poleceń"),
    ("stoik", "stoik", "Żółw", "zolw", 1.5, 0.1, "{W} słów emocji na 100 poleceń"),
    ("poganiacz", "poganiacz", "Owczarek", "owczarek", 3, 12, "{W} poleceń „dalej”, „ok”, „rób” na 100 poleceń"),
    ("delegujacy", "delegujący", "Wilk", "wilk", 15, 45, "{W} rozmów z jednym wielkim zadaniem"),
    ("czyscic", "czyściciel", "Jaszczurka", "jaszczurka", 0.5, 3, "{W} zerwań rozmowy na 100 poleceń"),
    ("zongler", "żongler modeli", "Ośmiornica", "osmiornica", 0.2, 1.5, "{W} zmian modelu na 100 poleceń"),
    ("budowniczy", "budowniczy", "Bóbr", "bobr", 45, 80, "{W} rozmów o kodzie"),
    ("pisarz", "pisarz", "Kruk", "kruk", 15, 45, "{W} rozmów o pisaniu"),
    ("badacz", "badacz", "Borsuk", "borsuk", 15, 45, "{W} rozmów o szukaniu i nauce"),
    ("rezyser", "reżyser", "Paw", "paw", 3, 25, "{W} rozmów o obrazie i wideo"),
    ("majster", "majster agenta", "Pająk", "pajak", 8, 35, "{W} rozmów o ustawianiu agenta"),
    ("organizator", "organizator", "Wiewiórka", "wiewiorka", 10, 35, "{W} rozmów o planach i pieniądzach"),
    ("rozmowca", "rozmówca", "Papuga", "papuga", 5, 30, "{W} rozmów o życiu codziennym"),
)
CECHY_PROCENTOWE = frozenset(c[0] for c in CECHY) - {"gawedziarz", "nerwy", "dyplomata", "kibic", "stoik",
                                                      "poganiacz", "czyscic", "zongler"}
RANKING_TYPU = 5

# 6 atrybutów karty końcowej: (id = nazwa pliku karty/znaki/atrybuty/<id>.svg, nazwa na karcie, „przeciętnie”, „bardzo mocno”,
# zwierzęta, których cechę atrybut by powtarzał). Siła jak przy cechach typu: (wartość − przeciętnie) / (bardzo mocno −
# przeciętnie). Wartości (wartosci_atrybutow): seria = najdłuższa passa w dniach (kalendarz.passa.dni); przeklenstwa =
# przekleństwa (K) na 100 poleceń; od-nowa = /clear i /new na 100 poleceń (licznik Jaszczurki); pora = odległość mediany
# godziny pierwszego polecenia dnia od 9:00 w godzinach (licznik Skowronka; liczona po kole doby, więc najwyżej 12);
# polecenia = średnio poleceń dziennie (polecenia_dziennie.srednio); slowo = wystąpienia najczęstszego zwrotu
# (powiedzonka.zwroty[0]) na 100 poleceń. Kolejność listy rozstrzyga remis.
ATRYBUTY = (
    ("seria", "Seria dni", 14, 120, ("Mrówka",)),
    ("przeklenstwa", "Przekleństwa", 1, 8, ("Smok",)),
    ("od-nowa", "Od nowa", 0.5, 3, ("Jaszczurka",)),
    ("pora", "Pora startu", 1.5, 4, ("Skowronek", "Sowa")),
    ("polecenia", "Polecenia dziennie", 30, 300, ()),
    ("slowo", "Słowo roku", 3, 10, ("Owczarek",)),
)
KATALOG_ATRYBUTOW = KATALOG_ZNAKOW / "atrybuty"


def procenty_calkowite(liczby):
    """Liczby -> procenty całkowite, razem 100 (metoda największych reszt; remis reszt: większa liczba, potem wcześniejsza).

    >>> procenty_calkowite([1, 1, 1])
    [34, 33, 33]
    >>> procenty_calkowite([50, 30, 20])
    [50, 30, 20]
    >>> sum(procenty_calkowite([7, 11, 13, 17, 19, 23, 29]))
    100
    >>> procenty_calkowite([0, 0])
    [0, 0]
    """
    suma = sum(liczby)
    if suma <= 0:
        return [0] * len(liczby)
    cale = [l * 100 // suma for l in liczby]
    reszty = [l * 100 % suma for l in liczby]
    for i in sorted(range(len(liczby)), key=lambda i: (-reszty[i], -liczby[i], i))[:100 - sum(cale)]:
        cale[i] += 1
    return cale


def procent_tekst(x):
    """Procent do tekstu: całkowity, a poniżej 1% (ale nie zero) z jednym miejscem po przecinku.

    >>> [procent_tekst(x) for x in (97.3, 41.5, 0, 0.4, 99.7, 12)]
    ['97%', '42%', '0%', '0,4%', '100%', '12%']
    """
    if 0 < x < 1:
        return "{:.1f}%".format(x).replace(".", ",")
    return "{}%".format(zaokraglij_int(x))


def mediana_liczb(wartosci):
    """Mediana listy liczb (parzysta liczba: średnia dwóch środkowych); None dla pustej.

    >>> mediana_liczb([5, 1, 3]), mediana_liczb([4, 1, 3, 2]), mediana_liczb([])
    (3, 2.5, None)
    """
    s = sorted(wartosci)
    if not s:
        return None
    n = len(s)
    return s[n // 2] if n % 2 else (s[n // 2 - 1] + s[n // 2]) / 2.0


def godzina_tekst(minuty):
    """Minuta doby -> 'H:MM', w dół do 5 minut.

    >>> godzina_tekst(4 * 60 + 33), godzina_tekst(0), godzina_tekst(23 * 60 + 59)
    ('4:30', '0:00', '23:55')
    """
    m = int(minuty) // 5 * 5
    return "{}:{:02d}".format(m // 60, m % 60)


class BrakRozpoznanych(Blad):
    """Żadna rozmowa nie ma rozpoznanego rodzaju: kart Rodzaj pracy i Typ nie da się złożyć (zloz() tylko ostrzega)."""


def rodzaj_pracy_do_dane(rt):
    """DANE.rodzaj_pracy z rodzaj_typ_surowe (kształt jak dawna próbka: jednostka, kategorie, nieprzypisane).

    Procenty liczone wśród rozmów z rozpoznanym rodzajem (mianownik bez nieprzypisanych), razem 100 (metoda największych
    reszt). Nieprzypisane nie wchodzą do procentów ani do grupy „Pozostałe” na karcie: `nieprzypisane` w DANE jest 0
    (karta dodaje je do „Pozostałych”), a liczba takich rozmów leży w `rozmowy_nieprzypisane`.

    Zwraca (dane, udzialy, procenty, id pierwszej kategorii): udzialy = {id kategorii: dokładny procent rozmów
    rozpoznanych} do cech Typu, procenty = {id kategorii: procent całkowity z karty}."""
    r = rt.get("rozmowy")
    if not isinstance(r, dict) or "kategorie" not in r:
        raise Blad("W rodzaj_typ_surowe brakuje pola rozmowy.kategorie.")
    obce = set(r["kategorie"]) - set(k[0] for k in KATEGORIE_RODZAJU)
    if obce:
        raise Blad("W rodzaj_typ_surowe.rozmowy.kategorie jest nieznany klucz (spoza stałej listy).")
    liczby = [int(r["kategorie"].get(k[0], 0)) for k in KATEGORIE_RODZAJU]
    nieprzypisane = int(r.get("nieprzypisane", 0))
    rozpoznane = sum(liczby)
    if rozpoznane + nieprzypisane != int(r.get("razem", rozpoznane + nieprzypisane)):
        raise Blad("Rodzaj pracy: kategorie i nieprzypisane nie sumują się do liczby rozmów.")
    if rozpoznane <= 0:
        raise BrakRozpoznanych("Rodzaj pracy: żadna rozmowa nie ma rozpoznanego rodzaju (nieprzypisanych: {}).".format(
            nieprzypisane))
    proc = procenty_calkowite(liczby)
    kolejnosc = sorted(range(len(KATEGORIE_RODZAJU)), key=lambda i: (-proc[i], -liczby[i], i))
    dane = {
        "jednostka": "rozmów",
        "kategorie": [{"nazwa": KATEGORIE_RODZAJU[i][1], "procent": proc[i]} for i in kolejnosc],
        "nieprzypisane": 0,
        "rozmowy_nieprzypisane": nieprzypisane,
    }
    udzialy = dict((KATEGORIE_RODZAJU[i][0], 100.0 * liczby[i] / rozpoznane) for i in range(len(KATEGORIE_RODZAJU)))
    procenty = dict((KATEGORIE_RODZAJU[i][0], proc[i]) for i in range(len(KATEGORIE_RODZAJU)))
    return dane, udzialy, procenty, KATEGORIE_RODZAJU[kolejnosc[0]][0]


def wartosci_cech(dane, rt, udzialy, kalendarz):
    """Wartości 27 cech Typu: {id: liczba albo None}, plus pomocnicze liczniki do tekstów.

    Definicje (ustalone, references/dane-kart.md): pora = udział poleceń w przedziale godzin; codzienny = dni z agentem
    / dni od pierwszego dnia z agentem do ostatniego dnia danych; zrywowiec = udział poleceń w 20% dni z największą
    liczbą poleceń; weekendowiec i koń = udział poleceń w soboty i niedziele; telegrafista = polecenia krótsze niż 25
    znaków; gawędziarz = mediana długości; pytacz = polecenia z „?”; wklejacz = polecenia z wklejką (razem z liniami
    złożonymi tylko z wklejki); nerwy, dyplomata, kibic, stoik na 100 poleceń z liczników Powiedzonek; poganiacz =
    polecenia złożone tylko z „dalej”, „ok”, „okej”, „rób” na 100; delegujący = udział rozmów z najwyżej 3 poleceniami
    i długim pierwszym; czyściciel i żongler = /clear (i /new) oraz /model na 100 poleceń (mianownik jak przy innych cechach, bez „/” i „!”; tak liczono w tabeli z 18.12); reszta = udziały
    kategorii Rodzaju pracy (wśród rozmów z rozpoznanym rodzajem)."""
    pw = dane.get("powiedzonka_surowe") or {}
    n = int(rt.get("polecenia", 0))
    np_ = int(pw.get("polecenia", 0))
    w = {}
    pomoc = {}

    def proc(licz, mian):
        return 100.0 * licz / mian if mian > 0 else None

    godziny = rt.get("godziny") or [0] * 24
    z_godzina = sum(godziny)
    for cecha, okno in OKNA_GODZIN.items():
        w[cecha] = proc(sum(godziny[h] for h in okno), z_godzina)
    dni_z_agentem = int(kalendarz.get("dni_z_agentem", 0))
    zakres = int(kalendarz["do_dnia_idx"]) - int(kalendarz["pierwszy_idx"]) + 1
    w["codzienny"] = proc(dni_z_agentem, zakres)
    po_dniach = sorted((int(x) for x in pw.get("po_dniach", []) if int(x) > 0), reverse=True)
    if po_dniach and np_ > 0:
        k = max(1, int(math.ceil(UDZIAL_ZRYWOWCA * len(po_dniach) - 1e-9)))
        w["zrywowiec"] = proc(sum(po_dniach[:k]), sum(po_dniach))
    else:
        w["zrywowiec"] = None
    dt_ = rt.get("dni_tygodnia") or [0] * 7
    weekend = proc(int(dt_[5]) + int(dt_[6]), sum(dt_))
    w["weekendowiec"] = w["pon_pt"] = weekend
    dlugosci = pw.get("dlugosci") or {}
    krotkie = sum(int(v) for k, v in dlugosci.items() if int(str(k).rstrip("+")) < PROG_TELEGRAFISTY)
    w["telegrafista"] = proc(krotkie, sum(int(v) for v in dlugosci.values()))
    w["gawedziarz"] = float(mediana_z_histogramu(dlugosci)) if dlugosci else None
    w["pytacz"] = proc(int(pw.get("pytania", 0)), np_)
    wk, wk_same = int(rt.get("wklejki", 0)), int(rt.get("wklejki_same", 0))
    w["wklejacz"] = proc(wk + wk_same, n + wk_same)

    k_sum = sum(int(v) for v in (pw.get("przeklenstwa") or {}).values())
    caps = int(pw.get("caps", 0))
    g = pw.get("grzecznosci") or {}
    zw = pw.get("zwroty") or {}
    grzeczne = sum(int(g.get(x, 0)) for x in GRZECZNE)
    pochwaly = sum(int(g.get(x, 0)) for x in POCHWALY) + int(zw.get("świetnie", 0))
    na100 = lambda x: 100.0 * x / np_ if np_ > 0 else None
    w["nerwy"] = na100(k_sum + caps)
    w["dyplomata"] = na100(grzeczne)
    w["kibic"] = na100(pochwaly)
    w["stoik"] = na100(k_sum + caps + grzeczne + pochwaly)
    w["poganiacz"] = proc(int(rt.get("poganiacz", 0)), n)
    r = rt.get("rozmowy") or {}
    w["delegujacy"] = proc(int(r.get("delegujace", 0)), int(r.get("razem", 0)))
    w["czyscic"] = proc(int(rt.get("clear", 0)), n)
    w["zongler"] = proc(int(rt.get("model", 0)), n)
    u = udzialy
    w["budowniczy"] = u["kod"]
    w["pisarz"] = u["pisanie"]
    w["badacz"] = u["research"] + u["nauka"]
    w["rezyser"] = u["obraz"]
    w["majster"] = u["ustawianie"]
    w["organizator"] = u["plan"] + u["pieniadze"]
    w["rozmowca"] = u["zycie"]
    pomoc.update({
        "K": k_sum, "caps": caps, "polecenia_pw": np_, "pochwaly": pochwaly,
        "prosze_dziekuje": sum(int(g.get(x, 0)) for x in PROSZE_DZIEKUJE),
        "poganiacz": int(rt.get("poganiacz", 0)), "clear": int(rt.get("clear", 0)), "model": int(rt.get("model", 0)),
        "mediana_znakow": mediana_z_histogramu(dlugosci) if dlugosci else None,
        "pierwsza_minuta": mediana_liczb([int(x) for x in rt.get("pierwsze_minuty", []) if int(x) >= 0]),
        "passa": (kalendarz.get("passa") or {}).get("dni"),
    })
    return w, pomoc


def sila_cechy(wartosc, przecietnie, bardzo_mocno):
    """(wartość − przeciętnie) / (bardzo mocno − przeciętnie); dla cech „im mniej, tym mocniej” działa sam.

    >>> round(sila_cechy(97.3, 50, 90), 2), round(sila_cechy(1, 12, 1), 2), round(sila_cechy(9.1, 1.5, 0.1), 2)
    (1.18, 1.0, -5.43)
    """
    return (wartosc - przecietnie) / float(bardzo_mocno - przecietnie)


def pola_typu(cecha, wartosc, pomoc):
    """Wszystkie pola szablonów tekstów Typu dla jednej cechy (None = pola nie da się policzyć)."""
    cid = cecha[0]
    proc_ = procent_tekst(wartosc) if cid in CECHY_PROCENTOWE else None
    k, poch = pomoc["K"], pomoc["pochwaly"]
    minuta = pomoc["pierwsza_minuta"]
    return {
        "ZWIERZE": cecha[2],
        "W": proc_,
        "PASSA": _dni(int(pomoc["passa"])) if pomoc["passa"] else None,
        "GODZINA": godzina_tekst(minuta) if minuta is not None else None,
        "UDZIAL": ("Połowa" if 45 <= wartosc < 55 else procent_tekst(wartosc)) if cid == "zrywowiec" else None,
        "ZNAKI": str(pomoc["mediana_znakow"]) if pomoc["mediana_znakow"] is not None else None,
        "PROSZE_DZIEKUJE": liczba_dnia(pomoc["prosze_dziekuje"]),
        "POCHWAL": "{} {}".format(liczba_dnia(poch), forma_liczby(poch, ("pochwała", "pochwały", "pochwały", "pochwał"))),
        "PRZEKLENSTW": "{} {}".format(liczba_dnia(k), forma_liczby(
            k, ("przekleństwo", "przekleństwa", "przekleństwa", "przekleństw"))),
        "POCHWAL_TYLKO": "ani jednej pochwały" if poch == 0 else "tylko {} {}".format(
            liczba_dnia(poch), forma_liczby(poch, ("pochwała", "pochwały", "pochwały", "pochwał"))),
        "CO_ILE": liczba_dnia(round(pomoc["polecenia_pw"] / float(k + pomoc["caps"])))
        if k + pomoc["caps"] > 0 and pomoc["polecenia_pw"] > 0 else None,
        "DALEJ": liczba_dnia(pomoc["poganiacz"]),
        "CLEAR": liczba_dnia(pomoc["clear"]),
        "ZMIAN_MODELU": "{} {}".format(liczba_dnia(pomoc["model"]), forma_liczby(
            pomoc["model"], ("zmiana modelu", "zmiany modelu", "zmiany modelu", "zmian modelu"))),
    }


def wartosc_cechy_tekst(cecha, wartosc, pola):
    """Wartość cechy jako napis „jak w tekście” (DANE.typ.wartosc): „97% dni z pracą”."""
    if cecha[0] in CECHY_PROCENTOWE:
        w = pola["W"]
    elif cecha[0] == "gawedziarz":
        w = pola["ZNAKI"]
    else:
        w = ("{:.1f}" if wartosc >= 0.1 else "{:.2f}").format(wartosc).replace(".", ",")
    return cecha[6].replace("{W}", w)


def typ_do_dane(dane, rt, udzialy, kalendarz, sekcja_tekstow, plec, uwagi, wyb, losuj):
    """DANE.typ i teksty Typu. Zwraca (typ, teksty_typ, pasujace).

    Smok wygrywa jak każda cecha: 40 przekleństw i 60 poleceń caps na 1000 poleceń daje N = 1000 / 100 = 10.

    >>> import json
    >>> sekcja = json.load(open(KATALOG_SKILLA / "dane" / "teksty.json", encoding="utf-8"))["typ"]
    >>> dane = {"powiedzonka_surowe": {"polecenia": 1000, "przeklenstwa": {"kurwa": 40}, "caps": 60}}
    >>> zero = dict((k[0], 0) for k in KATEGORIE_RODZAJU)
    >>> kal = {"dni_z_agentem": 0, "do_dnia_idx": 10, "pierwszy_idx": 0}
    >>> typ, teksty, _ = typ_do_dane(dane, {"polecenia": 1000}, zero, kal, sekcja, "m", [], {}, False)
    >>> typ["zwierze"], typ["ranking"][0]["zwierze"]
    ('Smok', 'Smok')
    >>> typ["plik"], typ["znak"]
    ('smok', 'smok')
    >>> teksty["tresc"][:30]
    'W co 10. poleceniu klniesz alb'
    """
    wartosci, pomoc = wartosci_cech(dane, rt, udzialy, kalendarz)
    policzone = []
    for i, cecha in enumerate(CECHY):
        w = wartosci.get(cecha[0])
        if w is None:
            continue
        policzone.append((sila_cechy(w, cecha[4], cecha[5]), i, cecha, w))
    if not policzone:
        raise Blad("Typ: żadnej cechy nie da się policzyć z danych.")
    policzone.sort(key=lambda x: (-round(x[0], 9), x[1]))
    teksty_zwierzat = dict((z.get("cecha"), z) for z in (sekcja_tekstow.get("zwierzeta") or []))
    zwyciezca = None
    for sila, i, cecha, w in policzone:
        szablon = teksty_zwierzat.get(cecha[0])
        if szablon is None:
            raise Blad("Brak tekstu zwierzęcia dla cechy {} w teksty.json (typ.zwierzeta).".format(cecha[0]))
        if szablon.get("tytul") != cecha[2]:
            raise Blad("Tekst cechy {} ma tytuł {!r}, a zwierzę to {}.".format(cecha[0], szablon.get("tytul"), cecha[2]))
        pola = pola_typu(cecha, w, pomoc)
        wariant = zloz_wariant(dict(szablon, id=cecha[0]), pola, plec)
        if wariant is None:
            uwagi.append("Zwierzę {} nie ma policzalnych liczb do tekstu: typem zostaje następna cecha.".format(cecha[2]))
            continue
        zwyciezca = (sila, cecha, w, pola, wariant)
        break
    if zwyciezca is None:
        raise Blad("Typ: żadna cecha nie ma tekstu, który da się złożyć z danych.")
    sila, cecha, w, pola, wariant = zwyciezca

    naglowki = []
    for numer, szablon in enumerate(sekcja_tekstow.get("naglowki") or [], 1):
        t = wypelnij(szablon, pola, plec)
        if t is not None:
            sprawdz_nawiasy(t, "nagłówek typu {}".format(numer))
            naglowki.append({"numer": numer, "tekst": t})
    if not naglowki:
        raise Blad("Typ: brak nagłówków w teksty.json (typ.naglowki).")
    naglowek = wybierz_numerowany(naglowki, wyb.get("typ_naglowek"), losuj, "typ_naglowek")

    typ = {
        "zwierze": cecha[2],
        "plik": cecha[3],
        "cecha": cecha[1],
        "wartosc": wartosc_cechy_tekst(cecha, w, pola),
        "sila": round(sila, 2),
        "ranking": [{"zwierze": c[2], "sila": round(s, 2)} for s, _i, c, _w in policzone[:RANKING_TYPU]],
    }
    typ["znak"] = nazwa_znaku(typ["plik"])
    if not typ["znak"]:
        typ["odznaka_brak"] = True
        uwagi.append("Brak znaku karty/znaki/{}.svg (zwierzę {}): karty Typ i końcowa nie pokażą znaku.".format(
            cecha[3], cecha[2]))
    typ["uwagi"] = list(uwagi)
    teksty = {"naglowek": naglowek["tekst"], "tresc": wariant["tresc"]}
    return typ, teksty, {"naglowki": naglowki, "zwierze": cecha[2], "tresc": wariant["tresc"],
                         "policzone": policzone, "wybrany_naglowek": naglowek["numer"]}


def nazwa_znaku(plik, katalog=None):
    """DANE.typ.znak: nazwa pliku znaku karty/znaki/<znak>.svg, czyli nazwa z tabeli cech (końcówkę „-a”/„-b”,
    gdyby była, zdejmuje); "" gdy takiego pliku znaku nie ma (karty pokazują wtedy tylko tekst).

    >>> import tempfile, pathlib
    >>> k = pathlib.Path(tempfile.mkdtemp())
    >>> for n in ("borsuk", "kot"): (k / (n + ".svg")).touch()
    >>> nazwa_znaku("borsuk-a", k), nazwa_znaku("borsuk-b", k), nazwa_znaku("kot", k)
    ('borsuk', 'borsuk', 'kot')
    >>> nazwa_znaku("jednorozec", k), nazwa_znaku("", k)
    ('', '')
    >>> nazwa_znaku("mrowka"), nazwa_znaku("paw-b"), nazwa_znaku("wiewiorka-a")
    ('mrowka', 'paw', 'wiewiorka')
    """
    katalog = KATALOG_ZNAKOW if katalog is None else katalog
    znak = re.sub(r"-[ab]$", "", plik or "")
    return znak if znak and (katalog / (znak + ".svg")).is_file() else ""


def wartosci_atrybutow(kalendarz, polecenia_dziennie, powiedzonka, wartosci, pomoc):
    """Wartości 6 atrybutów karty końcowej: {id: liczba albo None (brak danych)}; definicje przy stałej ATRYBUTY.

    >>> kal = {"passa": {"dni": 327}}
    >>> pd = {"srednio": 338.7, "dni_z_agentem": 329}
    >>> pw = {"polecenia": 1000, "K": 80, "zwroty": [{"tekst": "ok", "liczba": 90}]}
    >>> w = wartosci_atrybutow(kal, pd, pw, {"czyscic": 2.5}, {"pierwsza_minuta": 7 * 60 + 30})
    >>> [(k, round(v, 2)) for k, v in sorted(w.items())]
    [('od-nowa', 2.5), ('polecenia', 338.7), ('pora', 1.5), ('przeklenstwa', 8.0), ('seria', 327.0), ('slowo', 9.0)]
    >>> w = wartosci_atrybutow({"passa": None}, {"srednio": 0.0, "dni_z_agentem": 0}, None, {"czyscic": None}, {})
    >>> sorted(k for k, v in w.items() if v is None)
    ['od-nowa', 'polecenia', 'pora', 'przeklenstwa', 'seria', 'slowo']
    >>> wartosci_atrybutow(kal, pd, pw, {}, {"pierwsza_minuta": 23 * 60})["pora"]
    10.0
    """
    w = dict((a[0], None) for a in ATRYBUTY)
    passa = kalendarz.get("passa")
    if passa and passa.get("dni"):
        w["seria"] = float(passa["dni"])
    n = int(powiedzonka["polecenia"]) if powiedzonka else 0
    if n > 0:
        w["przeklenstwa"] = 100.0 * powiedzonka["K"] / n
        if powiedzonka.get("zwroty"):
            w["slowo"] = 100.0 * powiedzonka["zwroty"][0]["liczba"] / n
    if wartosci.get("czyscic") is not None:
        w["od-nowa"] = float(wartosci["czyscic"])
    minuta = pomoc.get("pierwsza_minuta")
    if minuta is not None:
        odleglosc = abs(minuta / 60.0 - 9.0)
        w["pora"] = min(odleglosc, 24.0 - odleglosc)
    if int(polecenia_dziennie.get("dni_z_agentem", 0)) > 0:
        w["polecenia"] = float(polecenia_dziennie["srednio"])
    return w


def wybierz_atrybut(wartosci, zwierze, wymuszony=None):
    """Atrybut karty końcowej: (id, nazwa, siła, ranking) albo None, gdy żaden atrybut nie ma danych.

    Wygrywa atrybut o największej sile; remis wygrywa wcześniejszy na liście ATRYBUTY. Atrybut, który powtarza cechę
    zwierzęcia, odpada (Mrówka: seria, Smok: przeklenstwa, Jaszczurka: od-nowa, Skowronek i Sowa: pora, Owczarek:
    slowo), atrybut bez wartości też. `wymuszony` (--wybor atrybut=<id>) bierze ten jeden, a gdy odpada albo nie ma
    danych, zgłasza Blad. Ranking = [(id, nazwa, siła)] malejąco, bez odpadłych.

    >>> w = {"seria": 327.0, "przeklenstwa": 8.7, "od-nowa": 1.2, "pora": 2.0, "polecenia": 338.7, "slowo": 9.7}
    >>> a = wybierz_atrybut(w, "Mrówka")
    >>> a[0], round(a[2], 2), [r[0] for r in a[3]]
    ('polecenia', 1.14, ['polecenia', 'przeklenstwa', 'slowo', 'od-nowa', 'pora'])
    >>> [r[0] for r in wybierz_atrybut(w, "Smok")[3]]
    ['seria', 'polecenia', 'slowo', 'od-nowa', 'pora']
    >>> [r[0] for r in wybierz_atrybut(w, "Owczarek")[3]]
    ['seria', 'polecenia', 'przeklenstwa', 'od-nowa', 'pora']
    >>> [r[0] for r in wybierz_atrybut(w, "Jaszczurka")[3]], [r[0] for r in wybierz_atrybut(w, "Sowa")[3]]
    (['seria', 'polecenia', 'przeklenstwa', 'slowo', 'pora'], ['seria', 'polecenia', 'przeklenstwa', 'slowo', 'od-nowa'])
    >>> w2 = dict(w, polecenia=None, przeklenstwa=None, slowo=None, **{"od-nowa": None})
    >>> wybierz_atrybut(w2, "Skowronek")[0], wybierz_atrybut(w2, "Mrówka")[0]
    ('seria', 'pora')
    >>> wybierz_atrybut(w2, "Skowronek", "seria")[0]
    'seria'
    >>> for z, a in (("Mrówka", "seria"), ("Sowa", "pora"), ("Jeż", "slowo"), ("Jeż", "nic")):
    ...     try:
    ...         wybierz_atrybut(w2, z, a)
    ...     except Blad as e:
    ...         print(e)
    --wybor atrybut=seria: Mrówka ma już tę cechę, atrybut nie może jej powtarzać.
    --wybor atrybut=pora: Sowa ma już tę cechę, atrybut nie może jej powtarzać.
    --wybor atrybut=slowo: w danych nie ma z czego go policzyć.
    --wybor: nieznany atrybut 'nic' (są: seria, przeklenstwa, od-nowa, pora, polecenia, slowo).
    >>> wybierz_atrybut({"seria": 14.0, "polecenia": 14.0}, "Jeż")[0]  # remis sił: wcześniejszy na liście
    'seria'
    >>> wybierz_atrybut({"seria": None}, "Jeż") is None
    True
    """
    if wymuszony is not None:
        wiersz = [a for a in ATRYBUTY if a[0] == wymuszony]
        if not wiersz:
            raise Blad("--wybor: nieznany atrybut {!r} (są: {}).".format(wymuszony, ", ".join(a[0] for a in ATRYBUTY)))
        if zwierze in wiersz[0][4]:
            raise Blad("--wybor atrybut={}: {} ma już tę cechę, atrybut nie może jej powtarzać.".format(wymuszony, zwierze))
        if wartosci.get(wymuszony) is None:
            raise Blad("--wybor atrybut={}: w danych nie ma z czego go policzyć.".format(wymuszony))
    ranking = []
    for i, (aid, nazwa, przecietnie, bardzo_mocno, powtarza) in enumerate(ATRYBUTY):
        wartosc = wartosci.get(aid)
        if wartosc is None or zwierze in powtarza:
            continue
        ranking.append((sila_cechy(wartosc, przecietnie, bardzo_mocno), i, aid, nazwa))
    ranking.sort(key=lambda x: (-round(x[0], 9), x[1]))
    if not ranking:
        return None
    wygrany = ranking[0] if wymuszony is None else [r for r in ranking if r[2] == wymuszony][0]
    return wygrany[2], wygrany[3], wygrany[0], [(r[2], r[3], r[0]) for r in ranking]


def atrybut_do_dane(wartosci_atr, zwierze, wymuszony, ostrzezenia, katalog=None):
    """DANE.atrybut {id, nazwa, plik, sila} i ranking atrybutów; (None, []), gdy żaden atrybut nie ma danych.

    `plik` to nazwa znaku karty/znaki/atrybuty/<plik>.svg (równa id), "" gdy takiego pliku nie ma (karta nie pokaże wtedy
    atrybutu, a skrypt ostrzega).

    >>> import tempfile, pathlib
    >>> k = pathlib.Path(tempfile.mkdtemp())
    >>> (k / "polecenia.svg").touch()
    >>> w = {"polecenia": 338.7, "seria": 327.0}
    >>> uw = []
    >>> atrybut_do_dane(w, "Mrówka", None, uw, k)[0]
    {'id': 'polecenia', 'nazwa': 'Polecenia dziennie', 'plik': 'polecenia', 'sila': 1.14}
    >>> atrybut_do_dane(w, "Jeż", None, uw, k)[0]["id"], uw
    ('seria', ['Brak znaku karty/znaki/atrybuty/seria.svg (atrybut Seria dni): karta końcowa nie pokaże atrybutu.'])
    >>> atrybut_do_dane({}, "Jeż", None, [], k)
    (None, [])
    """
    wybrany = wybierz_atrybut(wartosci_atr, zwierze, wymuszony)
    if wybrany is None:
        return None, []
    aid, nazwa, sila, ranking = wybrany
    katalog = KATALOG_ATRYBUTOW if katalog is None else katalog
    plik = aid if (katalog / (aid + ".svg")).is_file() else ""
    if not plik:
        ostrzezenia.append("Brak znaku karty/znaki/atrybuty/{}.svg (atrybut {}): karta końcowa nie pokaże atrybutu.".format(
            aid, nazwa))
    return {"id": aid, "nazwa": nazwa, "plik": plik, "sila": round(sila, 2)}, ranking


def wybierz_numerowany(pozycje, numer, losuj, nazwa):
    """Pozycja {"numer", "tekst"} po numerze (z listy pasujących), losowo albo pierwsza."""
    if numer is not None:
        for p in pozycje:
            if p["numer"] == numer:
                return p
        raise Blad("Nagłówek {}={} nie pasuje do danych. Pasują: {}.".format(
            nazwa, numer, ", ".join(str(p["numer"]) for p in pozycje)))
    return random.choice(pozycje) if losuj else pozycje[0]


def rodzaj_teksty(sekcja_tekstow, kategorie, pierwsza, plec, wyb, losuj):
    """Teksty Rodzaju pracy: nagłówek (1 z 3) i wariant kategorii z pierwszego miejsca (albo „Mydło i powidło”).

    kategorie = {id: procent na karcie}, pierwsza = id kategorii z pierwszego miejsca. Zwraca (teksty, pasujące)."""
    wariant_id = wyb.get("rodzaj")
    if wariant_id is None:
        wariant_id = (WARIANT_MYDLO if kategorie[pierwsza] < PROG_MYDLA
                      else [k[0] for k in KATEGORIE_RODZAJU].index(pierwsza) + 1)
    szablony = dict((w.get("id"), w) for w in (sekcja_tekstow.get("warianty") or []))
    if wariant_id not in szablony:
        raise Blad("Wariant Rodzaju pracy {} nie istnieje w teksty.json (są: {}).".format(
            wariant_id, ", ".join(str(i) for i in sorted(szablony))))
    szablon = szablony[wariant_id]
    kat = szablon.get("kategoria")
    pola = {"P": str(kategorie[kat]) if kat else None}
    wariant = zloz_wariant(szablon, pola, plec)
    if wariant is None:
        raise Blad("Wariant Rodzaju pracy {} nie składa się z danych.".format(wariant_id))
    naglowki = []
    for numer, szablon_n in enumerate(sekcja_tekstow.get("naglowki") or [], 1):
        t = wypelnij(szablon_n, pola, plec)
        if t is not None:
            sprawdz_nawiasy(t, "nagłówek rodzaju {}".format(numer))
            naglowki.append({"numer": numer, "tekst": t})
    if not naglowki:
        raise Blad("Rodzaj pracy: brak nagłówków w teksty.json (rodzaj_pracy.naglowki).")
    naglowek = wybierz_numerowany(naglowki, wyb.get("rodzaj_naglowek"), losuj, "rodzaj_naglowek")
    teksty = {"wybrany": wariant_id, "naglowek": naglowek["tekst"], "etykieta": wariant["etykieta"],
              "tytul": wariant["tytul"], "tresc": wariant["tresc"]}
    return teksty, {"naglowki": naglowki, "wariant": wariant_id, "tekst": wariant["tekst"],
                    "wybrany_naglowek": naglowek["numer"]}


# --------------------------------------------------------------------------- składanie wariantu

def zloz_tekst(etykieta, tytul, tresc, znak="."):
    """Składa pełny tekst z trzech pól bez podwójnych spacji.

    Etykieta + spacja + tytuł + znak (kropka, gdy tytuł nie kończy się interpunkcją i jest treść)
    + spacja + treść. Bez etykiety: tytuł + znak + spacja + treść.

    >>> zloz_tekst("Nowe osiągnięcie!", "Przeludnienie", "5 tokenów.")
    'Nowe osiągnięcie! Przeludnienie. 5 tokenów.'
    >>> zloz_tekst("", "Ostrzeżenie systemu", "5 tokenów.", ":")
    'Ostrzeżenie systemu: 5 tokenów.'
    >>> zloz_tekst("", "Złota Skrzynka", "Za 5 tokenów.")
    'Złota Skrzynka. Za 5 tokenów.'
    >>> zloz_tekst("Uwaga!", "Pytanie?", "Treść.")
    'Uwaga! Pytanie? Treść.'
    >>> zloz_tekst("Odznaka:", "Sama nazwa", "")
    'Odznaka: Sama nazwa'
    """
    glowa = tytul.strip()
    if tresc.strip() and glowa and glowa[-1] not in INTERPUNKCJA:
        glowa += znak
    tekst = " ".join(c for c in (etykieta.strip(), glowa, tresc.strip()) if c)
    return re.sub(r" {2,}", " ", tekst)


def sprawdz_nawiasy(obiekt, gdzie):
    """Odmawia (Blad), gdy w jakimkolwiek tekście zostały nawiasy « albo »."""
    if isinstance(obiekt, str):
        if any(z in obiekt for z in NAWIASY_FRANCUSKIE):
            raise Blad("W tekście ({}) zostały cudzysłowy francuskie: {!r}".format(gdzie, obiekt[:80]))
    elif isinstance(obiekt, dict):
        for k, v in obiekt.items():
            if not str(k).startswith("_"):
                sprawdz_nawiasy(v, "{}.{}".format(gdzie, k))
    elif isinstance(obiekt, list):
        for i, v in enumerate(obiekt):
            sprawdz_nawiasy(v, "{}[{}]".format(gdzie, i))


def zloz_wariant(w, pola, plec):
    """Wariant z trzema polami po podstawieniu i pełnym tekstem; None, gdy brakuje pola do podstawienia."""
    czesci = {}
    for klucz in ("etykieta", "tytul", "tresc"):
        t = wypelnij(w.get(klucz, ""), pola, plec)
        if t is None:
            return None
        czesci[klucz] = t
    wynik = {"id": w["id"], "etykieta": czesci["etykieta"], "tytul": czesci["tytul"], "tresc": czesci["tresc"]}
    wynik["tekst"] = zloz_tekst(czesci["etykieta"], czesci["tytul"], czesci["tresc"],
                                w.get("znak_po_tytule", "."))
    sprawdz_nawiasy(wynik, "wariant {}".format(w["id"]))
    return wynik


# --------------------------------------------------------------------------- pasujące warianty

def pasujace_tokeny(teksty, n, plec):
    """Warianty tokenów, których reguła się spełnia, z podstawionymi liczbami."""
    pola, reguly = pola_tokenow(n)
    wynik = []
    for w in _wymagane(teksty, ["tokeny", "warianty"]):
        regula = w.get("regula", "zawsze")
        if regula not in reguly:
            raise Blad("Wariant tokenów {} ma nieznaną regułę {!r} (znane: {}).".format(
                w.get("id"), regula, ", ".join(sorted(reguly))))
        if not reguly[regula]:
            continue
        wariant = zloz_wariant(w, pola, plec)
        if wariant is not None:
            wynik.append(wariant)
    return wynik


def pasujace_udzial(teksty, agenci, plec):
    """Nagłówki i warianty udziału, których warunek się spełnia."""
    sekcja = teksty.get("udzial_agentow") or {}
    pola = pola_udzialu(agenci)
    lider = agenci[0]["procent"] if agenci else 0
    n = len(agenci)
    naglowki = []
    # Nagłówek to obiekt {"tekst", "warunek": {"lider_min", "lider_max"}} (zwykły napis = bez warunku).
    # Numer = pozycja w pliku od 1, więc N2 zostaje N2 niezależnie od tego, co pasuje.
    for numer, wpis in enumerate(sekcja.get("naglowki") or [], 1):
        szablon = wpis if isinstance(wpis, str) else wpis["tekst"]
        warunek = {} if isinstance(wpis, str) else (wpis.get("warunek") or {})
        if not warunek.get("lider_min", 0) <= lider <= warunek.get("lider_max", 100):
            continue
        if not warunek.get("agentow_min", 0) <= n <= warunek.get("agentow_max", 1000):
            continue
        tekst = wypelnij(szablon, pola, plec)
        if tekst is not None:
            sprawdz_nawiasy(tekst, "nagłówek {}".format(numer))
            naglowki.append({"numer": numer, "tekst": tekst})
    warianty = []
    for w in sekcja.get("warianty") or []:
        warunek = w.get("warunek") or {}
        if not warunek.get("lider_min", 0) <= lider <= warunek.get("lider_max", 100):
            continue
        if not warunek.get("agentow_min", 0) <= n <= warunek.get("agentow_max", 1000):
            continue
        wariant = zloz_wariant(w, pola, plec)
        if wariant is not None:
            warianty.append(wariant)
    return naglowki, warianty


# --------------------------------------------------------------------------- wybór

WYBORY = ("tokeny", "udzial", "naglowek", "seria", "okladka", "polecenia", "powiedzonka",
          "rodzaj_naglowek", "rodzaj", "typ_naglowek", "atrybut")


def parsuj_wybor(napis):
    """'tokeny=7,udzial=3,naglowek=2' -> {'tokeny': 7, 'udzial': 3, 'naglowek': 2}; atrybut=<id> to napis.

    >>> parsuj_wybor("typ_naglowek=2,atrybut=od-nowa")
    {'typ_naglowek': 2, 'atrybut': 'od-nowa'}
    >>> parsuj_wybor("atrybut=pora")["atrybut"]
    'pora'
    """
    wynik = {}
    if not napis:
        return wynik
    for kawalek in napis.split(","):
        kawalek = kawalek.strip()
        if not kawalek:
            continue
        if "=" not in kawalek:
            raise Blad("--wybor: oczekuję klucz=liczba, jest {!r}.".format(kawalek))
        klucz, wartosc = [x.strip() for x in kawalek.split("=", 1)]
        if klucz not in WYBORY:
            raise Blad("--wybor: nieznany klucz {!r} (są: {}).".format(klucz, ", ".join(WYBORY)))
        if klucz == "atrybut":
            if wartosc not in [a[0] for a in ATRYBUTY]:
                raise Blad("--wybor: atrybut ma być jednym z: {}, jest {!r}.".format(
                    ", ".join(a[0] for a in ATRYBUTY), wartosc))
            wynik[klucz] = wartosc
            continue
        try:
            wynik[klucz] = int(wartosc)
        except ValueError:
            raise Blad("--wybor: {} ma mieć liczbę, jest {!r}.".format(klucz, wartosc))
    return wynik


def wybierz_wariant(warianty, id_wybrane, losuj, nazwa):
    """Zwraca indeks wybranego wariantu (po id, losowo albo pierwszy pasujący)."""
    if not warianty:
        return 0
    if id_wybrane is not None:
        for i, w in enumerate(warianty):
            if w["id"] == id_wybrane:
                return i
        raise Blad("Wariant {}={} nie pasuje do danych. Pasują: {}.".format(
            nazwa, id_wybrane, ", ".join(str(w["id"]) for w in warianty)))
    return random.randrange(len(warianty)) if losuj else 0


def wybierz_naglowek_serii(naglowki, numer, losuj):
    """Nagłówek Serii (cały obiekt) po numerze, losowo albo pierwszy pasujący; None, gdy nic nie pasuje."""
    if not naglowki:
        return None
    if numer is not None:
        for n in naglowki:
            if n["numer"] == numer:
                return n
        raise Blad("Nagłówek serii nr {} nie pasuje do danych. Pasują: {}.".format(
            numer, ", ".join(str(n["numer"]) for n in naglowki)))
    return random.choice(naglowki) if losuj else naglowki[0]


def wybierz_naglowek(naglowki, numer, losuj):
    """Nagłówek udziału (obiekt {"numer", "tekst"}) po numerze, losowo albo pierwszy pasujący; None, gdy nic nie pasuje."""
    if not naglowki:
        return None
    if numer is not None:
        for n in naglowki:
            if n["numer"] == numer:
                return n
        raise Blad("Nagłówek nr {} nie pasuje do danych. Pasują: {}.".format(
            numer, ", ".join(str(n["numer"]) for n in naglowki)))
    return random.choice(naglowki) if losuj else naglowki[0]


def rodzaj_typ_do_dane(dane, rt, teksty, kalendarz, plec, wyb, losuj):
    """Karty Rodzaj pracy i Typ: DANE.rodzaj_pracy, DANE.typ, ich teksty i pasujące warianty do podglądu."""
    if rt.get("wersja") != 1:
        raise Blad("rodzaj_typ_surowe w wersji {}, oczekiwano 1.".format(rt.get("wersja")))
    rodzaj, udzialy, procenty, pierwsza = rodzaj_pracy_do_dane(rt)
    sekcja_r = teksty.get("rodzaj_pracy") or {}
    sekcja_t = teksty.get("typ") or {}
    teksty_rodzaj, pasuje_rodzaj = rodzaj_teksty(sekcja_r, procenty, pierwsza, plec, wyb, losuj)
    typ, teksty_typ, pasuje_typ = typ_do_dane(dane, rt, udzialy, kalendarz, sekcja_t, plec, [], wyb, losuj)
    # wartości cech i liczniki pomocnicze (Jaszczurka, Skowronek) liczą też atrybut karty końcowej
    wartosci_cech_typu = wartosci_cech(dane, rt, udzialy, kalendarz)
    return {"rodzaj_pracy": rodzaj, "typ": typ, "teksty_rodzaj": teksty_rodzaj, "teksty_typ": teksty_typ,
            "pasujace": {"rodzaj": pasuje_rodzaj, "typ": pasuje_typ}, "wartosci_cech": wartosci_cech_typu}


# --------------------------------------------------------------------------- porównanie z innymi

POLA_POROWNANIA = ("uczestnicy", "miejsce", "procent_wyzej", "top_procent")
MAKS_TOP_POKAZ = 50   # słaby wynik (top powyżej 50%) w trybie procent: pokaz = false, karta i wiersz Ranking znikają


def procent_pl(x):
    """Procent po polsku, bez znaku %.

    >>> procent_pl(3), procent_pl(0.9), procent_pl(4.0), procent_pl(96.6)
    ('3', '0,9', '4', '96,6')
    """
    x = float(x)
    return str(int(x)) if x.is_integer() else ("%.1f" % x).replace(".", ",")


def porownanie_do_dane(wynik, sekcja, rok, tokeny_razem, plec, ostrzezenia):
    """DANE.porownanie z wyniku bin/porownaj.py i sekcji `porownanie` z teksty.json (D-2026-12-18-05).

    Przy co najmniej `prog_uczestnikow` (100) uczestnikach tryb "procent" (top X%), przy mniejszej liczbie
    tryb "miejsce" (miejsce zamiast procentu). `tekst` = krótka wartość wiersza Ranking karty końcowej,
    `wariant` = trzy pola tekstu karty, pełny `tekst` i `status` szablonu („do akceptu” = propozycja).
    `pokaz` = false przy słabym wyniku (tryb procent i top powyżej MAKS_TOP_POKAZ = 50%): karta Porównanie
    jest wtedy pusta, a karta końcowa nie ma wiersza Ranking. Tryb miejsce ma zawsze pokaz = true.

    >>> s = {"naglowek": "N?", "prog_uczestnikow": 100,
    ...      "procent": {"status": "zatwierdzony", "etykieta": "Jesteś w top {TOP}% użytkowników.",
    ...                  "tytul": "Brawo.", "tresc": "Ty masz medal.", "ranking": "top {TOP}%"},
    ...      "miejsce": {"status": "do akceptu", "etykieta": "Jesteś na {MIEJSCE}. miejscu wśród {UCZESTNICY}.",
    ...                  "tytul": "Brawo.", "tresc": "Liga mała.", "ranking": "{MIEJSCE}. miejsce na {U}"}}
    >>> w = {"rok": 2026, "tokeny": 5, "uczestnicy": 121, "miejsce": 4, "procent_wyzej": 96.6, "top_procent": 4}
    >>> d = porownanie_do_dane(w, s, 2026, 5, "?", [])
    >>> d["tryb"], d["tekst"], d["wariant"]["tekst"]
    ('procent', 'top 4%', 'Jesteś w top 4% użytkowników. Brawo. Ty masz medal.')
    >>> [porownanie_do_dane(dict(w, top_procent=t), s, 2026, 5, "?", [])["pokaz"] for t in (50, 51, 78)]
    [True, False, False]
    >>> porownanie_do_dane(dict(w, uczestnicy=30, miejsce=30, top_procent=100), s, 2026, 5, "?", [])["pokaz"]
    True
    >>> u = []
    >>> d = porownanie_do_dane(dict(w, uczestnicy=30, miejsce=1), s, 2026, 5, "?", u)
    >>> d["tryb"], d["tekst"], d["wariant"]["tekst"], d["wariant"]["status"], len(u)
    ('miejsce', '1. miejsce na 30', 'Jesteś na 1. miejscu wśród 30 użytkowników. Brawo. Liga mała.', 'do akceptu', 1)
    >>> porownanie_do_dane(dict(w, uczestnicy=1, miejsce=1), s, 2026, 5, "?", [])["wariant"]["etykieta"]
    'Jesteś na 1. miejscu wśród 1 użytkownika.'
    >>> porownanie_do_dane(dict(w, rok=2025), s, 2026, 5, "?", [])
    Traceback (most recent call last):
    ...
    zloz_karty.Blad: Porównanie jest za rok 2025, a dane za 2026: zgłoś liczbę jeszcze raz (bin/porownaj.py).
    """
    if not isinstance(wynik, dict):
        raise Blad("Plik porównania nie jest obiektem JSON.")
    for k in POLA_POROWNANIA:
        v = wynik.get(k)
        if isinstance(v, bool) or not isinstance(v, (int, float)):
            raise Blad("W pliku porównania brakuje liczby {}.".format(k))
    u, m = wynik["uczestnicy"], wynik["miejsce"]
    if not (isinstance(u, int) and isinstance(m, int) and 1 <= m <= u):
        raise Blad("Plik porównania: miejsce {} przy {} uczestnikach nie ma sensu.".format(m, u))
    if not (0 <= wynik["procent_wyzej"] <= 100 and 0 < wynik["top_procent"] <= 100):
        raise Blad("Plik porównania: procenty poza zakresem 0-100.")
    if wynik.get("rok") != rok:
        raise Blad("Porównanie jest za rok {}, a dane za {}: zgłoś liczbę jeszcze raz (bin/porownaj.py).".format(
            wynik.get("rok"), rok))
    if wynik.get("tokeny") != tokeny_razem:
        ostrzezenia.append("Porównanie liczono dla {} tokenów, a dane mają {}: ranking jest nieaktualny, zgłoś liczbę "
                           "jeszcze raz (bin/porownaj.py --zgoda).".format(wynik.get("tokeny"), tokeny_razem))
    if not sekcja or not all(sekcja.get(t) for t in ("procent", "miejsce")):
        raise Blad("W teksty.json brakuje sekcji porownanie (procent i miejsce).")
    tryb = "procent" if u >= int(sekcja.get("prog_uczestnikow", 100)) else "miejsce"
    szablon = sekcja[tryb]
    pola = {"TOP": procent_pl(wynik["top_procent"]), "MIEJSCE": z_odstepem(m), "U": z_odstepem(u),
            "UCZESTNICY": "{} {}".format(z_odstepem(u), "użytkownika" if u == 1 else "użytkowników")}
    cz = {k: wypelnij(szablon.get(k, ""), pola, plec) for k in ("etykieta", "tytul", "tresc", "ranking")}
    status = szablon.get("status", "")
    pokaz = tryb == "miejsce" or wynik["top_procent"] <= MAKS_TOP_POKAZ
    obiekt = {
        "tryb": tryb, "pokaz": pokaz, "uczestnicy": u, "miejsce": m,
        "procent_wyzej": wynik["procent_wyzej"], "top_procent": wynik["top_procent"],
        "tokeny": wynik.get("tokeny"),
        "tekst": cz["ranking"],
        "naglowek": sekcja.get("naglowek", ""),
        "wariant": {"etykieta": cz["etykieta"], "tytul": cz["tytul"], "tresc": cz["tresc"],
                    "tekst": zloz_tekst(cz["etykieta"], cz["tytul"], cz["tresc"]), "status": status},
    }
    sprawdz_nawiasy(obiekt, "porownanie")
    if not pokaz:
        ostrzezenia.append("Wynik porównania top {}% (słabszy niż top {}%): pokaz = false, karty Porównanie nie pokazujesz, "
                           "karta końcowa nie ma wiersza Ranking.".format(pola["TOP"], MAKS_TOP_POKAZ))
    elif status != "zatwierdzony":
        ostrzezenia.append("Tekst porównania (tryb {}) ma status „{}”: to propozycja tekstu, jeszcze niezatwierdzona przez "
                           "autora skilla.".format(tryb, status or "brak"))
    return obiekt


# --------------------------------------------------------------------------- składanie

def zloz(dane, teksty, plec, uzytkownik, wybor, losuj, ostrzezenia, porownanie=None):
    """Składa obiekt DANE. Ostrzeżenia dopisuje do listy `ostrzezenia`. Zwraca (DANE, pasujące)."""
    sprawdz_nawiasy(teksty, "teksty")
    rok = dane.get("rok")
    if rok is None:
        raise Blad("W danych brakuje pola rok.")
    udzial, polecenia = udzial_do_dane(dane)
    polecenia_razem = dane.get("kalendarz", {}).get("polecenia_razem")
    if polecenia_razem is None:
        polecenia_razem = sum(polecenia.values())
    tokeny = tokeny_do_dane(dane, int(polecenia_razem), polecenia)

    tok_pasuja = pasujace_tokeny(teksty, tokeny["razem"], plec)
    naglowki, ud_pasuja = pasujace_udzial(teksty, udzial["agenci"], plec)

    if not tok_pasuja:
        ostrzezenia.append("Żaden wariant tekstu tokenów nie pasuje do liczby {}.".format(tokeny["slownie"]))
    sekcja_ud = teksty.get("udzial_agentow") or {}
    if not sekcja_ud.get("warianty"):
        ostrzezenia.append("Sekcja udzial_agentow w teksty.json nie ma wariantów: karta udziału dostanie pustą tablicę.")
    elif not ud_pasuja:
        ostrzezenia.append("Żaden wariant tekstu udziału agentów nie pasuje (lider {}%, agentów {}).".format(
            udzial["agenci"][0]["procent"] if udzial["agenci"] else 0, udzial["agentow_w_uzyciu"]))
    if not sekcja_ud.get("naglowki"):
        ostrzezenia.append("Sekcja udzial_agentow w teksty.json nie ma nagłówków: naglowek będzie pusty.")
    elif not naglowki:
        ostrzezenia.append("Żaden nagłówek udziału agentów nie pasuje do danych.")
    if udzial["agentow_w_uzyciu"] < 2:
        ostrzezenia.append("Agentów w użyciu: {}. Karty udziału agentów nie pokazujemy (dane i tak zapisuję).".format(
            udzial["agentow_w_uzyciu"]))

    kalendarz = kalendarz_do_dane(dane, polecenia_razem)
    pola_s = pola_serii(kalendarz, rok)
    seria_nagl, seria_ujecia = pasujaca_seria(teksty, pola_s, plec)
    okl_pasuja = pasujaca_okladka(teksty, pola_s, plec)
    if not seria_nagl:
        ostrzezenia.append("Żaden nagłówek Serii nie pasuje (sekcja seria w teksty.json albo płeć).")
    if not okl_pasuja:
        ostrzezenia.append("Żaden wariant Okładki nie pasuje (sekcja okladka w teksty.json albo płeć).")

    polecenia_dziennie = polecenia_dziennie_do_dane(polecenia_razem, kalendarz["dni_z_agentem"])
    pol_naglowek, pol_pasuja = pasujace_polecenia(
        teksty, pola_polecen_dziennie(polecenia_dziennie), plec)
    if not pol_naglowek:
        ostrzezenia.append("Brak nagłówka karty Polecenia dziennie (sekcja polecenia_dziennie w teksty.json).")
    if not pol_pasuja:
        ostrzezenia.append("Żaden wariant Polecenia dziennie nie pasuje (sekcja polecenia_dziennie w teksty.json, płeć albo liczba).")

    wyb = wybor or {}
    powiedzonka = None
    if dane.get("powiedzonka_surowe") is not None:
        powiedzonka = powiedzonka_do_dane(dane["powiedzonka_surowe"])
    else:
        ostrzezenia.append("W danych nie ma powiedzonka_surowe (starszy zbierz_dane.py): DANE.powiedzonka nie powstanie.")
    uklad_powiedzonek = wyb.get("powiedzonka")
    if uklad_powiedzonek is not None:
        if powiedzonka is None:
            raise Blad("--wybor powiedzonka={}: w danych nie ma powiedzonka_surowe.".format(uklad_powiedzonek))
        if uklad_powiedzonek not in powiedzonka["pasuje"]:
            raise Blad("Układ Powiedzonek {} nie pasuje do danych. Pasują: {}.".format(
                uklad_powiedzonek, ", ".join(str(n) for n in powiedzonka["pasuje"])))

    rodzaj_typ = None
    rt = dane.get("rodzaj_typ_surowe")
    if rt is not None:
        try:
            rodzaj_typ = rodzaj_typ_do_dane(dane, rt, teksty, kalendarz, plec, wyb, losuj)
        except BrakRozpoznanych as e:
            ostrzezenia.append("{} DANE.rodzaj_pracy i DANE.typ nie powstaną.".format(e))
    else:
        ostrzezenia.append("W danych nie ma rodzaj_typ_surowe (starszy zbierz_dane.py): DANE.rodzaj_pracy i DANE.typ "
                           "nie powstaną.")

    atrybut, atrybuty_ranking = None, []
    if rodzaj_typ is not None:
        wart, pomoc = rodzaj_typ["wartosci_cech"]
        atrybut, atrybuty_ranking = atrybut_do_dane(
            wartosci_atrybutow(kalendarz, polecenia_dziennie, powiedzonka, wart, pomoc),
            rodzaj_typ["typ"]["zwierze"], wyb.get("atrybut"), ostrzezenia)
        if atrybut is None:
            ostrzezenia.append("Żaden atrybut karty końcowej nie ma danych: DANE.atrybut nie powstanie.")
    elif wyb.get("atrybut") is not None:
        raise Blad("--wybor atrybut={}: bez DANE.typ nie ma, od czego odjąć cechę zwierzęcia.".format(wyb["atrybut"]))

    pasujace = {"tokeny": tok_pasuja, "naglowki": naglowki, "udzial": ud_pasuja,
                "seria_naglowki": seria_nagl, "seria_ujecia": seria_ujecia, "okladka": okl_pasuja,
                "polecenia_naglowek": pol_naglowek, "polecenia": pol_pasuja,
                "powiedzonka": powiedzonka["pasuje"] if powiedzonka else None,
                "rodzaj_typ": rodzaj_typ["pasujace"] if rodzaj_typ else None,
                "atrybuty": atrybuty_ranking}
    wybrany_tok = wybierz_wariant(tok_pasuja, wyb.get("tokeny"), losuj, "tokeny")
    wybrany_ud = wybierz_wariant(ud_pasuja, wyb.get("udzial"), losuj, "udzial")
    naglowek_udzialu = wybierz_naglowek(naglowki, wyb.get("naglowek"), losuj)
    naglowek = naglowek_udzialu["tekst"] if naglowek_udzialu else ""
    seria_wybrany = wybierz_naglowek_serii(seria_nagl, wyb.get("seria"), losuj)
    wybrana_okl = wybierz_wariant(okl_pasuja, wyb.get("okladka"), losuj, "okladka")
    wybrane_pol = wybierz_wariant(pol_pasuja, wyb.get("polecenia"), losuj, "polecenia")
    if uklad_powiedzonek is None and losuj and powiedzonka is not None and powiedzonka["pasuje"]:
        # --losuj losuje też układ Powiedzonek (spośród pasuje); na końcu, żeby losowania pozostałych kluczy
        # przy tym samym ziarnie wypadały jak dotąd
        uklad_powiedzonek = random.choice(powiedzonka["pasuje"])
    # numery użyte przy składaniu (dla --cicho); wybierz_wariant zwraca indeks, nie id
    pasujace["uzyte"] = {
        "okladka": okl_pasuja[wybrana_okl]["id"] if okl_pasuja else None,
        "tokeny": tok_pasuja[wybrany_tok]["id"] if tok_pasuja else None,
        "udzial": ud_pasuja[wybrany_ud]["id"] if ud_pasuja else None,
        "naglowek": naglowek_udzialu["numer"] if naglowek_udzialu else None,
        "seria": seria_wybrany["numer"] if seria_wybrany else None,
        "polecenia": pol_pasuja[wybrane_pol]["id"] if pol_pasuja else None,
        "powiedzonka": uklad_powiedzonek,
        "rodzaj_naglowek": rodzaj_typ["pasujace"]["rodzaj"]["wybrany_naglowek"] if rodzaj_typ else None,
        "typ_naglowek": rodzaj_typ["pasujace"]["typ"]["wybrany_naglowek"] if rodzaj_typ else None,
    }

    obiekt = {
        "wersja": 1,
        "rok": rok,
        "uzytkownik": uzytkownik,
        "plec": plec,
        "tokeny": tokeny,
        "udzial_agentow": udzial,
        "kalendarz": kalendarz,
        "polecenia_dziennie": polecenia_dziennie,
    }
    if powiedzonka is not None:
        obiekt["powiedzonka"] = powiedzonka
        if uklad_powiedzonek is not None:
            obiekt["powiedzonka_uklad"] = uklad_powiedzonek
    if rodzaj_typ is not None:
        obiekt["rodzaj_pracy"] = rodzaj_typ["rodzaj_pracy"]
        obiekt["typ"] = rodzaj_typ["typ"]
        if atrybut is not None:
            obiekt["atrybut"] = atrybut
    obiekt["teksty"] = {
        "tokeny": {"wybrany": wybrany_tok, "warianty": tok_pasuja},
        "udzial_agentow": {"wybrany": wybrany_ud, "naglowek": naglowek, "warianty": ud_pasuja},
        "seria": {"naglowek": seria_wybrany, "ujecia": seria_ujecia},
        "okladka": {"wybrany": wybrana_okl, "warianty": okl_pasuja},
        "polecenia_dziennie": {"wybrany": wybrane_pol, "naglowek": pol_naglowek, "warianty": pol_pasuja},
    }
    if rodzaj_typ is not None:
        obiekt["teksty"]["rodzaj_pracy"] = rodzaj_typ["teksty_rodzaj"]
        obiekt["teksty"]["typ"] = rodzaj_typ["teksty_typ"]
    if porownanie is not None:  # tylko z --porownanie (wynik bin/porownaj.py po zgodzie); bez niego pola nie ma
        obiekt["porownanie"] = porownanie_do_dane(porownanie, teksty.get("porownanie"), rok,
                                                  tokeny["razem"], plec, ostrzezenia)
    return obiekt, pasujace


def _wypisz_wariant(klucz, w):
    """Wariant w trzech liniach: etykieta, tytuł, treść."""
    print("  [{}={}]".format(klucz, w["id"]))
    print("    etykieta: {}".format(w["etykieta"] or "(brak)"))
    print("    tytul:    {}".format(w["tytul"]))
    print("    tresc:    {}".format(w["tresc"]))


def wypisz_liste(obiekt, pasujace):
    """Wypisuje pasujące warianty po podstawieniu (nic nie zapisuje)."""
    t = obiekt["tokeny"]
    print("Tokeny: {} ({} {}), pasuje wariantów: {}".format(
        t["razem"], t["liczba"], t["jednostka_slownie"], len(pasujace["tokeny"])))
    for w in pasujace["tokeny"]:
        _wypisz_wariant("tokeny", w)
    u = obiekt["udzial_agentow"]
    print("Udział agentów: agentów w użyciu {}, nagłówków {}, wariantów {}".format(
        u["agentow_w_uzyciu"], len(pasujace["naglowki"]), len(pasujace["udzial"])))
    for n in pasujace["naglowki"]:
        print("  [naglowek={}] {}".format(n["numer"], n["tekst"]))
    for w in pasujace["udzial"]:
        _wypisz_wariant("udzial", w)
    print("Seria: nagłówków {}".format(len(pasujace["seria_naglowki"])))
    for n in pasujace["seria_naglowki"]:
        print("  [seria={}] {}".format(n["numer"], n["tekst"]))
    for nazwa in UJECIA_SERII:
        u = pasujace["seria_ujecia"][nazwa]
        print("  [{}] {}".format(nazwa, u["tekst"] if u else "(brak)"))
    print("Okładka: wariantów {}".format(len(pasujace["okladka"])))
    for w in pasujace["okladka"]:
        print("  [okladka={}] {}".format(w["id"], w["tekst"]))
    print("Polecenia dziennie: {} dziennie, wariantów {}".format(
        obiekt["polecenia_dziennie"]["slownie"], len(pasujace["polecenia"])))
    n = pasujace["polecenia_naglowek"]
    print("  [naglowek] {}".format(n["tekst"] if n else "(brak)"))
    for w in pasujace["polecenia"]:
        print("  [polecenia={}] {}".format(w["id"], w["tekst"]))
    p = obiekt.get("powiedzonka")
    if p is None:
        print("Powiedzonka: brak powiedzonka_surowe w danych")
    else:
        print("Powiedzonka: {} poleceń w {} dniach, typ {}, układów pasuje {}".format(
            p["polecenia"], p["dni"], p["typ"]["nazwa"], len(p["pasuje"])))
        print("  [powiedzonka=N] pasuje: {}".format(", ".join(str(n) for n in p["pasuje"])))
    rt = pasujace.get("rodzaj_typ")
    if rt is None:
        print("Rodzaj pracy i Typ: brak rodzaj_typ_surowe w danych")
    else:
        r = obiekt["rodzaj_pracy"]
        print("Rodzaj pracy: pierwsze miejsce {} ({}%), nieprzypisane {}%, wariant {}".format(
            r["kategorie"][0]["nazwa"], r["kategorie"][0]["procent"], r["nieprzypisane"], rt["rodzaj"]["wariant"]))
        for n in rt["rodzaj"]["naglowki"]:
            print("  [rodzaj_naglowek={}] {}".format(n["numer"], n["tekst"]))
        print("  [rodzaj={}] {}".format(rt["rodzaj"]["wariant"], rt["rodzaj"]["tekst"]))
        ty = obiekt["typ"]
        print("Typ: {} (cecha {}, {}, siła {})".format(ty["zwierze"], ty["cecha"], ty["wartosc"], ty["sila"]))
        for n in rt["typ"]["naglowki"]:
            print("  [typ_naglowek={}] {}".format(n["numer"], n["tekst"]))
        print("  [typ] {}".format(rt["typ"]["tresc"]))
        at = obiekt.get("atrybut")
        print("Atrybut: {} (siła {})".format(at["nazwa"], at["sila"]) if at else "Atrybut: brak danych")
        if pasujace.get("atrybuty"):
            print("  [atrybut=<id>] ranking: {}".format(
                ", ".join("{} {:.2f}".format(a[0], a[2]) for a in pasujace["atrybuty"])))
    po = obiekt.get("porownanie")
    if po:
        print("Porównanie: {} (tryb {}, {} uczestników, pokaz {}), tekst ({}): {}".format(
            po["tekst"], po["tryb"], po["uczestnicy"], "tak" if po["pokaz"] else "nie", po["wariant"]["status"],
            po["wariant"]["tekst"]))


KLUCZE_LISTY = ("okladka", "tokeny", "udzial", "naglowek", "seria", "polecenia", "powiedzonka",
                "rodzaj_naglowek", "typ_naglowek")   # klucze --wybor, które pokazuje --lista (z numerami pasujących)


def numery_pasujace(pasujace):
    """Numery do --wybor, które pasują do danych: {klucz: [numery]}, to samo, co pokazuje --lista; klucz bez numerów pomija.

    >>> p = {"okladka": [{"id": 1}, {"id": 3}], "tokeny": [{"id": 7}], "udzial": [], "naglowki": [],
    ...      "seria_naglowki": [{"numer": 2}], "polecenia": [{"id": 5}], "powiedzonka": [1, 4], "rodzaj_typ": None,
    ...      "uzyte": {"okladka": 3, "tokeny": 7, "seria": 2, "polecenia": 5, "powiedzonka": None}}
    >>> numery_pasujace(p)
    {'okladka': [1, 3], 'tokeny': [7], 'seria': [2], 'polecenia': [5], 'powiedzonka': [1, 4]}
    """
    rt = pasujace.get("rodzaj_typ")
    wszystkie = {
        "okladka": [w["id"] for w in pasujace["okladka"]],
        "tokeny": [w["id"] for w in pasujace["tokeny"]],
        "udzial": [w["id"] for w in pasujace["udzial"]],
        "naglowek": [n["numer"] for n in pasujace["naglowki"]],
        "seria": [n["numer"] for n in pasujace["seria_naglowki"]],
        "polecenia": [w["id"] for w in pasujace["polecenia"]],
        "powiedzonka": list(pasujace.get("powiedzonka") or []),
        "rodzaj_naglowek": [n["numer"] for n in rt["rodzaj"]["naglowki"]] if rt else [],
        "typ_naglowek": [n["numer"] for n in rt["typ"]["naglowki"]] if rt else [],
    }
    return dict((k, wszystkie[k]) for k in KLUCZE_LISTY if wszystkie[k])


def wybrane_numery(pasujace):
    """Numery naprawdę użyte przy składaniu (zapisane w pasujace["uzyte"]): {klucz: numer} dla kluczy, które miały
    pasujące numery (jak w numery_pasujace). Klucz bez użytego numeru (None) pomija: układ Powiedzonek jest użyty
    po jawnym --wybor powiedzonka=N albo po wylosowaniu przez --losuj.

    >>> p = {"okladka": [{"id": 1}, {"id": 3}], "tokeny": [{"id": 7}], "udzial": [], "naglowki": [],
    ...      "seria_naglowki": [{"numer": 2}], "polecenia": [{"id": 5}], "powiedzonka": [1, 4], "rodzaj_typ": None,
    ...      "uzyte": {"okladka": 3, "tokeny": 7, "seria": 2, "polecenia": 5, "powiedzonka": None}}
    >>> wybrane_numery(p)
    {'okladka': 3, 'tokeny': 7, 'seria': 2, 'polecenia': 5}
    """
    uzyte = pasujace["uzyte"]
    return dict((k, uzyte[k]) for k in numery_pasujace(pasujace) if uzyte.get(k) is not None)


def wybor_tekst(wybor):
    """{klucz: numer} -> tekst gotowy do --wybor.

    >>> wybor_tekst({"okladka": 3, "tokeny": 7, "atrybut": "od-nowa"})
    'okladka=3,tokeny=7,atrybut=od-nowa'
    >>> wybor_tekst({})
    ''
    """
    return ",".join("{}={}".format(k, v) for k, v in wybor.items())


def plik_losowania(wyjscie):
    """Plik z numerami i komunikatami obok pliku wyjściowego: .../dane.js -> .../dane-losowanie.json.

    >>> plik_losowania("/tmp/x/dane.js"), plik_losowania("dane-losuj.js")
    ('/tmp/x/dane-losowanie.json', 'dane-losuj-losowanie.json')
    """
    w = Path(wyjscie)
    return str(w.with_name(w.stem + "-losowanie.json"))


def zapisz_losowanie(sciezka, wybor, komunikaty):
    """Zapisuje plik losowania: wybor (słownik), wybor_tekst (do --wybor) i komunikaty (linie, które poszłyby na terminal).

    >>> import tempfile, pathlib
    >>> f = str(pathlib.Path(tempfile.mkdtemp()) / "d-losowanie.json")
    >>> zapisz_losowanie(f, {"okladka": 3, "tokeny": 7}, ["Uwaga: x", "Zapisano d.js."])
    >>> z = json.load(open(f, encoding="utf-8"))
    >>> z["wybor"], z["wybor_tekst"], z["komunikaty"]
    ({'okladka': 3, 'tokeny': 7}, 'okladka=3,tokeny=7', ['Uwaga: x', 'Zapisano d.js.'])
    """
    tresc = {"wybor": wybor, "wybor_tekst": wybor_tekst(wybor), "komunikaty": list(komunikaty)}
    try:
        Path(sciezka).write_text(json.dumps(tresc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    except OSError as e:
        raise Blad("Nie mogę zapisać pliku losowania {}: {}".format(sciezka, e))


LOGI_ZMIENNA = "ROK_Z_AGENTEM_LOGI"


def plik_logu(nazwa, srodowisko=None):
    """Plik logu --cicho: <katalog logów>/<nazwa>.log; katalog z ROK_Z_AGENTEM_LOGI albo ~/.cache/rok-z-agentem/log.

    >>> plik_logu("zloz_karty", {"ROK_Z_AGENTEM_LOGI": "/tmp/logi"}).parts[-2:]
    ('logi', 'zloz_karty.log')
    >>> plik_logu("zloz_karty", {}).parts[-4:]
    ('.cache', 'rok-z-agentem', 'log', 'zloz_karty.log')
    """
    srodowisko = os.environ if srodowisko is None else srodowisko
    katalog = srodowisko.get(LOGI_ZMIENNA) or os.path.join("~", ".cache", "rok-z-agentem", "log")
    return Path(os.path.expanduser(katalog)) / (nazwa + ".log")


def dopisz_do_logu(plik, linie):
    """Dopisuje linie (każda z czasem z przodu) do logu; katalog powstaje sam. Błąd zapisu logu nie psuje przebiegu.

    >>> import tempfile
    >>> p = Path(tempfile.mkdtemp()) / "logi" / "x.log"
    >>> dopisz_do_logu(p, ["Uwaga: x", "Zapisano d.js."])
    >>> [l.split(" ", 1)[1] for l in p.read_text(encoding="utf-8").splitlines()]
    ['Uwaga: x', 'Zapisano d.js.']
    """
    czas = dt.datetime.now().isoformat(timespec="seconds")
    try:
        plik.parent.mkdir(parents=True, exist_ok=True)
        with open(str(plik), "a", encoding="utf-8") as f:
            for linia in linie:
                f.write("{} {}\n".format(czas, linia))
    except OSError:
        pass


def linie_podsumowania(obiekt, pasujace, wyjscie):
    """Linie, które skrypt wypisuje po zapisie: bez --cicho na terminal, z --cicho do pliku losowania i do logu."""
    linie = ["Zapisano {} (tokeny: {}, agentów w użyciu: {}, wariantów tokenów: {}, wariantów udziału: {}).".format(
        wyjscie, obiekt["tokeny"]["slownie"], obiekt["udzial_agentow"]["agentow_w_uzyciu"],
        len(pasujace["tokeny"]), len(pasujace["udzial"]))]
    if "powiedzonka" in obiekt:
        linie.append("Powiedzonka: układów pasuje {} ({}), wybrany: {}.".format(
            len(obiekt["powiedzonka"]["pasuje"]), ", ".join(str(n) for n in obiekt["powiedzonka"]["pasuje"]),
            obiekt.get("powiedzonka_uklad", "żaden")))
    if "typ" in obiekt:
        linie.append("Rodzaj pracy: pierwsze miejsce {} ({}%), wariant tekstu {}. Typ: {}.".format(
            obiekt["rodzaj_pracy"]["kategorie"][0]["nazwa"], obiekt["rodzaj_pracy"]["kategorie"][0]["procent"],
            obiekt["teksty"]["rodzaj_pracy"]["wybrany"], obiekt["typ"]["zwierze"]))
        if "atrybut" in obiekt:
            linie.append("Atrybut: {} (siła {}).".format(obiekt["atrybut"]["nazwa"], obiekt["atrybut"]["sila"]))
    if "porownanie" in obiekt:
        po = obiekt["porownanie"]
        linie.append("Porównanie: {} (tryb {}, tekst {}, pokaz {}).".format(
            po["tekst"], po["tryb"], po["wariant"]["status"], "tak" if po["pokaz"] else "nie"))
    return linie


def zapisz(obiekt, sciezka, zrodlo):
    """Zapisuje `window.DANE = {...};` (JSON jest poprawnym literałem obiektu w JS)."""
    sciezka = Path(sciezka)
    if not sciezka.parent.is_dir():
        raise Blad("Katalog wyjściowy nie istnieje: {}".format(sciezka.parent))
    nagl = "// Plik złożony przez bin/zloz_karty.py z {}. Nie edytuj ręcznie: złóż go od nowa.\n".format(zrodlo)
    tresc = nagl + "window.DANE = " + json.dumps(obiekt, ensure_ascii=False, indent=2) + ";\n"
    sciezka.write_text(tresc, encoding="utf-8")


def wczytaj_json(sciezka, co):
    try:
        with open(sciezka, encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        raise Blad("Nie ma pliku {} ({}).".format(sciezka, co))
    except ValueError as e:
        raise Blad("Plik {} ({}) nie jest poprawnym JSON-em: {}".format(sciezka, co, e))


def main(argv=None):
    p = argparse.ArgumentParser(
        description="Składa plik danych kart (window.DANE) z wyniku zbierz_dane.py i z dane/teksty.json; "
                    "domyślnie do ~/.cache/rok-z-agentem/dane.js.",
        epilog="Przykład: zloz_karty.py --dane dane-mac.json --plec m --uzytkownik @twojanazwa --lista")
    p.add_argument("--dane", required=True, help="JSON z zbierz_dane.py albo polacz_dane.py")
    p.add_argument("--teksty", default=str(KATALOG_SKILLA / "dane" / "teksty.json"),
                   help="plik tekstów (domyślnie dane/teksty.json w skillu)")
    p.add_argument("--plec", choices=["m", "k", "?"], default="?", help="forma płci w tekstach (domyślnie ?)")
    p.add_argument("--uzytkownik", default="@twojanazwa", help="podpis w stopce karty")
    p.add_argument("--wybor", default="",
                   help="np. tokeny=7,udzial=3,naglowek=2,seria=1,okladka=3 (id wariantu, numer nagłówka od 1; "
                        "seria = numer nagłówka Serii, okladka = id wariantu Okładki, "
                        "polecenia = id wariantu Poleceń dziennie, powiedzonka = numer układu Powiedzonek "
                        "z listy pasuje, rodzaj_naglowek / typ_naglowek = numer nagłówka 1-3 kart Rodzaj pracy "
                        "i Typ, rodzaj = numer wariantu tekstu Rodzaju 1-10 do wymuszenia, "
                        "atrybut = id atrybutu karty końcowej do wymuszenia: seria, przeklenstwa, od-nowa, pora, "
                        "polecenia, slowo; bez wymuszenia wygrywa najsilniejszy)")
    p.add_argument("--losuj", action="store_true",
                   help="losowy z pasujących, także układ Powiedzonek z listy pasuje; klucze podane w --wybor zostają "
                        "(bez tej flagi pierwszy pasujący, a układ Powiedzonek tylko z --wybor)")
    p.add_argument("--lista", action="store_true", help="wypisz pasujące warianty i nic nie zapisuj")
    p.add_argument("--ziarno", type=int, default=None,
                   help="liczba całkowita: ziarno losowania dla --losuj, żeby ten sam wybór dało się powtórzyć "
                        "(bez niego każdy przebieg losuje inaczej)")
    p.add_argument("--cicho", action="store_true",
                   help="przy powodzeniu nic na terminal (kod 0): komunikaty i numery użyte przy składaniu (wybor, "
                        "wybor_tekst do --wybor) trafiają do pliku <wyjście>-losowanie.json, komunikaty także do logu "
                        "~/.cache/rok-z-agentem/log/zloz_karty.log (katalog zmienia ROK_Z_AGENTEM_LOGI); "
                        "błąd to jedna linia 'Błąd: ...' na stderr; nie łączy się z --lista")
    p.add_argument("--wyjscie", default=None,
                   help="plik wyjściowy (domyślnie ~/.cache/rok-z-agentem/dane.js, katalog powstaje sam; "
                        "karty/dane.js w skillu to przykład, nadpisuje go tylko jawne --wyjscie karty/dane.js)")
    p.add_argument("--porownanie", default=None,
                   help="wynik bin/porownaj.py (JSON); dokłada DANE.porownanie dla karty Porównanie i wiersza Ranking "
                        "karty końcowej. Bez tej opcji pola nie ma.")
    a = p.parse_args(argv)
    if a.ziarno is not None:
        random.seed(a.ziarno)   # losowanie --losuj idzie przez moduł random; bez --ziarno nic się nie zmienia

    komunikaty = []   # linie, które normalnie poszłyby na terminal (z --cicho trafiają do pliku losowania i do logu)
    log = plik_logu("zloz_karty") if a.cicho else None
    try:
        if a.cicho and a.lista:
            raise Blad("--cicho nie łączy się z --lista (lista ma pokazać warianty na terminalu).")
        dane = wczytaj_json(a.dane, "dane")
        teksty = wczytaj_json(a.teksty, "teksty")
        wybor = parsuj_wybor(a.wybor)
        porownanie = wczytaj_json(a.porownanie, "porównanie") if a.porownanie else None
        ostrzezenia = []
        obiekt, pasujace = zloz(dane, teksty, a.plec, a.uzytkownik, wybor, a.losuj, ostrzezenia, porownanie)
        for o in ostrzezenia:
            komunikaty.append("Uwaga: " + o)
            if not a.cicho:
                print("Uwaga: " + o, file=sys.stderr)
        if a.lista:
            wypisz_liste(obiekt, pasujace)
            return 0
        if a.wyjscie is None:
            DANE_UZYTKOWNIKA.parent.mkdir(parents=True, exist_ok=True)
        wyjscie = a.wyjscie or str(DANE_UZYTKOWNIKA)
        zapisz(obiekt, wyjscie, Path(a.dane).name)
        linie = linie_podsumowania(obiekt, pasujace, wyjscie)
        if a.cicho:
            komunikaty.extend(linie)
            uzyty = wybrane_numery(pasujace)
            for klucz in WYBORY:   # jawne wymuszenia spoza listy (rodzaj, atrybut), żeby wybor_tekst powtarzał wynik
                if klucz not in KLUCZE_LISTY and klucz in wybor:
                    uzyty[klucz] = wybor[klucz]
            zapisz_losowanie(plik_losowania(wyjscie), uzyty, komunikaty)
            dopisz_do_logu(log, komunikaty)
    except Blad as e:   # z --cicho tylko ta jedna linia na terminal: zebrane komunikaty idą do logu
        if a.cicho:
            dopisz_do_logu(log, komunikaty + ["Błąd: {}".format(e)])
        print("Błąd: {}".format(e), file=sys.stderr)
        return 2
    except Exception as e:
        if not a.cicho:
            raise   # bez --cicho wszystko jak dotąd: ślad stosu na terminalu
        dopisz_do_logu(log, komunikaty + traceback.format_exc().rstrip().splitlines())
        print("Błąd: {}: {}".format(type(e).__name__, e), file=sys.stderr)
        return 1
    if not a.cicho:
        for l in linie:
            print(l)
    return 0


if __name__ == "__main__":
    sys.exit(main())
