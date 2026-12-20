#!/usr/bin/env python3
"""Łączy wyniki zbierz_dane.py z kilku komputerów jednej osoby (np. Mac i serwer).

Wejście: dwa lub więcej plików JSON zrobionych przez zbierz_dane.py z parametrem
--dni-po-agencie (bez niego nie ma dziennych liczb po agencie i skrypt odmawia).
Wszystkie pliki muszą być z tego samego roku i tej samej strefy.

Co robi:
  * sumuje dzienne polecenia i sesje każdego agenta (sesje z różnych komputerów
    to różne sesje), liczby poleceń, dni, sesje i tokeny każdego agenta,
  * liczy od nowa kalendarz (passa, najlepszy i najsłabszy dzień, urlopy, ...)
    i udział agentów tymi samymi funkcjami co zbierz_dane.py (import z pliku
    obok, nic nie jest kopiowane); najlepszy dzień, najsłabszy dzień i próg
    urlopu tylko z poleceń Claude Code i Codexa (Antigravity nie zapisuje czasu
    poleceń, jego dni są szacowane), Antigravity liczy się do dni aktywnych,
    passy, sum i udziału,
  * do_dnia = najpóźniejszy z plików,
  * uwagi i luki z plików wejściowych przechodzą do wyniku z nazwą pliku
    (tokeny.uwagi, agenci.*.uwagi, tokeny.luki, tokeny.zrodla_wg_plikow),
  * sumuje powiedzonka_surowe (karta Powiedzonka): liczniki, histogram długości
    i dzienne liczby poleceń; plik bez tej sekcji (starszy skrypt) nie wchodzi
    do Powiedzonek, co jest zapisane w uwagach,
  * sumuje rodzaj_typ_surowe (karty Rodzaj pracy i Typ): godziny, dni tygodnia,
    liczniki cech i rozmowy w kategoriach; minuta pierwszego polecenia dnia to
    minimum z komputerów. Plik bez tej sekcji nie wchodzi do tych kart (uwaga).

W wyniku są tylko liczby i daty. Python 3.9+, tylko biblioteka standardowa.

Przykłady:
  python3 polacz_dane.py dane-mac.json dane-laptop.json --wyjscie dane-polaczone.json
  python3 polacz_dane.py a.json b.json c.json --wyjscie -
"""

import argparse
import datetime as dt
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import zbierz_dane as zd  # noqa: E402

POLA_TOKENOW = ("wejscie", "wyjscie", "pamiec_odczyt", "pamiec_zapis")
# liczniki powiedzonek: klucz -> liczba (sumowane po kluczach)
LICZNIKI_POWIEDZONEK = ("zwroty", "grzecznosci", "pytajace", "poczatki", "przeklenstwa", "obelgi")


def blad(tekst):
    zd.info("Błąd: " + tekst)
    return 2


def wczytaj(sciezka):
    with open(sciezka, "rb") as f:
        d = json.load(f)
    if not isinstance(d, dict):
        raise ValueError("to nie jest wynik zbierz_dane.py")
    for k in ("rok", "strefa", "do_dnia", "agenci", "dni", "tokeny"):
        if k not in d:
            raise ValueError("brak pola '%s' (to nie jest wynik zbierz_dane.py)" % k)
    return d


def suma_list(listy, n):
    wynik = [0] * n
    for l in listy:
        for i, v in enumerate(l[:n]):
            wynik[i] += v
    return wynik


def dodaj_slowniki(a, b):
    wynik = dict(a)
    for k, v in b.items():
        wynik[k] = wynik.get(k, 0) + v
    return wynik


