# Serwer porównania AI Wrapped

Serwer do karty „Porównanie z innymi” (decyzja D-2026-12-18-05). Przyjmuje od użytkownika, który się zgodził, samą liczbę tokenów za rok i odsyła jego miejsce w rankingu. Jeden plik, `porownanie.py`, sama biblioteka standardowa Pythona (3.8+), baza SQLite.

Serwer autora skilla działa pod adresem https://lukaszhodorowicz.pl/ai-wrapped/zglos (z niego korzysta bin/porownaj.py). Niżej: co serwer przyjmuje i jak uruchomić własny.

## Co serwer przyjmuje i co zapisuje

Tylko `POST /zglos` z JSON-em o dokładnie trzech polach:

```json
{"instalacja": "263de7cc8b77f332d38eb1f64e79ab98", "rok": 2026, "tokeny": 258285561967}
```

- `instalacja`: 32 znaki 0-9a-f, losowy numer tworzony przez `bin/porownaj.py` na komputerze użytkownika (`~/.config/rok-z-agentem/instalacja`). Ponowne zgłoszenie z tym samym numerem nadpisuje wiersz, nie dodaje nowego uczestnika.
- `rok`: od 2024 do bieżącego roku + 1.
- `tokeny`: liczba całkowita od 1 do 10^14.

Inne pole, inny typ albo inna wartość kończy się kodem 400. W bazie jest jedna tabela `zgloszenia (instalacja, rok, tokeny)`, bez czasu i bez adresu IP. Serwer nie pisze logów zapytań. Limit zapytań na IP (domyślnie 20 na godzinę) żyje tylko w pamięci procesu i znika przy restarcie.

Odpowiedź:

```json
{"uczestnicy": 121, "miejsce": 6, "procent_wyzej": 95, "top_procent": 5}
```

| Pole | Znaczenie |
| --- | --- |
| `uczestnicy` | ile instalacji zgłosiło liczbę za ten rok (razem z pytającą) |
| `miejsce` | 1 + liczba instalacji z większą liczbą tokenów (remis = to samo miejsce) |
| `procent_wyzej` | jaki odsetek uczestników ma mniej tokenów, ucięty w dół do 0,1 |
| `top_procent` | miejsce / uczestnicy w procentach, w górę: od 1% do całości, poniżej 1% do 0,1 |

Zaokrąglenia nigdy nie zawyżają wyniku na korzyść zgłaszającego. Kartę w trybie procent (`top 5%`) robi `zloz_karty.py` od 100 uczestników; przy mniejszej liczbie karta pokazuje miejsce.

Kody: 200 wynik, 400 złe dane, 404 inna ścieżka, 405 inna metoda, 411 brak długości, 413 treść ponad 1 KB, 415 nie JSON, 429 limit zapytań (z nagłówkiem `Retry-After`). Błąd ma postać `{"blad": "opis"}`.

## Uruchomienie na próbę

```bash
python3 porownanie.py --host 127.0.0.1 --port 0 --baza /tmp/porownanie-test.db --limit 1000
# wypisze: Porównanie słucha na 127.0.0.1:<port> ...
curl -s -H 'Content-Type: application/json' \
  -d '{"instalacja":"00000000000000000000000000000001","rok":2026,"tokeny":5000000}' \
  http://127.0.0.1:<port>/zglos
```

Opcje: `--host` (domyślnie 127.0.0.1), `--port` (domyślnie 8913, 0 = wolny), `--baza` (wymagana), `--limit` i `--okno` (limit zgłoszeń na IP w oknie sekund), `--za-proxy` (IP do limitu z `X-Forwarded-For`, tylko dla połączeń z 127.0.0.1 / ::1).

Testy funkcji: `python3 -m doctest porownanie.py`.

## Wdrożenie: systemd

Serwer słucha tylko na 127.0.0.1, HTTPS daje odwrotne proxy (niżej Caddy).

```bash
sudo install -d -o root -g root /opt/porownanie
sudo install -m 0644 porownanie.py /opt/porownanie/porownanie.py
sudo tee /etc/systemd/system/porownanie.service >/dev/null <<'EOF'
[Unit]
Description=AI Wrapped: serwer porownania (sama liczba tokenow)
After=network.target

[Service]
ExecStart=/usr/bin/python3 /opt/porownanie/porownanie.py --host 127.0.0.1 --port 8913 --baza /var/lib/porownanie/porownanie.db --za-proxy
DynamicUser=yes
StateDirectory=porownanie
Restart=on-failure
NoNewPrivileges=yes
ProtectSystem=strict
ProtectHome=yes
PrivateTmp=yes
PrivateDevices=yes
RestrictAddressFamilies=AF_INET AF_INET6
MemoryMax=128M

[Install]
WantedBy=multi-user.target
EOF
sudo systemctl daemon-reload
sudo systemctl enable --now porownanie
systemctl status porownanie --no-pager
```

Caddy (`/etc/caddy/Caddyfile`), domena do wybrania:

```
porownanie.example.pl {
    reverse_proxy 127.0.0.1:8913
}
```

Caddy sam dopisuje `X-Forwarded-For`, a `--za-proxy` liczy limit od prawdziwego adresu klienta. Logów dostępu Caddy nie włączaj dla tej domeny (bez dyrektywy `log`), żeby IP nie zostawały na dysku.

## Wdrożenie: Docker

```dockerfile
FROM python:3.12-slim
COPY porownanie.py /app/porownanie.py
RUN mkdir /dane && chown 65534:65534 /dane
USER 65534:65534
VOLUME /dane
EXPOSE 8913
CMD ["python3", "/app/porownanie.py", "--host", "0.0.0.0", "--port", "8913", "--baza", "/dane/porownanie.db", "--za-proxy"]
```

```bash
docker build -t porownanie .
docker volume create porownanie-dane
docker run -d --name porownanie --restart unless-stopped \
  -p 127.0.0.1:8913:8913 -v porownanie-dane:/dane --log-driver none porownanie
```

Przy Dockerze połączenia z proxy przychodzą z adresu mostka, nie z 127.0.0.1, więc `--za-proxy` nie zadziała i limit policzy się dla adresu proxy. Na VPS prostszy jest wariant systemd.

## Po wdrożeniu

1. Wpisz adres w `bin/porownaj.py` (stała `ADRES_SERWERA`, np. `"https://porownanie.example.pl"`) albo ustaw zmienną `ROK_Z_AGENTEM_SERWER`.
2. Sprawdź na sucho: `python3 bin/porownaj.py --dane dane.json --na-sucho` (pokazuje dokładną treść, nic nie wysyła).
3. Zgłoś: `python3 bin/porownaj.py --dane dane.json --zgoda`, potem `python3 bin/zloz_karty.py ... --porownanie porownanie.json`.

## Obsługa

- Kopia bazy: `sqlite3 /var/lib/porownanie/porownanie.db ".backup $HOME/porownanie-$(date +%F).db"`.
- Usunięcie zgłoszenia na prośbę użytkownika (poda numer z `~/.config/rok-z-agentem/instalacja`): `sqlite3 /var/lib/porownanie/porownanie.db "DELETE FROM zgloszenia WHERE instalacja = '<numer>'"`.
- Ograniczenie: serwer nie sprawdza, czy liczba jest prawdziwa. Ktoś może zgłosić zmyśloną liczbę albo wiele numerów instalacji; limit na IP to utrudnia, ale nie wyklucza. Ranking jest zabawą, nie pomiarem.
