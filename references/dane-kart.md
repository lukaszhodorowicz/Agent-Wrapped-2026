# Umowa danych kart AI Wrapped (wersja 1)

Karty to strony HTML w `karty/`. Każda karta czyta jeden obiekt `window.DANE` z pliku `dane.js`. Karty otwarte z dysku pokazują przykład z `karty/dane.js` (wymyślona @ania.pisze); dane użytkownika podaje kartom serwer `bin/film.py` (opcja `--dane`, domyślnie `~/.cache/rok-z-agentem/dane.js`).
Plik `dane.js` składa skrypt `bin/zloz_karty.py` z wyniku `bin/zbierz_dane.py` (albo `bin/polacz_dane.py`), z tekstów w `dane/teksty.json` i z wyboru agenta (płeć, wybrane warianty). Domyślnie zapisuje go w `~/.cache/rok-z-agentem/dane.js` (nie w skillu); `--wyjscie karty/dane.js` nadpisuje przykład.
Karta niczego nie liczy z historii: dostaje gotowe liczby i gotowe teksty z podstawionymi liczbami i formami płci.

## Jak karta wczytuje dane

W `<head>` karty, przed wszystkim innym:

```html
<script>
  (function () {
    var d = new URLSearchParams(location.search).get("d");
    document.write('<script src="' + (d ? "dane-" + d : "dane") + '.js"><\/script>');
  })();
</script>
```

`?d=nazwa` wczytuje `dane-<nazwa>.js` (np. drugi zestaw danych do porównania wyglądu), bez `d` wczytuje `dane.js`. W repozytorium `karty/dane.js` to przykład: wymyślona użytkowniczka @ania.pisze.

## Parametry adresu, które obsługuje każda karta

- `?p=1..6` zestaw kolorów jak we wzorze (1–4 ciemne, 5–6 jaskrawe odwrócone). Karta ma własny kolor domyślny.
- `?k=0..N` prowadzenie kamery (0 bez kamery). Karta ma własne prowadzenie domyślne.
- `?t=N` wariant tekstu (numer od 1 w tablicy `warianty`); bez `t` karta bierze `wybrany`.
- `?d=nazwa` plik danych (wyżej).
- `?static` nieruchomy, gotowy kadr.

## Obiekt `window.DANE`

```js
window.DANE = {
  wersja: 1,
  rok: 2026,
  uzytkownik: "@twojanazwa",        // stopka karty
  plec: "m",                         // "m", "k" albo "?" (rozpoznaje agent, nie skrypt)
  tokeny: {
    razem: 227912345678,             // liczba całkowita
    liczba: "227",                   // główna liczba na karcie, już zaokrąglona, z przecinkiem dziesiętnym gdy trzeba ("2,5")
    jednostka: "mld",                // "tys.", "mln", "mld" albo "" (gdy poniżej tysiąca)
    jednostka_slownie: "miliardów",  // forma do napisu pod liczbą: "miliardów tokenów"
    slownie: "227 miliardów",        // jak w tekstach
    polecenia_razem: 98458,          // wszystkie polecenia roku
    na_polecenie: "2,3 mln",         // tokeny na jedno polecenie, już sformatowane
    agenci: [                        // malejąco; tylko agenci, którzy mają tokeny
      { id: "claude_code", nazwa: "Claude Code", razem: 213445042246, slownie: "213 miliardów" },
      { id: "codex", nazwa: "Codex", razem: 14467303232, slownie: "14,5 miliarda" }
    ],
    kompletne: false,                // false: część historii zginęła, liczba jest dolną granicą
    uwaga: "Brak zapisów 11.11–11.12: liczba jest dolną granicą."
  },
  udzial_agentow: {
    agentow_w_uzyciu: 3,             // gdy 1, karty udziału agentów nie pokazujemy
    szacunek: true,                  // true, gdy któryś agent jest liczony szacunkowo
    uwaga: "Antigravity liczony szacunkowo.",
    agenci: [                        // malejąco po procencie; procenty całkowite, razem 100
      { id: "claude_code", nazwa: "Claude Code", procent: 92, polecenia: 96079, dni: 328,
        ikona: "ikony/claudecode-color.svg", ikona_mono: "ikony/claudecode.svg" },
      { id: "antigravity", nazwa: "Antigravity", procent: 6, polecenia: 6231, dni: 50,
        ikona: "ikony/antigravity-color.svg", ikona_mono: "ikony/antigravity.svg" },
      { id: "codex", nazwa: "Codex", procent: 2, polecenia: 2379, dni: 83,
        ikona: "ikony/codex-color.svg", ikona_mono: "ikony/codex.svg" }
    ]
  },
  teksty: {
    tokeny: {
      wybrany: 0,                    // indeks w warianty, wybrany przez agenta
      warianty: [                    // tylko warianty pasujące do liczby, już z liczbami
        { id: 1, etykieta: "Nowe osiągnięcie!", tytul: "Spacerowicz Układu Słonecznego",
          tresc: "258 miliardów tokenów. Gdyby każdy był krokiem, …", tekst: "(cały tekst złożony z trzech pól)" }
      ]
    },
    udzial_agentow: {
      wybrany: 0,
      naglowek: "Pracujesz z trzema agentami.",
      warianty: [ { id: 11, etykieta: "Zdobywasz odznakę:", tytul: "Bajka o trzech braciach", tresc: "Claude Code 92%, …", tekst: "…" } ]
    }
  }
};
```

