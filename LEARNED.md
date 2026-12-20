# LEARNED

Lessons from mistakes caught in review. Newest first.

[LEARN] Próby porownaj.py: --zgoda tylko z --adres na lokalny serwer, nigdy na serwer autora
Mistake: recenzent sprawdzał porownaj.py z --zgoda bez --adres; stała ADRES_SERWERA wskazuje prawdziwy serwer, więc sztuczne zgłoszenie (dane przykładowej @ani) trafiło do bazy i było jedynym uczestnikiem roku 2026.
Correction: każde zlecenie, które dotyka porownaj.py, ma zakaz --zgoda bez --na-sucho; próby wysyłki tylko z --adres http://127.0.0.1:<port> i lokalnym serwer/porownanie.py.
Pilnuje: zakaz w treści zlecenia (koder i krytyk)
Wpadka: krytyk wysłał zgłoszenie na produkcję, 2026-12-20

[LEARN] Pliki użytkownika: skrypt kasuje w folderze wyjścia tylko pliki z własnej listy poprzedniego zapisu, nigdy po wzorcu nazwy
Mistake: eksport.py przed startem kasował w `<wyjście>/karty/` każdy plik `NN-nazwa.png|mp4`, także cudzy (np. `01-wakacje.png`), i robił to przed renderem, więc nieudany eksport zostawiał użytkownika bez starego filmu.
Correction: nowy eksport powstaje w katalogu tymczasowym; po sukcesie usuwasz tylko pliki wypisane w `.ai-wrapped-pliki.json` poprzedniego eksportu i przenosisz nowe; przy błędzie stary eksport zostaje nietknięty.
Pilnuje: test (kryteria a-c zlecenia 20261220-0131: obce pliki w folderze wyjścia przeżywają eksport, nieudany eksport nie kasuje poprzedniego)
Wpadka: krytyk BLOKUJE, 2026-12-20
