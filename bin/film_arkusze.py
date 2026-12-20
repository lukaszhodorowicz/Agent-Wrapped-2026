"""Arkusze klatek filmu dla bin/film.py: siatka co 1 s i wiersze przejść co 0,1 s."""
from pathlib import Path

SZ, WYS = 1080, 1920


CZCIONKI = ("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
            "/System/Library/Fonts/Supplemental/Arial.ttf",
            "/System/Library/Fonts/Helvetica.ttc",
            "/Library/Fonts/Arial.ttf")


def czcionka(rozmiar):
    """Pierwsza znaleziona czcionka z listy (Linux, Mac); brak = wbudowana Pillow."""
    from PIL import ImageFont
    for sc in CZCIONKI:
        if Path(sc).exists():
            return ImageFont.truetype(sc, rozmiar)
    try:
        return ImageFont.load_default(size=rozmiar)  # Pillow >= 10.1
    except TypeError:
        return ImageFont.load_default()


def arkusz_siatka(komorki, wyj, szer=180, kolumny=12, tytul=None):
    """komorki: [(plik, podpis)]."""
    from PIL import Image, ImageDraw
    n = len(komorki)
    kol = min(kolumny, n)
    wier = -(-n // kol)
    wys = round(szer * WYS / SZ)
    f = czcionka(max(14, szer // 9))
    od, pod = 8, max(14, szer // 9) + 10
    gora = (pod + od) if tytul else 0
    obraz = Image.new("RGB", (kol * (szer + od) + od, gora + wier * (wys + pod + od) + od), (28, 28, 32))
    d = ImageDraw.Draw(obraz)
    if tytul:
        d.text((od, od), tytul, fill=(255, 255, 255), font=f)
    for i, (plik, podpis) in enumerate(komorki):
        x = od + (i % kol) * (szer + od)
        y = gora + od + (i // kol) * (wys + pod + od)
        obraz.paste(Image.open(plik).convert("RGB").resize((szer, wys), Image.LANCZOS), (x, y))
        d.text((x + 4, y + wys + 3), podpis, fill=(255, 255, 255), font=f)
    obraz.save(wyj)


def arkusz_przejsc(wiersze, wyj, szer=150):
    """wiersze: [(tytul, [(plik, podpis)])] — jeden wiersz na przejście."""
    from PIL import Image, ImageDraw
    wys = round(szer * WYS / SZ)
    f = czcionka(17)
    od, pod, tyt = 6, 26, 30
    kol = max(len(k) for _, k in wiersze)
    W = kol * (szer + od) + od
    H = sum(tyt + wys + pod + od for _ in wiersze) + od
    obraz = Image.new("RGB", (W, H), (28, 28, 32))
    d = ImageDraw.Draw(obraz)
    y = od
    for tytul, kom in wiersze:
        d.text((od, y + 5), tytul, fill=(255, 255, 255), font=f)
        y += tyt
        for i, (plik, podpis) in enumerate(kom):
            x = od + i * (szer + od)
            obraz.paste(Image.open(plik).convert("RGB").resize((szer, wys), Image.LANCZOS), (x, y))
            d.text((x + 3, y + wys + 3), podpis, fill=(220, 220, 220), font=f)
        y += wys + pod + od
    obraz.save(wyj)