### Karta Seria i Okładka (wersja 1.1, 19.12.2026)

```js
window.DANE.kalendarz = {
  dni_w_roku: 365,                   // 366 w roku przestępnym
  do_dnia: "2026-12-19",             // ostatni dzień z danymi
  do_dnia_idx: 352,                  // indeks w tablicy polecenia (0 = 1 stycznia)
  pierwszy_dzien: "2026-01-16", pierwszy_idx: 15,
  dni_z_agentem: 329,
  polecenia: [0, 0, 5, …],           // długość dni_w_roku; dni po do_dnia = null (jeszcze ich nie było)
  progi: [180, 420],                 // natężenie dnia: poziom 1 do progi[0], 2 do progi[1], 3 powyżej (tercyle dni z agentem)
  passa: { dni: 327, od: "2026-01-27", do: "2026-12-19", od_idx: 26, do_idx: 352 },
  najlepszy: { data: "2026-11-25", idx: 328, polecenia: 1588 },
  najslabszy: { data: "2026-01-27", idx: 26, polecenia: 3 },          // null, gdy dni_z_agentem < 5 albo to ten sam dzień co najlepszy
  urlop: { od: "2026-02-13", do: "2026-02-19", od_idx: 43, do_idx: 49, dni: 7 }, // null, gdy go nie ma
  polecenia_razem: 111425
};
window.DANE.teksty.seria = {
  naglowek: { numer: 1, etykieta: "Odblokowałeś osiągnięcie:", tytul: "Zero życia prywatnego!", tresc: "", tekst: "…" },
  ujecia: {                          // podpisy kolejnych ujęć kamery; null = ujęcia nie ma
    wejscie:    { tytul: "Rok z głowy.", tresc: "Agent nadal z Tobą rozmawia. Nagroda: zaraz ją zobaczysz.", tekst: "…" },
    passa:      { tytul: "Twoja najlepsza passa: 327 dni z rzędu.", tresc: "Od 27 stycznia do 19 grudnia.", tekst: "…" },
    urlop:      { tytul: "13–19 lutego.", tresc: "Urlopik?", tekst: "…" },
    najlepszy:  { tytul: "Co tu się wydarzyło?", tresc: "1588 poleceń jednego dnia. Zbudowałeś SkyNet?", tekst: "…" },
    najslabszy: { tytul: "27 stycznia: 3 polecenia.", tresc: "Dzień bez agenta? Nie było prądu?", tekst: "…" }
  }
};
window.DANE.teksty.okladka = {
  wybrany: 0,
  warianty: [ { id: 1, etykieta: "", tytul: "Rok 2026 z agentem.", tresc: "Przeżyliście oboje. Jakim cudem?", tekst: "…" } ]
};
```

### Karta Polecenia dziennie (wersja 1.2, 19.12.2026)

```js
window.DANE.polecenia_dziennie = {
  srednio: 338.7,                    // polecenia_razem / dni_z_agentem
  liczba: 339,                       // zaokrąglona, na kartę
  slownie: "339 poleceń",            // liczba z formą rzeczownika (1 polecenie, 33 polecenia, 339 poleceń)
  polecenia_razem: 111425,
  dni_z_agentem: 329
};
window.DANE.teksty.polecenia_dziennie = {
  wybrany: 0,
  naglowek: { etykieta: "Odbierasz tytuł:", tytul: "Jeszcze jedno i idę spać", tresc: "(wypowiedziane 339 razy)", tekst: "…" },
  warianty: [ { id: 1, etykieta: "Nowe osiągnięcie!", tytul: "Klawiatura w płomieniach", tresc: "339 poleceń dziennie. Nagroda: żadna. …", tekst: "…" } ]
};
```

Bez „co najmniej”: liczba poleceń jest pełna.

