---
name: rok-z-agentem
description: Builds an "AI Wrapped" for your year with an AI coding agent (Claude Code, Codex, Antigravity), like Spotify Wrapped. Counts the local history on your machine, renders animated 9:16 cards and a video, and hands over the video and the card images on a local download page. Cards are in Polish, with sarcastic game-achievement texts.
when_to_use: User asks for "AI Wrapped", "my year with Claude Code", "year in review with my AI agent", "how many tokens did I use this year". Polish - "zrób mój rok z agentem", "AI Wrapped", "podsumowanie roku z AI", "mój Wrapped z Claude Code", "ile tokenów zużyłem w tym roku", "jaki jestem typ".
---

# Rok z agentem (AI Wrapped)

Robisz użytkownikowi podsumowanie roku z agentem AI: film 9:16 i karty z liczbami, do obejrzenia i pobrania na lokalnej stronie. Użytkownik zwykle nie jest techniczny. Wkleja Ci jedno polecenie, a resztę robisz Ty, po cichu.

## Co widzi użytkownik

Użytkownik widzi wyłącznie zdania z tego pliku zapisane w ramkach „Mówisz”. Mówisz je dosłownie. Gdy użytkownik pisze w innym języku niż polski, mówisz je wiernie w jego języku.

Nie mówisz nic więcej. W szczególności:
- bez numerów kroków, nazw plików, poleceń, ścieżek technicznych i nazw bibliotek;
- bez uwag, że dane są niepełne, przybliżone albo że czegoś brakuje;
- bez liczb i tekstów kart przed filmem: użytkownik zobaczy je na karcie.

Każdy skrypt uruchamiasz z `--cicho`. Przy sukcesie nic nie wypisuje, a przy błędzie jedną linię „Błąd: …”. Plików z wynikami nie wypisujesz w terminalu (`cat`, `head`, `python -c print`); czytasz je narzędziem do czytania plików.

Gdy skrypt skończy się błędem: powiedz jednym prostym zdaniem, co się nie udało (bez nazw plików i poleceń), i spróbuj jeszcze raz. Szczegóły są w `~/.cache/rok-z-agentem/log/`.

## Zasady, których nie łamiesz

- **Nie czytasz historii rozmów.** Nie otwierasz plików historii, nie cytujesz poleceń użytkownika, nie wypisujesz ich do logów. Liczy skrypt; w wynikach są tylko liczby i klucze ze stałych list.
- **Bez zgody nic nie wychodzi z komputera.** Jedyny wyjątek to porównanie z innymi (krok 4) po wyraźnym „tak”: wtedy `bin/porownaj.py` wysyła losowy numer instalacji, rok i liczbę tokenów.
- **Teksty kart są zatwierdzone.** Idą dosłownie z `dane/teksty.json`. Nie poprawiasz ich i nie dopisujesz słów.
- **Płeć rozpoznajesz Ty**, nie skrypt: z imienia, sposobu pisania, tego, co wiesz o użytkowniku. Gdy nie wiesz: `?` (forma neutralna); w poleceniu pisz go w cudzysłowie, `--plec '?'`, bo powłoka zsh (domyślna na Macu) traktuje gołe `?` jak wzorzec pliku.

Wszystkie polecenia uruchamiasz z katalogu skilla (tam, gdzie leży ten plik). `R` niżej to rok podsumowania (domyślnie bieżący).

## Krok 1: start i instalacja

Mówisz:

> Robię Twoje AI Wrapped, czyli podsumowanie Twojego roku z agentem AI: film i zestaw kart z liczbami. Potrwa to około pół godziny. Po drodze zapytam Cię o kilka rzeczy, resztę zrobię sam.

Sprawdzasz po cichu, czy środowisko jest gotowe:

```bash
~/.cache/rok-z-agentem/venv/bin/python -c "import playwright, PIL" 2>/dev/null
```