def polacz_powiedzonka(dane, n_dni):
    """Sumuje sekcje powiedzonka_surowe z plików, które ją mają. Zwraca słownik albo None (żaden plik jej nie ma).

    Rzuca ValueError z komunikatem po polsku, gdy sekcje do siebie nie pasują.
    """
    z_sekcja = [(nazwa, d["powiedzonka_surowe"]) for nazwa, d in dane
                if isinstance(d.get("powiedzonka_surowe"), dict)]
    if not z_sekcja:
        return None
    for nazwa, s in z_sekcja:
        if s.get("wersja") != zd.POWIEDZONKA_WERSJA:
            raise ValueError("%s: powiedzonka_surowe w wersji %s, oczekiwano %s." % (
                nazwa, s.get("wersja"), zd.POWIEDZONKA_WERSJA))
        if len(s.get("po_dniach", [])) != n_dni:
            raise ValueError("%s: powiedzonka_surowe.po_dniach nie ma %d dni." % (nazwa, n_dni))
    po_dniach = suma_list([s["po_dniach"] for _, s in z_sekcja], n_dni)
    zrodla = {}
    pominiete = {}
    dlugosci = {}
    for _, s in z_sekcja:
        zrodla = dodaj_slowniki(zrodla, s.get("zrodla") or {})
        pominiete = dodaj_slowniki(pominiete, s.get("pominiete") or {})
        dlugosci = dodaj_slowniki(dlugosci, s.get("dlugosci") or {})
    uwagi = []
    for nazwa, s in z_sekcja:
        for u in s.get("uwagi", []):
            uwagi.append("[%s] %s" % (nazwa, u))
    for nazwa, d in dane:
        if not isinstance(d.get("powiedzonka_surowe"), dict):
            uwagi.append("[%s] Plik nie ma powiedzonka_surowe (starszy zbierz_dane.py): jego polecenia nie weszły "
                         "do Powiedzonek." % nazwa)
    wynik = {
        "wersja": zd.POWIEDZONKA_WERSJA,
        "polecenia": sum(int(s["polecenia"]) for _, s in z_sekcja),
        "po_dniach": po_dniach,
        "zrodla": zrodla,
        "pominiete": zd.sortuj_licznik(pominiete),
        "pytania": sum(int(s["pytania"]) for _, s in z_sekcja),
        "caps": sum(int(s["caps"]) for _, s in z_sekcja),
        "dlugosci": dict(sorted(dlugosci.items(), key=lambda kv: int(kv[0].rstrip("+")))),
    }
    for klucz in LICZNIKI_POWIEDZONEK:
        suma = {}
        for _, s in z_sekcja:
            suma = dodaj_slowniki(suma, s.get(klucz) or {})
        wynik[klucz] = zd.sortuj_licznik(suma)
    wynik["uwagi"] = uwagi
    return wynik


# liczniki skalarne rodzaj_typ_surowe (sumowane)
SKALARY_RODZAJU = ("polecenia", "bez_godziny", "wklejki", "wklejki_same", "poganiacz", "clear", "model")
SKALARY_ROZMOW = ("razem", "nieprzypisane", "delegujace", "bez_sesji")