Polecenia z prawdziwym czasem a Antigravity (P-9708, ustalenie zlecającego z 19.12.2026): Antigravity nie zapisuje czasu poleceń. Rozmowa jest przypisana do dnia ostatniego wpisu, a liczba poleceń w niej pochodzi z FTS albo ze współczynnika poleceń na krok, więc dzienne liczby Antigravity są szacowane i zmieniają się razem z lokalną bazą (na Macu 19.12.2026 po 15:30: 4839 poleceń zamiast 6231; rekordowy dzień Serii przeskakiwał z 21.09 na 25.11). Dlatego `licz_kalendarz` w `bin/zbierz_dane.py` (wołany też z `bin/polacz_dane.py`, który dostaje do tego dzienne liczby agentów z czasem) liczy tak:

- tylko z poleceń Claude Code i Codexa (stała `AGENCI_Z_CZASEM`): `kalendarz.najlepszy` (najlepszy dzień), `kalendarz.najslabszy` (najsłabszy dzień, tylko spośród dni z co najmniej jednym takim poleceniem), typowa liczba poleceń (mediana tych dni, pole `typowa_liczba_polecen`) i próg urlopu (15% typowej liczby) razem z oceną, czy dany dzień jest poniżej progu;
- ze wszystkich agentów razem: czy dzień był aktywny (`dni_z_agentem`, passa, pierwszy i ostatni dzień, przerwa), sumy poleceń (`polecenia_razem`, `polecenia_dziennie`, `kalendarz.polecenia` do natężenia dni i progów) oraz udział agentów;
- gdy Claude Code i Codex razem nie mają ani jednego polecenia, wszystkie te liczby biorą się z sum wszystkich agentów (jedyny agent z szacunkiem nie zostaje bez kalendarza).

Skutek: liczba na ujęciu „najlepszy” Serii (np. „1342 polecenia jednego dnia”) może być niższa niż liczba na kafelku tego dnia w kalendarzu, jeśli Antigravity dołożył tego dnia swoje (szacowane) polecenia. To zamierzone. Doctest: `python3 -m doctest bin/zbierz_dane.py`.

Reguły Serii: urlop to najdłuższy z `urlopy` ze `zbierz_dane.py` (przy remisie późniejszy), z pominięciem rozruchu, czyli urlopu, który zaczyna się w ciągu 14 dni od pierwszego dnia z agentem. Podpis passy znika, gdy passa ma mniej niż 3 dni. Liczby od 1000 do 9999 bez odstępu („1588 poleceń”, jak w tekście autora), od 10 000 z twardą spacją. Płeć „?”: nagłówek 1 i wariant Okładki 4 odpadają, bo nie mają formy bezosobowej.

Tekst osiągnięcia ma trzy pola i karta stawia je w osobnych liniach z wolną linią między nimi (decyzja D-2026-12-19-52): `etykieta` (np. „Nowe osiągnięcie!”, bywa pusta), `tytul` (nazwa osiągnięcia, skrzynki albo przedmiotu, np. „Ostrzeżenie systemu”; karta ją wyróżnia), `tresc`. `tekst` to te trzy pola złożone w jedno zdanie, dla agenta i podglądu. W żadnym polu nie ma nawiasów «».

### Karta Powiedzonka (wersja 1.3, 19.12.2026)

Dwadzieścia układów karty (`karty/powiedzonka-01.html` … `powiedzonka-20.html`, teksty i reguły „Dla kogo” w `references/powiedzonka-uklady.md`) czyta jedną sekcję `DANE.powiedzonka`. Karty niczego nie liczą i nie mają własnych liczb. Układ wybiera agent: losuje jeden numer z `pasuje` (D-2026-12-18-06) i podaje go w `--wybor powiedzonka=N`.

```js
window.DANE.powiedzonka = {
  polecenia: 89179,                   // polecenia wzięte do analizy (bez „/”, „!” i pustych)
  dni: 329,                           // dni z co najmniej jednym takim poleceniem
  zwroty: [ { tekst: "dalej", liczba: 3004 }, … ],   // do 30 najczęstszych zwrotów, malejąco (remis alfabetycznie)
  przeklenstwa: [ { tekst: "k*@wa", liczba: 6126 } ], // jedna pozycja na rodzinę słów, forma z gwiazdką, malejąco
  K: 7739,                            // suma wszystkich rodzin przekleństw
  obelgi: [ { tekst: "d*bilu", liczba: 124 }, … ],
  O: 216,                             // suma obelg
  grzecznosci: [ { tekst: "super", liczba: 537 }, … ],   // super, dzięki, dziękuję, proszę, przepraszam, brawo (tylko > 0)
  G: 1331,                            // suma grzeczności
  przepraszam: 21,
  podziekowania: 449,                 // dzięki + dziękuję
  pytania_procent: 41.2,              // procent poleceń z „?”, jedno miejsce po przecinku
  pytajace: [ { tekst: "co to znaczy", liczba: 918 }, … ],   // do 5 najczęstszych fraz pytających
  caps: 91,                           // polecenia z co najmniej 10 literami, w których co najmniej 80% liter jest wielkich
  poczatki: [ { tekst: "ok", liczba: 5395 }, … ],            // do 8 najczęstszych początków poleceń
  mediana_znakow: 86,                 // mediana długości wpisanego tekstu w znakach
  typ: { nazwa: "BEZ OGRÓDEK", pokrewne: ["Śledczy", "Poganiacz"], co_ktore_przeklenstwo: 15 },  // N / liczba najczęstszego przekleństwa, null gdy ich nie ma
  slownik: [ { mowisz: "k*@wa", liczba: 6126, agent_slyszy: "proszę o poprawkę" }, … ],          // [] gdy układ 11 nie pasuje
  pasuje: [1, 2, 3, 4, 6, …]          // numery układów, których reguła „Dla kogo” jest spełniona
};
window.DANE.powiedzonka_uklad = 7;    // tylko gdy podano --wybor powiedzonka=7 (musi być w pasuje)
```