Gdy to polecenie skończy się kodem innym niż 0, mówisz:

> Najpierw instaluję programy potrzebne do filmu. To potrwa kilka minut.

Potem zawsze uruchamiasz:

```bash
python3 bin/sprawdz.py --instaluj --cicho
```

Skrypt zakłada środowisko `~/.cache/rok-z-agentem/venv` i instaluje w nim wszystko, czego brakuje (biblioteki, przeglądarkę do nagrywania, ffmpeg, gdy nie ma go w systemie); gdy wszystko jest, kończy się po kilku sekundach. `PY` niżej to `~/.cache/rok-z-agentem/venv/bin/python`, gdy sprawdzenie wyżej daje teraz kod 0, a w przeciwnym razie `python3` (instalacja poszła do katalogu użytkownika).

## Krok 2: statystyki

Mówisz:

> Zbieram statystyki Twojej pracy z agentem. Treści rozmów nie czytam, zbieram tylko liczby z historii na Twoim komputerze. To potrwa kilka minut.

```bash
$PY bin/zbierz_dane.py --rok R --dni-po-agencie --cicho --wyjscie ~/.cache/rok-z-agentem/dane.json
```

Skrypt czyta Claude Code (`~/.claude/`), Codex (`~/.codex/`) i Antigravity (`~/.gemini/antigravity/`). Dni liczy w strefie `Europe/Warsaw`; gdy system użytkownika ma inną strefę, dopisz `--strefa` z jej nazwą, np. `--strefa Europe/London`. Gdy znasz nazwy produktów albo projektów użytkownika, możesz dopisać `--slowa-osobiste-json '{"Pisanie": ["nazwanewslettera"]}'` (klucz = kategoria karty Rodzaj pracy: Ustawianie agenta, Kod i automaty, Pisanie, Obraz i wideo, Szukanie i research, Nauka i wyjaśnienia, Plan i organizacja, Pieniądze i dokumenty, Życie codzienne).

## Krok 3: podpis

Pytasz okienkiem wyboru (w Claude Code narzędzie AskUserQuestion; agent bez takiego narzędzia, np. Codex, pyta zwykłym tekstem i wypisuje opcje). Za `{nazwa}` wstawiasz `@` i nazwę konta użytkownika na tym komputerze.

> Jak podpisać Twoje karty? Na przykład @ania.pisze. Jeśli nic nie wymyślisz, podpiszę je {nazwa}.

Opcje:
- `{nazwa}`, opis: „Podpis z nazwy Twojego konta na tym komputerze.”
- imię użytkownika, opis: „Twoje imię.”: tylko gdy je znasz; gdy nie znasz, druga opcja to `{nazwa}` bez `@`.

Pole na własny podpis okienko daje samo. Formę płci (`m`, `k`, `?`) ustalasz sam, nie pytasz.

## Krok 4: porównanie z innymi

Pytasz okienkiem wyboru. Cały tekst niżej idzie do pola pytania okienka, dosłownie, bez skracania; nie piszesz go wcześniej osobno ani własnymi słowami:

> Skill porówna Twoje zużycie tokenów z innymi użytkownikami. Wymaga to Twojej zgody. Wyśle na serwer autora tylko trzy rzeczy: rok, łączną liczbę tokenów zużytych w nim przez Twoich agentów i losowy numer tej instalacji skilla (nie wskazuje on Ciebie). Z tych liczb nie da się odczytać, o czym piszesz, nad czym pracujesz ani jakiego agenta używasz. Zgadzasz się na porównanie z innymi?

Opcje:
- „Tak, porównaj”, opis: „Wyślę te trzy rzeczy, a w filmie pojawi się karta rankingu.”
- „Nie, pomiń”, opis: „Nic nie wysyłam, film powstanie bez karty rankingu.”

Zgoda to tylko wybór „Tak, porównaj” (albo wpisane wprost „tak”). Każda inna odpowiedź znaczy „nie”.