def polacz_rodzaj_typ(dane, n_dni):
    """Sumuje sekcję rodzaj_typ_surowe z plików, które ją mają. Zwraca słownik albo None (żaden plik jej nie ma).

    Rzuca ValueError z komunikatem po polsku, gdy sekcje do siebie nie pasują albo mają klucz spoza stałej listy."""
    z_sekcja = [(nazwa, d["rodzaj_typ_surowe"]) for nazwa, d in dane
                if isinstance(d.get("rodzaj_typ_surowe"), dict)]
    if not z_sekcja:
        return None
    for nazwa, s in z_sekcja:
        if s.get("wersja") != zd.RODZAJ_TYP_WERSJA:
            raise ValueError("%s: rodzaj_typ_surowe w wersji %s, oczekiwano %s." % (
                nazwa, s.get("wersja"), zd.RODZAJ_TYP_WERSJA))
        for pole, dlugosc in (("godziny", 24), ("dni_tygodnia", 7), ("pierwsze_minuty", n_dni)):
            if len(s.get(pole, [])) != dlugosc:
                raise ValueError("%s: rodzaj_typ_surowe.%s nie ma %d pozycji." % (nazwa, pole, dlugosc))
        r = s.get("rozmowy") or {}
        obce = set((r.get("kategorie") or {}).keys()) - set(zd.IDY_KATEGORII)
        if obce:
            raise ValueError("%s: rodzaj_typ_surowe.rozmowy.kategorie ma klucze spoza stałej listy." % nazwa)
    pierwsze = [-1] * n_dni
    for _, s in z_sekcja:
        for i, v in enumerate(s["pierwsze_minuty"]):
            if v >= 0 and (pierwsze[i] < 0 or v < pierwsze[i]):
                pierwsze[i] = v
    wynik = {"wersja": zd.RODZAJ_TYP_WERSJA}
    for k in SKALARY_RODZAJU:
        wynik[k] = sum(int(s.get(k) or 0) for _, s in z_sekcja)
    wynik["godziny"] = suma_list([s["godziny"] for _, s in z_sekcja], 24)
    wynik["dni_tygodnia"] = suma_list([s["dni_tygodnia"] for _, s in z_sekcja], 7)
    wynik["pierwsze_minuty"] = pierwsze
    rozmowy = {}
    for k in SKALARY_ROZMOW:
        rozmowy[k] = sum(int((s.get("rozmowy") or {}).get(k) or 0) for _, s in z_sekcja)
    rozmowy["kategorie"] = dict(
        (idk, sum(int(((s.get("rozmowy") or {}).get("kategorie") or {}).get(idk) or 0) for _, s in z_sekcja))
        for idk in zd.IDY_KATEGORII)
    # kolejność kluczy jak w zbierz_dane.py
    wynik["rozmowy"] = {"razem": rozmowy["razem"], "kategorie": rozmowy["kategorie"],
                        "nieprzypisane": rozmowy["nieprzypisane"], "delegujace": rozmowy["delegujace"],
                        "bez_sesji": rozmowy["bez_sesji"]}
    uwagi = []
    for nazwa, s in z_sekcja:
        for u in s.get("uwagi", []):
            uwagi.append("[%s] %s" % (nazwa, u))
    for nazwa, d in dane:
        if not isinstance(d.get("rodzaj_typ_surowe"), dict):
            uwagi.append("[%s] Plik nie ma rodzaj_typ_surowe (starszy zbierz_dane.py): jego polecenia nie weszły "
                         "do kart Rodzaj pracy i Typ." % nazwa)
    wynik["uwagi"] = uwagi
    return wynik