Skąd to się bierze: `bin/zbierz_dane.py` zapisuje sekcję `powiedzonka_surowe` (same liczniki, które da się dodawać między komputerami: liczby i klucze ze stałych list wpisanych w skrypt), `bin/polacz_dane.py` je sumuje, `bin/zloz_karty.py` składa z nich `DANE.powiedzonka`. Pola `powiedzonka_surowe`: `polecenia`, `po_dniach` (polecenia na dzień roku, z tego `dni`), `zrodla` (polecenia na agenta), `pominiete`, `pytania`, `caps`, `dlugosci` (histogram długości, powyżej 5000 znaków razem pod „5001+”, z tego mediana), `zwroty`, `grzecznosci`, `pytajace`, `poczatki`, `przeklenstwa`, `obelgi` (klucz → liczba), `uwagi`.

Zasady liczenia (ustalone, nie zmieniamy bez zgody autora):

- Teksty: Claude Code `~/.claude/history.jsonl` pole `display` (to, co osoba wpisała; wklejki `pastedContents` pomijane), Codex `~/.codex/history.jsonl` pole `text`, Antigravity `user_body` z lokalnej bazy (gdy jest; dzień = dzień rozmowy, więc przybliżony; baza nie oddziela wklejek). Ten sam rok i strefa co reszta skryptu. Z tekstu znikają znaczniki wklejeń i obrazków (`[Pasted text #1 +20 lines]`, `[Image #1]`). Polecenia zaczynające się od `/` i `!` nie wchodzą do analizy słów.
- Dopasowanie: małe litery, całe słowa (słowa frazy dzielą tylko spacje; „dalej” nie łapie „dalejże”), każda fraza także bez polskich znaków („dzieki”, „prosze”) liczona do formy z polskimi znakami. Liczy się każde wystąpienie, nie polecenie. Najdłuższe dopasowanie wygrywa: „dalej” w „i tak dalej” liczy się tylko do „i tak dalej”.
- `zwroty`: stała lista ok. 130 wtrąceń, reakcji i nawyków mowy (stała `ZWROTY` w `zbierz_dane.py`): dalej, po prostu, nie wiem, ok, czyli, właśnie, dobrze, gotowe i frazy pytające. Bez słów poleceń (czasowników w trybie rozkazującym, którymi zleca się zadanie: sprawdź, przeczytaj, zrób, napisz, także „czy możesz zrobić”), bez słów funkcyjnych, przekleństw i obelgi. Na kartę trafiają tylko frazy z tej listy, nigdy słowa wyłowione z poleceń. Początki poleceń (`poczatki`) to te same frazy plus „co to” (bez jednoliterowych spójników „a” i „i”).
- `przeklenstwa`: rodziny słów (kurwa i odmiany, ch*j i h*j z odmianami, pierdolić i pochodne, jebać i pochodne, pizda, skurwysyn). Łagodnych (kurde, kurczę, cholera, pierdoły) nie liczymy. Jedna stała forma na rodzinę w `FORMY_PRZEKLENSTW` w `zloz_karty.py`: zatwierdzona k*@wa, reszta to propozycje czekające na akcept autora.
- `obelgi`: debil, idiota, kretyn, dureń, matoł, imbecyl z odmianami, formy w `FORMY_OBELG` (zatwierdzone d*bilu i id*oto, reszta to propozycje).
- `grzecznosci`: super, dzięki, dziękuję, proszę, przepraszam, brawo.
- `typ` (układ 12), pierwszy spełniony warunek wygrywa: K/N ≥ 3% → BEZ OGRÓDEK; pytajnik ≥ 35% → Śledczy; zwrot nr 1 to dalej, ok albo od razu → Poganiacz; G > K + O → Dżentelmen; w pozostałych przypadkach Konkretny. `pokrewne` to do 2 kolejnych typów, których warunek też jest spełniony (warunek Konkretnego jest spełniony zawsze). `co_ktore_przeklenstwo` to N podzielone przez liczbę NAJCZĘSTSZEGO przekleństwa (`przeklenstwa[0].liczba`), zaokrąglone, bo karta pisze je obok nazwy tego jednego przekleństwa; `null`, gdy przekleństw nie ma. Zasada kart: gdy przy liczbie stoi nazwa konkretnego przekleństwa (karty 5, 12, 16), liczba jest liczbą tego przekleństwa, a nie sumą K; suma K, O i G jest tam, gdzie karta nie nazywa jednego słowa (karty 6, 7, 18).
- `slownik` (układ 11): wiersze z zatwierdzonej puli tłumaczeń (no ale, i co, k*@wa, nie wiem; nic się nie dopisuje) dla zwrotów, które są w 30 najczęstszych (zwroty i przekleństwa razem) i mają co najmniej 10 wystąpień; gdy takich wierszy jest mniej niż 3, lista jest pusta.
- `pasuje`: układ n jest na liście, gdy spełnia „Dla kogo” z `references/powiedzonka-uklady.md`: 1: T1 ≥ 10 (T1 = liczba zwrotu z miejsca 1); 2: piąty zwrot ≥ 20; 3: co najmniej 7 zwrotów po ≥ 30; 4: co najmniej 4 zwroty po ≥ 3; 5: K ≥ 20 i najczęstsze przekleństwo ma więcej wystąpień niż T1; 6: G ≥ 10; 7: co najmniej 5 słów po ≥ 10 z co najmniej dwóch grup (grzeczności, „no ale” / „nie wiem” / „o co chodzi”, przekleństwa i obelgi); 8: N ≥ 2000; 9: co najmniej 3 zwroty po ≥ 3; 10: co najmniej 4 zwroty po ≥ 10; 11: słownik ma co najmniej 3 wiersze; 12: zawsze; 13: caps ≥ 5; 14: pierwszy początek ≥ 5 i co najmniej 3 początki; 15: pytania_procent od 10 do 90 i jest co najmniej jedna fraza pytająca; 16: K + O ≥ 50; 17: co najmniej 12 zwrotów po ≥ 10; 18: przepraszam + podziękowania ≥ 5; 19: co najmniej 4 zwroty po ≥ 3; 20: mediana od 10 do 500 znaków i jest co najmniej jeden zwrot.
- Prywatność (D-2026-12-18-07): treść poleceń czyta wyłącznie skrypt; w żadnym pliku wyniku nie ma treści poleceń, tylko klucze ze stałych list i liczby. Model nie czyta poleceń, nie wypisuje ich na ekran ani do logów.

