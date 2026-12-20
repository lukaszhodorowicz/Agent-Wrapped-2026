"""Czytanie tekstów kart dla bin/film.py: kiedy tekst jest w pełni widoczny i ile karta ma trwać."""
import math
import re

SZ, WYS = 1080, 1920
PRZERWA_S = 0.3  # krótsza przerwa w widoczności nie zaczyna czytania od nowa

# indeksy pól wiersza z __probe
K_KEY, K_GRP, K_TXT, K_X0, K_Y0, K_X1, K_Y1, K_CX0, K_CY0, K_CX1, K_CY1, K_OP, K_BLUR, K_FRAC, K_COV, K_HID, K_EXCL, K_CLIP = range(18)


def czysty(w):
    return (w[K_OP] >= 0.98 and w[K_BLUR] <= 0.5 and w[K_FRAC] >= 0.98 and not w[K_COV] and not w[K_HID]
            and w[K_X0] >= -2 and w[K_Y0] >= -2 and w[K_X1] <= SZ + 2 and w[K_Y1] <= WYS + 2)


def jak_koniec(w, ref):
    if w is None or w[K_TXT] != ref[K_TXT] or w[K_CLIP] != ref[K_CLIP] or not czysty(w):
        return False
    for a, b in ((K_CX0, K_CX1), (K_CY0, K_CY1)):
        roz = ref[b] - ref[a]
        tol = 3 + 0.02 * roz
        if abs(w[a] - ref[a]) > tol or abs(w[b] - ref[b]) > tol:
            return False
    return (w[K_X1] - w[K_X0]) >= 0.9 * (ref[K_X1] - ref[K_X0])


def slowa(t):
    return sum(1 for s in t.split() if re.search(r"\w", s))


def czasy_tekstow(probki, fps, koniec_anim_ms):
    """Teksty końcowego kadru z chwilą pełnej widoczności oraz teksty, które znikają przed końcem."""
    F = min(len(probki) - 1, int(math.ceil(koniec_anim_ms / 1000 * fps)))
    klatki = [{w[K_KEY]: w for w in pr} for pr in probki[: F + 1]]
    ref = {k: w for k, w in klatki[F].items() if czysty(w) and not w[K_EXCL]}
    # chwila pełnej widoczności: od niej do końca animacji tekst stoi jak na końcowym kadrze;
    # krótkie przerwy (wstrząs karty, glitch) do PRZERWA_S nie przerywają czytania
    przerwa = int(round(PRZERWA_S * fps))
    wezly = {}
    for k, w in ref.items():
        f, ost = F, F
        while f >= 0:
            if jak_koniec(klatki[f].get(k), w):
                ost = f
            elif ost - f > przerwa:
                break
            f -= 1
        wezly[k] = ost / fps
    grupy = {}
    for w in probki[F]:
        if w[K_KEY] in ref:
            g = grupy.setdefault(w[K_GRP], {"teksty": [], "t": 0.0, "r": [1e9, 1e9, -1e9, -1e9]})
            g["teksty"].append(w[K_TXT])
            g["t"] = max(g["t"], wezly[w[K_KEY]])
            g["r"] = [min(g["r"][0], w[K_X0]), min(g["r"][1], w[K_Y0]), max(g["r"][2], w[K_X1]), max(g["r"][3], w[K_Y1])]
    gl = [{"tekst": " ".join(g["teksty"]), "t": g["t"], "r": g["r"]} for g in grupy.values()]
    gl.sort(key=lambda g: (g["r"][1], g["r"][0]))
    # cyfry bębnów (każda w osobnym bloku) sklejamy w jedno słowo: pojedyncze słowa w jednej linii, tuż obok siebie
    zmiana = True
    while zmiana:
        zmiana = False
        for p in gl:
            for g in gl:
                if p is g or " " in p["tekst"] or " " in g["tekst"]:
                    continue
                h = p["r"][3] - p["r"][1]
                if (abs(p["r"][1] - g["r"][1]) <= 4 and abs(p["r"][3] - g["r"][3]) <= 4
                        and -0.1 * h <= g["r"][0] - p["r"][2] <= 0.35 * h):
                    p["tekst"] += g["tekst"]
                    p["t"] = max(p["t"], g["t"])
                    p["r"][2] = g["r"][2]
                    gl.remove(g)
                    zmiana = True
                    break
            if zmiana:
                break
    # ten sam tekst w dwóch nałożonych warstwach liczymy raz
    def nakladka(a, b):
        w = max(0, min(a[2], b[2]) - max(a[0], b[0])) * max(0, min(a[3], b[3]) - max(a[1], b[1]))
        return w / max(1e-6, min((a[2] - a[0]) * (a[3] - a[1]), (b[2] - b[0]) * (b[3] - b[1])))
    wynik = []
    for g in gl:
        dup = next((h for h in wynik if h["tekst"] == g["tekst"] and nakladka(h["r"], g["r"]) > 0.5), None)
        if dup:
            dup["t"] = min(dup["t"], g["t"])
        else:
            wynik.append(g)
    # teksty, które pokazują się w trakcie i znikają przed końcem (np. podpisy ujęć kamery)
    znik = {}
    for f, kl in enumerate(klatki):
        for k, w in kl.items():
            if k in ref or w[K_EXCL]:
                continue
            g = znik.setdefault(w[K_GRP], {"teksty": {}, "kl": set()})
            if czysty(w):
                g["kl"].add(f)
                g["teksty"][k] = w[K_TXT]
    przejsciowe = []
    for gid, g in znik.items():
        if not g["kl"]:
            continue
        kl = sorted(g["kl"])
        best = run = 1
        for a, b in zip(kl, kl[1:]):
            run = run + 1 if b == a + 1 else 1
            best = max(best, run)
        przejsciowe.append({"tekst": " ".join(g["teksty"].values()), "od": kl[0] / fps, "widoczny_s": best / fps})
    przejsciowe.sort(key=lambda x: x["od"])
    return wynik, przejsciowe


def czas_karty(karta, meta, wynik, cz, fps):
    ka = meta["koniec_anim_ms"] / 1000
    for g in wynik:
        g["slowa"] = slowa(g["tekst"])
        g["potrzeba"] = round(g["t"] + cz["sekundy_na_slowo"] * g["slowa"] + cz["zapas"], 2)
    potrzeba = max([g["potrzeba"] for g in wynik] or [0.0])
    lo, hi = ka + cz["pelny_kadr_min"], ka + cz["pelny_kadr_max"]
    auto = min(max(potrzeba, lo), hi)
    czas = auto if karta.get("czas", "auto") == "auto" else float(karta["czas"])
    return {"koniec_anim": round(ka, 3), "potrzeba_czytania": round(potrzeba, 2), "czas": round(czas, 3),
            "klatki": int(round(czas * fps)), "brakuje_czytania": round(max(0.0, potrzeba - czas), 2)}