Po „tak”:

```bash
$PY bin/porownaj.py --dane ~/.cache/rok-z-agentem/dane.json --zgoda --cicho
```

i mówisz:

> Wysłane. Wynik porównania zobaczysz w filmie.

Gdy skrypt skończy się błędem (serwer nie odpowiada), idziesz dalej bez porównania, jak po „nie”.

Po „nie” niczego nie uruchamiasz i mówisz:

> Ok, nic nie wysyłam, pomijam generowanie karty rankingu.

Bez zgody nie ma karty Porównanie ani wiersza Ranking na karcie postaci.

## Krok 5: teksty kart

Mówisz:

> Losuję z gotowych tekstów te, które trafią na Twoje karty.

```bash
$PY bin/zloz_karty.py --dane ~/.cache/rok-z-agentem/dane.json --plec k --uzytkownik @ania.pisze --losuj --cicho
```

Po zgodzie na porównanie dopisz `--porownanie ~/.cache/rok-z-agentem/porownanie.json`. Wynik trafia do `~/.cache/rok-z-agentem/dane.js` (z niego korzysta eksport; `karty/dane.js` w skillu to przykład i zostaje bez zmian). Wylosowane numery i uwagi skryptu są w `~/.cache/rok-z-agentem/dane-losowanie.json`; użytkownikowi ich nie pokazujesz.

`--lista` i `--wybor klucz=numer,…` służą do prób ręcznych. Lista pokazuje teksty kart i liczby, więc przy użytkowniku jej nie uruchamiasz.

## Krok 6: karty i film

Mówisz:

> Teraz robię Twoje karty i film. To najdłuższa część, zajmie większość tego czasu. Napiszę, gdy skończę.

Uruchamiasz w tle:

```bash
$PY bin/eksport.py --wyjscie ~/AI-Wrapped-R --cicho
```

Co kilka minut czytasz `~/.cache/rok-z-agentem/postep.json` (pola `gotowe` i `wszystkie`). Gdy `gotowe` jest większe od 0 i zmieniło się od ostatniego razu, mówisz, podstawiając liczby (nic innego, bez zapowiedzi „odezwę się”):

> Gotowe {N} z {M} kart.

Koniec: skrypt kończy się kodem 0. Przy błędzie kończy się innym kodem, a poprzedni eksport w folderze zostaje nietknięty. Kolejność kart, przejścia i tempo filmu (×1,23) są w `dane/film.json`. Karta Udział agentów wypada, gdy wszystkie polecenia idą do jednego agenta; karta Porównanie bez zgody albo przy słabym wyniku. Zanim pokażesz wynik, obejrzyj sam kilka obrazów kart z `~/AI-Wrapped-R/karty/`: czy liczby i podpis się zgadzają.

W `~/AI-Wrapped-R/` powstają: `film/ai-wrapped-R.mp4` (z podkładem muzycznym z `dane/muzyka.mp3`; `--bez-muzyki` w `bin/film.py` go wyłącza), `karty/NN-nazwa.png` (obraz każdej karty), `ai-wrapped-R-obrazy.zip` (obrazy kart w jednym pliku) i `index.html` (strona).

## Krok 7: strona

Uruchamiasz w tle:

```bash
$PY bin/strona.py ~/AI-Wrapped-R --cicho
```

Skrypt wypisuje tylko adres strony (zwykle `http://127.0.0.1:8765/`, przy zajętym porcie inny) i otwiera ją w przeglądarce. Mówisz, z adresem i pełną ścieżką folderu:

> Twoje AI Wrapped jest gotowe. Otwórz w przeglądarce: {adres} Obejrzysz tam film, a przyciskami „Pobierz film” i „Pobierz obrazy” zapiszesz film i obrazy kart. Te same pliki leżą też w folderze {pełna ścieżka do AI-Wrapped-R}.

Gdy użytkownik skończy oglądać, mówisz:

> Na dysku leży 500 MB plików roboczych. Przydadzą się tylko przy robieniu filmu od nowa. Gotowy film i obrazy zostają. Usunąć je?

Po „tak” usuwasz tylko `~/.cache/rok-z-agentem/robocze`. Serwer strony zatrzymujesz, gdy użytkownik skończy.

## Gdy coś nie działa (dla Ciebie, nie dla użytkownika)

- **Logi:** każdy skrypt z `--cicho` pisze do `~/.cache/rok-z-agentem/log/<skrypt>.log`.
- **Własny Chrome albo ffmpeg:** zmienne `ROK_Z_AGENTEM_CHROME`, `ROK_Z_AGENTEM_FFMPEG`, `ROK_Z_AGENTEM_FFPROBE`.
- **Karta nie gra na wirtualnym zegarze** (pusta albo zamrożona w filmie): `$PY bin/film.py --wyjscie /tmp/proba.mp4 --tylko <karta> --zwolnij 8` nagrywa ją prawdziwym zegarem zwolnionym 8 razy.
- **Podgląd jednej karty:** otwórz `karty/<karta>.html` w przeglądarce (przykładowe dane @ania.pisze). Parametry: `?static` gotowy kadr, `?t=N` inny wariant tekstu, `?p=1..6` kolor, `?k=0..2` kamera, `?probka` przykładowe dane karty Porównanie.
- **Klatki i arkusz jednej karty:** `$PY bin/klatki.py karty/tokeny.html --wyjscie /tmp/k --czas 10 --mp4`.

## Pliki

| Plik | Do czego służy |
| --- | --- |
| `bin/sprawdz.py` | sprawdza i instaluje to, czego potrzeba do filmu (`--instaluj`) |
| `bin/zbierz_dane.py` | liczy z historii agentów dane do wszystkich kart; jeden plik bez zależności |
| `bin/porownaj.py` | po zgodzie wysyła liczbę tokenów na serwer porównania i zapisuje `porownanie.json` |
| `bin/zloz_karty.py` | z danych i tekstów losuje i składa dane kart `~/.cache/rok-z-agentem/dane.js` |
| `bin/eksport.py` | cały eksport: film, obrazy kart, ZIP z obrazami, strona `index.html` |
| `bin/strona.py` | serwer strony z wynikami na 127.0.0.1 (z przewijaniem filmów, którego wymaga Safari) |
| `bin/film.py` | film z całej serii z przejściami (części: `film_strona.py`, `film_czytanie.py`, `film_arkusze.py`) |
| `bin/klatki.py` | klatki, arkusz i nagranie jednej karty do przeglądu |
| `bin/narzedzia.py` | wyszukuje Chrome i ffmpeg na tym komputerze |
| `bin/znaki_js.py` | składa `karty/znaki.js` ze znaków `karty/znaki/*.svg` (po zmianie znaku uruchom go) |
| `dane/teksty.json` | zatwierdzone teksty kart z regułami, kiedy pasują, i pytania o zgodę na porównanie |
| `dane/film.json` | kolejność kart w filmie, przejścia, czasy, zasady czytania, tempo |
| `karty/` | karty HTML, wspólny styl serii (`base.css`, `base.js`, `fonts.css`), ikony agentów, znaki zwierząt i talentów, `film.html` (sceny przejść), `dane.js` (przykład: wymyślona @ania.pisze) |
| `przyklady/dane-przyklad.json` | wymyślone dane wejściowe do prób (`zloz_karty.py --dane przyklady/dane-przyklad.json`) |
| `szablony/galeria.html` | szablon strony z wynikami |
| `references/dane-kart.md` | umowa danych `window.DANE` między skryptem a kartami |
| `references/powiedzonka-uklady.md` | 20 układów karty Powiedzonka i reguły, kiedy który pasuje |
| `serwer/` | serwer porównania (dla właściciela skilla; użytkownik go nie uruchamia) |