### Karty Rodzaj pracy i Typ (wersja 1.4)

Karty `karty/rodzaj.html` i `karty/typ.html` czytają `DANE.rodzaj_pracy`, `DANE.typ` i ich teksty. Karty niczego nie liczą. Agent losuje tylko nagłówki (`--wybor rodzaj_naglowek=N,typ_naglowek=N`, N od 1 do 3); wariant tekstu Rodzaju i zwierzę Typu wybiera skrypt z danych.

```js
window.DANE.rodzaj_pracy = {
  jednostka: "rozmów",
  kategorie: [ { nazwa: "Ustawianie agenta", procent: 34 }, … ],   // 9 kategorii malejąco, procenty całkowite, razem 100 (metoda największych reszt)
  nieprzypisane: 0,                                               // zawsze 0: karta dodaje to pole do „Pozostałych”
  rozmowy_nieprzypisane: 3046                                     // liczba rozmów bez rozpoznanego rodzaju (poza procentami)
};
window.DANE.typ = {
  zwierze: "Mrówka",
  plik: "mrowka",                    // nazwa znaku zwierzęcia z tabeli cech (bez polskich znaków)
  znak: "mrowka",                    // karty/znaki/<znak>.svg; "" gdy pliku znaku nie ma
  cecha: "codzienny",                // nazwa cechy z tabeli
  wartosc: "97% dni z pracą",        // wartość cechy jak w tekście
  sila: 1.18,                        // (wartość − przeciętnie) / (bardzo mocno − przeciętnie)
  ranking: [ { zwierze: "Mrówka", sila: 1.18 }, … ],              // 5 najsilniejszych cech (razem ze Smokiem)
  odznaka_brak: true,                // tylko gdy nie ma pliku znaku SVG zwierzęcia (znak == "")
  uwagi: [ "Brak znaku …" ]          // tylko decyzje składania (brak znaku)
};
window.DANE.atrybut = {            // tylko gdy któryś atrybut ma dane (karta końcowa); brak pola = brak znaku atrybutu
  id: "polecenia",                   // seria | przeklenstwa | od-nowa | pora | polecenia | slowo
  nazwa: "Polecenia dziennie",       // Seria dni | Przekleństwa | Od nowa | Pora startu | Polecenia dziennie | Słowo roku
  plik: "polecenia",                 // karty/znaki/atrybuty/<plik>.svg (równe id); "" gdy pliku nie ma, karta nie pokazuje wtedy atrybutu
  sila: 1.14                         // (wartość − przeciętnie) / (bardzo mocno − przeciętnie), jak przy cechach typu
};
window.DANE.teksty.rodzaj_pracy = { wybrany: 1, naglowek: "…", etykieta: "…", tytul: "…", tresc: "…" };   // wybrany = numer wariantu 1-10
window.DANE.teksty.typ = { naglowek: "Przydzielono Ci klasę: Mrówka. …", tresc: "327 dni z rzędu. …" };  // karta pokazuje tylko treść zwierzęcia
```