def main(argv=None):
    ap = argparse.ArgumentParser(
        prog="polacz_dane.py",
        description="Łączy wyniki zbierz_dane.py (z --dni-po-agencie) z kilku komputerów jednej osoby.")
    ap.add_argument("pliki", nargs="+", help="pliki JSON z zbierz_dane.py (co najmniej dwa)")
    ap.add_argument("--wyjscie", default="dane-polaczone.json", help="plik wyniku; '-' = na ekran")
    a = ap.parse_args(argv)

    if len(a.pliki) < 2:
        return blad("podaj co najmniej dwa pliki do połączenia.")
    sciezki = [os.path.realpath(p) for p in a.pliki]
    if len(set(sciezki)) != len(sciezki):
        return blad("ten sam plik podano dwa razy; połączenie policzyłoby go podwójnie.")

    dane = []
    for p in a.pliki:
        try:
            d = wczytaj(p)
        except (OSError, ValueError) as e:
            return blad("nie da się wczytać %s: %s" % (p, e))
        nazwa = os.path.basename(p)
        if not isinstance(d["dni"], dict) or not isinstance(d["dni"].get("po_agencie"), dict):
            return blad("%s nie ma dziennych liczb po agencie (dni.po_agencie). Uruchom zbierz_dane.py "
                        "z parametrem --dni-po-agencie." % nazwa)
        dane.append((nazwa, d))

    rok = dane[0][1]["rok"]
    strefa = dane[0][1]["strefa"]
    for nazwa, d in dane:
        if d["rok"] != rok:
            return blad("różne lata: %s ma %s, %s ma %s." % (dane[0][0], rok, nazwa, d["rok"]))
        if d["strefa"] != strefa:
            return blad("różne strefy: %s ma %s, %s ma %s." % (dane[0][0], strefa, nazwa, d["strefa"]))
    start, n_dni = zd.lata_dni(rok)
    for nazwa, d in dane:
        if d["dni"].get("od") != start.isoformat():
            return blad("%s: dni.od = %s, oczekiwano %s." % (nazwa, d["dni"].get("od"), start.isoformat()))
        for ag, w in d["dni"]["po_agencie"].items():
            if len(w.get("polecenia", [])) != n_dni or len(w.get("sesje", [])) != n_dni:
                return blad("%s: dzienne liczby agenta %s nie mają %d dni." % (nazwa, ag, n_dni))

    # do_dnia = najpóźniejszy; dzień niepełny, jeśli plik o najpóźniejszym do_dnia tak go oznaczył
    daty = [(zd._data_iso(d["do_dnia"]), nazwa, d) for nazwa, d in dane]
    if any(x[0] is None for x in daty):
        return blad("nieczytelne do_dnia w jednym z plików.")
    do_dnia = max(x[0] for x in daty)
    niepelny = False
    for data, nazwa, d in daty:
        if data == do_dnia:
            n = d.get("do_dnia_niepelny")
            if n is None:  # starszy plik bez pola: dzień niepełny, gdy to nie koniec roku
                n = do_dnia < dt.date(rok, 12, 31)
            niepelny = niepelny or bool(n)
    idx_do = (do_dnia - start).days
    idx_oceny = idx_do - 1 if niepelny else idx_do

    # agenci: dzienne liczby, polecenia, dni, sesje, uwagi
    wybrani = [ag for ag in zd.AGENCI
               if any(ag in d["dni"]["po_agencie"] for _, d in dane)]
    if not wybrani:
        return blad("w plikach nie ma żadnego agenta w dni.po_agencie.")
    agenci = {}
    po_agencie = {}
    for ag in zd.AGENCI:
        if ag not in wybrani:
            agenci[ag] = {"znaleziony": None, "wybrany": False, "polecenia": 0,
                          "dni_z_poleceniami": 0, "sesje": 0, "uwagi": ["Żaden plik nie zawierał tego agenta."]}
            continue
        pol = suma_list([d["dni"]["po_agencie"][ag]["polecenia"] for _, d in dane if ag in d["dni"]["po_agencie"]], n_dni)
        ses = suma_list([d["dni"]["po_agencie"][ag]["sesje"] for _, d in dane if ag in d["dni"]["po_agencie"]], n_dni)
        po_agencie[ag] = {"polecenia": pol, "sesje": ses}
        rekordy = [(nazwa, d["agenci"].get(ag)) for nazwa, d in dane
                   if isinstance(d["agenci"].get(ag), dict) and d["agenci"][ag].get("wybrany")]
        znaleziony = any(r.get("znaleziony") for _, r in rekordy)
        uwagi = []
        szczegoly = {}
        for nazwa, r in rekordy:
            for u in r.get("uwagi", []):
                uwagi.append("[%s] %s" % (nazwa, u))
            if r.get("szczegoly"):
                szczegoly[nazwa] = r["szczegoly"]
        agenci[ag] = {
            "znaleziony": znaleziony,
            "wybrany": True,
            "polecenia": sum(pol),
            "dni_z_poleceniami": sum(1 for v in pol if v > 0),
            "sesje": sum(int(r.get("sesje") or 0) for _, r in rekordy),
            "uwagi": uwagi,
        }
        if szczegoly:
            agenci[ag]["szczegoly"] = szczegoly

    # kalendarz i udział
    pol = suma_list([po_agencie[ag]["polecenia"] for ag in wybrani], n_dni)
    ses = suma_list([po_agencie[ag]["sesje"] for ag in wybrani], n_dni)
    # najlepszy i najsłabszy dzień oraz próg urlopu tylko z poleceń z prawdziwym czasem (Antigravity jest szacowany)
    pol_dokladne = suma_list([po_agencie[ag]["polecenia"] for ag in wybrani if ag in zd.AGENCI_Z_CZASEM], n_dni)
    kal = zd.licz_kalendarz(pol, ses, start, idx_do, idx_oceny, pol_dokladne)
    kal["sesje_razem"] = sum(agenci[ag]["sesje"] for ag in wybrani)
    pol_agentow = dict((ag, agenci[ag]["polecenia"]) for ag in wybrani)
    udzial = {
        "miara": "polecenia",
        "polecenia": pol_agentow,
        "procent": zd.procenty(pol_agentow),
        "agentow_w_uzyciu": sum(1 for v in pol_agentow.values() if v > 0),
    }

    # tokeny
    tok_agenci = {}
    luki = []
    zrodla = {}
    uwagi_tok = []
    kompletne = True
    czas = 0.0
    for nazwa, d in dane:
        t = d["tokeny"]
        kompletne = kompletne and bool(t.get("kompletne"))
        czas += t.get("czas_skanu_s") or 0
        for u in t.get("uwagi", []):
            uwagi_tok.append("[%s] %s" % (nazwa, u))
        for ag, w in (t.get("agenci") or {}).items():
            if not isinstance(w, dict):
                continue
            acc = tok_agenci.setdefault(ag, {})
            for k, v in w.items():
                if isinstance(v, (int, float)) and not isinstance(v, bool) and k != "czas_skanu_s":
                    acc[k] = acc.get(k, 0) + v
            if w.get("luka"):
                luki.append(dict([("plik", nazwa)] + list(w["luka"].items())))
            zr = dict((k, w[k]) for k in ("zrodla", "pokrycie", "pelne_pokrycie") if k in w)
            if zr:
                zrodla[nazwa] = zr
    for ag in ("claude_code", "codex"):
        tok_agenci.setdefault(ag, None)
    razem_tok = sum(w["razem"] for w in tok_agenci.values() if w and "razem" in w)
    tokeny = {
        "razem": razem_tok,
        "kompletne": kompletne,
        "czas_skanu_s": round(czas, 1) if czas else None,
        "agenci": tok_agenci,
        "luki": luki,
        "zrodla_wg_plikow": zrodla,
        "uwagi": uwagi_tok,
    }

    dni = {"od": start.isoformat(), "polecenia": pol, "sesje": ses, "po_agencie": po_agencie}
    wynik = {
        "wersja": zd.WERSJA,
        "rok": rok,
        "strefa": strefa,
        "policzono": dt.datetime.now(dt.timezone.utc).astimezone().isoformat(timespec="seconds"),
        "do_dnia": do_dnia.isoformat(),
        "do_dnia_niepelny": niepelny,
        "polaczono_z": [{"plik": nazwa, "policzono": d.get("policzono"), "do_dnia": d["do_dnia"]}
                        for nazwa, d in dane],
        "agenci": agenci,
        "kalendarz": kal,
        "tokeny": tokeny,
        "udzial_agentow": udzial,
        "dni": dni,
    }
    try:
        powiedzonka = polacz_powiedzonka(dane, n_dni)
    except ValueError as e:
        return blad(str(e))
    if powiedzonka is not None:
        wynik["powiedzonka_surowe"] = powiedzonka
    try:
        rodzaj_typ = polacz_rodzaj_typ(dane, n_dni)
    except ValueError as e:
        return blad(str(e))
    if rodzaj_typ is not None:
        wynik["rodzaj_typ_surowe"] = rodzaj_typ
    tekst = zd.formatuj_json(wynik) + "\n"
    if a.wyjscie == "-":
        sys.stdout.write(tekst)
        sys.stdout.flush()
    else:
        sciezka = os.path.expanduser(a.wyjscie)
        katalog = os.path.dirname(os.path.abspath(sciezka))
        if not os.path.isdir(katalog):
            os.makedirs(katalog)
        with open(sciezka, "w", encoding="utf-8") as f:
            f.write(tekst)
        zd.info("Zapisano %s." % sciezka)
    return 0


if __name__ == "__main__":
    sys.exit(main())