Skąd to się bierze: `bin/zbierz_dane.py` zapisuje sekcję `rodzaj_typ_surowe` (liczniki do dodawania między komputerami; ten sam przebieg po tekstach co Powiedzonki), `bin/polacz_dane.py` je sumuje, `bin/zloz_karty.py` składa z nich i z `powiedzonka_surowe` oba obiekty. Pola `rodzaj_typ_surowe`: `polecenia` (jak w Powiedzonkach), `godziny` (24, polecenia z godziną), `bez_godziny` (Antigravity), `dni_tygodnia` (7, poniedziałek = 0), `pierwsze_minuty` (na każdy dzień roku najwcześniejsza minuta doby z poleceniem, −1 = brak, przy łączeniu minimum), `wklejki`, `wklejki_same`, `poganiacz`, `clear`, `model`, `rozmowy` (`razem`, `kategorie` jako id → liczba, `nieprzypisane`, `delegujace`, `bez_sesji`), `uwagi`. Słowa osobiste użytkownika (`--slowa-osobiste-json '{"Pisanie": ["mojnewsletter"]}'`, napis, nie plik, bo skrypt bywa puszczany przez stdin; klucz = nazwa kategorii z karty) agent dopisuje z tego, co wie o użytkowniku; służą tylko do liczenia i nie trafiają do wyniku.

Rodzaj pracy (ustalone, nie zmieniamy bez zgody autora):

- Jednostka to rozmowa (Claude Code `sessionId`, Codex `session_id`, Antigravity `conversation_id`). Liczy się rozmowa z co najmniej jednym poleceniem wziętym do analizy (bez „/”, „!” i pustych). Rozmowa trafia do kategorii z największą liczbą trafień słów kluczowych we wszystkich swoich poleceniach (każde wystąpienie; początki słów, małe litery, także bez polskich znaków; frazy z odstępami). Najmniej 2 trafienia, remis albo mniej = nieprzypisana. Słowa wpisane w `KATEGORIE_RODZAJU` w `zbierz_dane.py`; z „Ustawiania agenta” usunięto claude, codex, model, agent, token (padały w prawie każdej rozmowie i dawały 40%). Wyjątki przy dopasowaniu (`WYJATKI_SLOW`): „termin” nie łapie „terminal…”, „plan” nie łapie „plansz…”, „kod” nie łapie „kodeks…” ani „kodex” (tak bywa zapisywany Codex). Procenty kart i cech liczone są wśród rozmów z rozpoznanym rodzajem (mianownik bez nieprzypisanych); nieprzypisane to tylko liczba `rozmowy_nieprzypisane`.
- Tekst: wariant kategorii z pierwszego miejsca (1 ustawianie, 2 kod, 3 pisanie, 4 obraz i wideo, 5 research, 6 nauka, 7 plan, 8 pieniądze, 9 życie codzienne), wariant 10 („Mydło i powidło”), gdy pierwsza kategoria ma na karcie (procent wśród rozpoznanych) mniej niż 20%. Liczba w tekście = procent własnej kategorii wariantu. Wariant 3: „Autor Widmo” (m i ?), „Autorka Widmo” (k), D-2026-12-19-59. Nagłówek 1 z 3.

Typ (ustalone, nie zmieniamy bez zgody autora): 27 cech z tabeli „4. Typ: 27 cech”, każda z granicami „przeciętnie” i „bardzo mocno” (stała `CECHY` w `zloz_karty.py`). Siła = (wartość − przeciętnie) / (bardzo mocno − przeciętnie), typ = zwierzę cechy o największej sile, remis wygrywa cecha wyżej w tabeli. Definicje:

- pora (Skowronek 4:00-9:00, Pszczoła 9:00-17:00, Jeż 17:00-22:00, Sowa 22:00-4:00): udział poleceń w przedziale, w strefie `--strefa` (polecenia Antigravity bez godziny nie wchodzą);
- Mrówka: dni z agentem / dni od pierwszego dnia z agentem do ostatniego dnia danych; Zając: udział poleceń w 20% dni z największą liczbą poleceń (spośród dni z poleceniem, 20% w górę); Wydra i Koń: udział poleceń w soboty i niedziele (Koń: im mniej, tym mocniej);
- Dzięcioł: polecenia krótsze niż 25 znaków; Słowik: mediana długości (ta sama co w Powiedzonkach); Kot: polecenia z „?”; Sroka: polecenia z niepustym `pastedContents` albo znacznikiem wklejki (także linie złożone tylko z wklejki, które nie są w `polecenia`; w mianowniku też);
- Smok (nerwy): (K + polecenia caps) na 100 poleceń; Gołąb: (proszę + dzięki + dziękuję + przepraszam) na 100; Foka: (super + brawo + świetnie) na 100; Żółw: suma tych trzech na 100 (im mniej, tym mocniej); liczniki z `powiedzonka_surowe`;
- Owczarek: polecenia złożone tylko z „dalej”, „ok”, „okej”, „rób” (z interpunkcją, także po kilka naraz) na 100; Wilk: udział rozmów z najwyżej 3 poleceniami, których pierwsze ma co najmniej 300 znaków; Jaszczurka: `/clear` i `/new` na 100 poleceń; Ośmiornica: `/model` na 100 poleceń (liczone są polecenia „/”, ale mianownik to polecenia bez „/” i „!”, jak w tabeli z 18.12);
- Bóbr, Kruk, Borsuk (szukanie + nauka), Paw, Pająk, Wiewiórka (plan + pieniądze), Papuga: udziały z karty Rodzaj pracy (wśród rozmów z rozpoznanym rodzajem, te same co na karcie).
- Smok wygrywa jak każda cecha (tekst zatwierdzony D-2026-12-19-62, znak `karty/znaki/smok.svg`). Brak pliku znaku SVG: `typ.znak = ""` i `typ.odznaka_brak = true` (karty Typ i końcowa nie pokażą wtedy znaku).
- Liczby w tekstach zwierząt: Mrówka = dni z rzędu z `kalendarz.passa`; Skowronek = mediana godziny pierwszego polecenia dnia (H:MM, w dół do 5 minut); Zając = „Połowa” przy 45-55%, w innym razie procent; Gołąb = proszę + dziękuję; Foka = liczba pochwał; Żółw = liczba przekleństw (K) i pochwał; Owczarek = liczba takich poleceń; Jaszczurka = liczba `/clear` i `/new`; Ośmiornica = liczba `/model`; reszta = wartość własnej cechy.
- Prywatność: jak w Powiedzonkach (D-2026-12-18-07). W wynikach tylko liczby i klucze ze stałych list (`IDY_KATEGORII`), żadnego tekstu poleceń, nazw projektów ani ścieżek.

Atrybut (karta końcowa, ustalone przez autora 19.12.2026): drugi, mały znak obok znaku zwierzęcia. `bin/zloz_karty.py` bierze spośród 6 atrybutów ten o największej sile, liczonej jak siła cech Typu: (wartość − przeciętnie) / (bardzo mocno − przeciętnie). Stała `ATRYBUTY` w skrypcie; remis wygrywa wcześniejszy na liście, atrybut bez danych jest pomijany. Wymuszenie: `--wybor atrybut=<id>` (odmowa, gdy atrybut powtarza cechę zwierzęcia albo nie ma danych). Wartości i granice:

| id | nazwa | wartość | przeciętnie | bardzo mocno | pomijany przy |
| --- | --- | --- | --- | --- | --- |
| `seria` | Seria dni | `kalendarz.passa.dni` | 14 | 120 | Mrówka |
| `przeklenstwa` | Przekleństwa | przekleństwa (K) na 100 poleceń | 1 | 8 | Smok |
| `od-nowa` | Od nowa | `/clear` i `/new` na 100 poleceń (licznik Jaszczurki) | 0,5 | 3 | Jaszczurka |
| `pora` | Pora startu | odległość mediany godziny pierwszego polecenia dnia od 9:00, w godzinach (licznik Skowronka; liczona po kole doby, najwyżej 12) | 1,5 | 4 | Skowronek, Sowa |
| `polecenia` | Polecenia dziennie | średnio poleceń dziennie (`polecenia_dziennie.srednio`) | 30 | 300 | nikt |
| `slowo` | Słowo roku | wystąpienia najczęstszego zwrotu (`powiedzonka.zwroty[0]`) na 100 poleceń | 3 | 10 | Owczarek |

Znak atrybutu to plik `karty/znaki/atrybuty/<plik>.svg`; karta końcowa wstawia go w kod strony razem z `<defs>` i gradientami, zachowuje kolory z pliku (plik jednokolorowy z `fill="currentColor"` dostaje kolor akcentu), a `id` i odwołania `url(#...)` poprzedza przedrostkiem `atr-<plik>-`. Wielkość ok. 0,36 znaku zwierzęcia, w prawym dolnym rogu sylwetki zwierzęcia (nachodzi o 1/3 swojej wielkości), pod spodem pikselowy cień (kopia kształtu przesunięta o jedną kratkę znaku atrybutu w prawo i w dół, bez rozmycia), wejście po ostatniej statystyce (ok. 6 s).

### Karta Porównanie z innymi (wersja 1.5, 19.12.2026)

`DANE.porownanie` powstaje tylko po zgodzie użytkownika (D-2026-12-18-05): `bin/porownaj.py --zgoda` wysyła samą liczbę tokenów, rok i losowy numer instalacji, a `bin/zloz_karty.py --porownanie porownanie.json` dokłada pole. Bez tej opcji pola nie ma, karta `porownanie.html` jest pusta, a karta końcowa nie ma wiersza Ranking.

```js
porownanie: {
  tryb: "procent",          // "procent" od 100 uczestników (prog_uczestnikow w teksty.json), poniżej "miejsce"
  pokaz: true,              // false przy słabym wyniku: tryb procent i top_procent powyżej 50 (MAKS_TOP_POKAZ)
  uczestnicy: 121, miejsce: 6,
  procent_wyzej: 95,        // jaki odsetek uczestników ma mniej tokenów (w dół do 0,1)
  top_procent: 5,           // miejsce / uczestnicy w %, w górę (poniżej 1% do 0,1)
  tokeny: 258285561967,     // liczba, którą zgłoszono
  tekst: "top 5%",          // wartość wiersza Ranking karty końcowej („5. miejsce na 30” w trybie miejsce)
  naglowek: "Jak Ci poszło w porównaniu do innych?",
  wariant: { etykieta: "Jesteś w top 5% użytkowników.", tytul: "Brawo.", tresc: "Ty masz medal, inni mają życie.",
             tekst: "...", status: "zatwierdzony" }
}
```

- Pokazywanie: `pokaz: false` (słaby wynik, np. „top 78%”) znaczy, że karta Porównanie nic nie pokazuje (jak bez danych), a karta końcowa nie ma wiersza Ranking. Tryb miejsce ma zawsze `pokaz: true`.
- Karta: nagłówek nad panelem, w panelu wielka liczba „top 5%” (tryb procent) albo „5.” z podpisem „miejsce” (tryb miejsce), tekst `wariant` w trzech blokach. Bez kapsuły i bez liczb na dole (jak karta Polecenia dziennie). `?probka` pokazuje dane przykładowe tylko wtedy, gdy porównania do pokazania nie ma.
- Teksty: `dane/teksty.json`, sekcja `porownanie` (tekst przed pytaniem o zgodę, nagłówek, tekst procent i tekst miejsca). Tekst procent zatwierdził autor 18.12.2026. Tekst miejsca („Jesteś na {MIEJSCE}. miejscu wśród {UCZESTNICY}. Brawo. No i patrz od razu dostajesz medal!”) zatwierdził autor 20.12.2026.

## Zasady dla kart

- Wzór serii: `base.css`, `base.js`, `fonts.css` w tym katalogu (kopie zatwierdzonego wzoru z 19.12.2026, decyzja D-2026-12-19-03). Nie zmieniamy ich pod jedną kartę: styl karty jest w jej własnym pliku.
- Format 1080 × 1920, czcionki Bricolage Grotesque 700 (nagłówki, liczby, litery zbite o -0,012em) i Figtree (tekst).
- Na karcie są tylko teksty z `DANE.teksty` i dane potrzebne do zrozumienia liczby (decyzja D-2026-12-19-53). Karta nie dopisuje własnych żartów (naklejek, dopisków, przekreśleń, stopek z puentą) ani uwag w rodzaju „liczony szacunkowo”. Wtręty z wzoru serii wracają tylko z tekstami zaakceptowanymi przez autora. Stopka: `DANE.uzytkownik`.
- Teksty z `DANE.teksty` pochodzą z `dane/teksty.json` (tokeny, Seria i Okładka: zatwierdzone przez autora 18.12.2026; udział agentów: zatwierdzone 19.12.2026, D-2026-12-19-54; Rodzaj pracy i Typ: zatwierdzone 18.12.2026, przeniesione dosłownie z trzema zmianami: bez nawiasów «», rozkład na etykietę, tytuł i treść, „Ty” wielką literą). Karta pokazuje je dosłownie, bez skracania i poprawiania.
- Mniej tekstu: żadnych ścian tekstu. Liczba nie łamie się w linii (twarda spacja między liczbą a słowem obok, np. „258 miliardów”, „tylko 25%”).
