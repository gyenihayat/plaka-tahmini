#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Ana sayfadaki "Haritadan il seç" bileşeninin harita verisini üretir: assets/harita-veri.js (81 il sınırı + 7 coğrafi bölge).

  python3 harita_uret.py [--kaynak geoBoundaries-TUR-ADM1_simplified.geojson] [--kuru]

Kaynak : geoBoundaries gbOpen TUR ADM1 (81 il; veri OpenStreetMap'ten, ODbL). --kaynak verilmezse aşağıdaki sabit adresten
         .harita_kaynak/ altına indirilir; dosyanın SHA-256 özeti her durumda doğrulanır (başka sürüm sessizce kullanılmaz).
Lisans : © OpenStreetMap katkıda bulunanlar, Open Database License (ODbL) — https://www.openstreetmap.org/copyright ; geoBoundaries — https://www.geoboundaries.org
         Atıf haritanın altında gösterilir (assets/harita.js). Üretilen assets/harita-veri.js bu verinin türevidir ve ODbL ile paylaşılır.
Geometri: Lambert konformal konik izdüşüm (standart paraleller 37° ve 41°, orta meridyen 35,5°), genişliği 2000 birim olan tam sayı ızgarasına oturtulur.
         Sadeleştirme KOMŞULUĞU korur: sınırlar, üç sınırın buluştuğu düğümler arasındaki ortak yaylara bölünür ve her yay bir kez sadeleştirilir
         (Douglas–Peucker); iki komşu il aynı yayı kullandığından aralarında boşluk ya da bindirme oluşmaz. Çok küçük adalar atılır.
Bölgeler: il–bölge eşleştirmesi il MERKEZİNİN bulunduğu coğrafi bölgeye göredir (1941 Birinci Coğrafya Kongresi'nin 7 bölgesi; gerçek bölge sınırları il
         sınırlarıyla çakışmaz). Haritadaki bölge, o bölgenin illerinin birleşimidir.
Bu betik haftalık veri güncellemesinin (tablo_ekle.py / generate_il_pages.py) parçası DEĞİLDİR: il sınırları değişmedikçe yeniden çalıştırılmaz; çıktısı depoya işlenir.
İl adları ve adresleri (slug) burada yer almaz: bileşen onları ana sayfadaki <datalist id="il-liste"> öğesinden okur (tek kaynak: generate_il_pages.py).
"""
import argparse, hashlib, json, math, os, sys, urllib.request
from collections import defaultdict

KOK = os.path.dirname(os.path.abspath(__file__))
KAYNAK_URL = ("https://www.geoboundaries.org/data/snapshots/1c423398df24ddf6e730b116567d2181c9782778d0459c3f3b76ca2f9f12b6bc/"
              "gbOpen/TUR/ADM1/geoBoundaries-TUR-ADM1_simplified.geojson")
KAYNAK_SHA256 = "9f48c490627e0da2c310a610f1a276746f6bb1940b75190c377e936ebe7d6c0b"
CIKTI = os.path.join(KOK, "assets", "harita-veri.js")

GENISLIK = 2000          # viewBox genişliği (birim); koordinatlar tam sayıdır
KENAR = 8                # haritanın çevresindeki boşluk (birim)
TOLERANS = 1.6           # Douglas–Peucker sapma sınırı (birim): telefonda en yakın bölge görünümünde ~1 px
EN_KUCUK_ADA = 40        # bu alandan (birim²; ~27 km²) küçük adalar çizilmez

# (kimlik, ad, kısa ad, gruplar): grup = aynı haritada gösterilen iller (plaka kodu). Karadeniz ince uzun olduğundan dar ekranda iki harita hâlinde alt alta gösterilir
# (batı ve doğu yarısı; bunlar coğrafi "bölüm" değildir, yalnızca görüntüleme içindir). Geniş ekranda gruplar tek haritada birleşir.
BOLGELER = [
    ("marmara", "Marmara", "Marmara", [[34, 22, 39, 59, 17, 10, 16, 11, 41, 54, 77]]),
    ("ege", "Ege", "Ege", [[35, 45, 9, 20, 48, 64, 43, 3]]),
    ("akdeniz", "Akdeniz", "Akdeniz", [[7, 32, 15, 33, 1, 80, 31, 46]]),
    ("ic-anadolu", "İç Anadolu", "İç Anadolu", [[6, 42, 38, 26, 58, 66, 71, 40, 50, 51, 68, 70, 18]]),
    ("karadeniz", "Karadeniz", "Karadeniz", [[14, 81, 67, 74, 78, 37, 57, 19], [5, 60, 55, 52, 28, 61, 29, 69, 53, 8]]),
    ("dogu-anadolu", "Doğu Anadolu", "Doğu Anadolu", [[25, 24, 36, 75, 76, 4, 65, 30, 49, 13, 12, 62, 23, 44]]),
    ("guneydogu-anadolu", "Güneydoğu Anadolu", "Güneydoğu", [[27, 79, 63, 2, 21, 47, 72, 56, 73]]),
]

# --- izdüşüm: Lambert konformal konik (küresel) ------------------------------------------------------------------------------
_F1, _F2, _F0, _L0 = (math.radians(x) for x in (37.0, 41.0, 39.0, 35.5))
_N = math.log(math.cos(_F1) / math.cos(_F2)) / math.log(math.tan(math.pi / 4 + _F2 / 2) / math.tan(math.pi / 4 + _F1 / 2))
_F = math.cos(_F1) * math.tan(math.pi / 4 + _F1 / 2) ** _N / _N
_R0 = _F / math.tan(math.pi / 4 + _F0 / 2) ** _N
def izdusum(boylam, enlem):
    r = _F / math.tan(math.pi / 4 + math.radians(enlem) / 2) ** _N; t = _N * (math.radians(boylam) - _L0)
    return r * math.sin(t), -(_R0 - r * math.cos(t))          # y aşağı doğru artar (SVG)

# --- geometri yardımcıları -----------------------------------------------------------------------------------------------
def alan(h): return abs(sum(h[i][0] * h[(i + 1) % len(h)][1] - h[(i + 1) % len(h)][0] * h[i][1] for i in range(len(h)))) / 2
def _uzaklik(p, a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]; L = dx * dx + dy * dy
    t = 0 if L == 0 else max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / L))
    return math.hypot(p[0] - a[0] - t * dx, p[1] - a[1] - t * dy)
def dp(n, tol):
    """Douglas–Peucker: açık çizgi (uçlar korunur)."""
    if len(n) < 3: return list(n)
    kal = [False] * len(n); kal[0] = kal[-1] = True; yigin = [(0, len(n) - 1)]
    while yigin:
        a, b = yigin.pop(); en, ei = 0.0, -1
        for i in range(a + 1, b):
            d = _uzaklik(n[i], n[a], n[b])
            if d > en: en, ei = d, i
        if en > tol: kal[ei] = True; yigin += [(a, ei), (ei, b)]
    return [p for p, k in zip(n, kal) if k]
def temizle(h):
    """Art arda yinelenen noktaları ve ileri-geri dikenleri (A,B,A) atar; kapalı halka (son nokta ilkini yinelemez)."""
    degisti = True
    while degisti and len(h) >= 3:
        degisti = False; y = []
        for p in h:
            if y and y[-1] == p: degisti = True; continue
            if len(y) >= 2 and y[-2] == p: y.pop(); degisti = True; continue
            y.append(p)
        while len(y) >= 2 and y[0] == y[-1]: y.pop(); degisti = True
        while len(y) >= 3 and y[-2] == y[0]: y.pop(); degisti = True
        while len(y) >= 3 and y[1] == y[-1]: y.pop(0); degisti = True
        h = y
    return h
def icinde(p, halkalar):
    x, y = p; ic = False
    for h in halkalar:
        for i in range(len(h)):
            (ax, ay), (bx, by) = h[i], h[(i + 1) % len(h)]
            if (ay > y) != (by > y) and x < ax + (y - ay) * (bx - ax) / (by - ay): ic = not ic
    return ic
def en_ic_nokta(halkalar, kenarlar, adim=36):
    """Sınıra en uzak iç nokta (etiket ve dokunma noktası) ve o noktadaki iç daire çapı. halkalar: içeride sayılacak alan; kenarlar: uzaklığı ölçülecek sınır parçaları."""
    xs = [p[0] for h in halkalar for p in h]; ys = [p[1] for h in halkalar for p in h]
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys); en = (0.0, None)
    for _ in range(3):                                           # kaba ızgara, sonra en iyi noktanın çevresinde iki kez inceltme
        dx, dy = (x1 - x0) / adim, (y1 - y0) / adim
        for i in range(adim + 1):
            for j in range(adim + 1):
                p = (x0 + dx * i, y0 + dy * j)
                if not icinde(p, halkalar): continue
                d = min(_uzaklik(p, a, b) for a, b in kenarlar)
                if d > en[0]: en = (d, p)
        if en[1] is None: break
        x0, x1, y0, y1 = en[1][0] - dx, en[1][0] + dx, en[1][1] - dy, en[1][1] + dy; adim = 12
    return en[1], 2 * en[0]

def kaynak_oku(yol):
    if not yol:
        yol = os.path.join(KOK, ".harita_kaynak", os.path.basename(KAYNAK_URL))
        if not os.path.exists(yol):
            os.makedirs(os.path.dirname(yol), exist_ok=True); print("indiriliyor:", KAYNAK_URL)
            istek = urllib.request.Request(KAYNAK_URL, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(istek, timeout=120) as r, open(yol, "wb") as f: f.write(r.read())
    with open(yol, "rb") as f: ham = f.read()
    ozet = hashlib.sha256(ham).hexdigest()
    if ozet != KAYNAK_SHA256: sys.exit(f"HATA: {yol} beklenen kaynak dosyası değil (sha256 {ozet}); KAYNAK_URL / KAYNAK_SHA256 birlikte güncellenmeli")
    iller = {}
    for f in json.loads(ham.decode("utf-8"))["features"]:
        g = f["geometry"]; cok = g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]]
        kod = int(f["properties"]["shapeISO"].split("-")[1])        # ISO 3166-2 (TR-34) = plaka kodu
        iller[kod] = [h for p in cok for h in p[:1]]                # yalnızca dış halkalar (il sınırlarında delik beklenmez)
    if sorted(iller) != list(range(1, 82)): sys.exit("HATA: kaynakta 81 il (TR-01 … TR-81) bulunmalı")
    return iller

def uret(yol=None):
    ham = kaynak_oku(yol)
    kodlar = [k for b in BOLGELER for g in b[3] for k in g]
    assert sorted(kodlar) == list(range(1, 82)), "her il tam bir bölgede olmalı"
    # 1) izdüşüm + tam sayı ızgarası
    duz = {k: [[izdusum(*p[:2]) for p in h] for h in hs] for k, hs in ham.items()}
    xs = [p[0] for hs in duz.values() for h in hs for p in h]; ys = [p[1] for hs in duz.values() for h in hs for p in h]
    olcek = (GENISLIK - 2 * KENAR) / (max(xs) - min(xs)); x0, y0 = min(xs), min(ys)
    yukseklik = int(math.ceil((max(ys) - y0) * olcek)) + 2 * KENAR
    def izgara(p): return (int(round((p[0] - x0) * olcek)) + KENAR, int(round((p[1] - y0) * olcek)) + KENAR)
    halkalar = {k: [h for h in (temizle([izgara(p) for p in h[:-1]]) for h in hs) if len(h) >= 3] for k, hs in duz.items()}
    # 2) düğümler: üç ya da daha çok farklı komşu noktası olan köşeler (üç sınırın ya da sınır ile kıyının buluştuğu yer)
    komsu = defaultdict(set)
    for hs in halkalar.values():
        for h in hs:
            for i, p in enumerate(h): q = h[(i + 1) % len(h)]; komsu[p].add(q); komsu[q].add(p)
    dugum = {p for p, s in komsu.items() if len(s) >= 3}
    # 3) yaylar: düğümden düğüme; her yay tek bir kez (yönünden bağımsız) sadeleştirilir
    onbellek = {}
    def yay_sade(yay):
        anahtar = min(tuple(yay), tuple(reversed(yay)))
        if anahtar not in onbellek: onbellek[anahtar] = dp(list(anahtar), TOLERANS)
        s = onbellek[anahtar]
        return s if tuple(yay) == anahtar else s[::-1]
    sade = {}
    for k, hs in halkalar.items():
        yeni = []
        for h in hs:
            dn = [i for i, p in enumerate(h) if p in dugum]
            if not dn:                                              # ada: düğümsüz kapalı halka; en uzak iki noktadan ikiye bölünüp sadeleştirilir
                a = min(range(len(h)), key=lambda i: h[i]); h = h[a:] + h[:a]
                b = max(range(len(h)), key=lambda i: (h[i][0] - h[0][0]) ** 2 + (h[i][1] - h[0][1]) ** 2)
                y = dp(h[:b + 1], TOLERANS)[:-1] + dp(h[b:] + [h[0]], TOLERANS)[:-1]
            else:
                h = h[dn[0]:] + h[:dn[0]]; dn = [i - dn[0] for i in dn] + [len(h)]; hk = h + [h[0]]; y = []
                for a, b in zip(dn, dn[1:]): y += yay_sade(hk[a:b + 1])[:-1]
            y = temizle(y)
            if len(y) >= 3: yeni.append(y)
        yeni.sort(key=alan, reverse=True)
        sade[k] = [yeni[0]] + [h for h in yeni[1:] if alan(h) >= EN_KUCUK_ADA]
    # 4) il başına yol, etiket noktası, iç daire çapı, sınır kutusu
    def yol_d(hs):
        d = ""
        for h in hs:
            d += "M%d %d" % h[0] + "l" + " ".join("%d %d" % (h[i][0] - h[i - 1][0], h[i][1] - h[i - 1][1]) for i in range(1, len(h))) + "z"
        return d.replace(" -", "-")
    def kenarlar(hs): return [(h[i], h[(i + 1) % len(h)]) for h in hs for i in range(len(h))]
    il = {}
    for k in sorted(sade):
        hs = sade[k]; ana = hs[:1]; nokta, cap = en_ic_nokta(ana, kenarlar(ana))
        px = [p[0] for h in hs for p in h]; py = [p[1] for h in hs for p in h]
        il[k] = [yol_d(hs), int(round(nokta[0])), int(round(nokta[1])), int(cap), min(px), min(py), max(px), max(py)]
    # 5) bölge etiket noktası: bölgenin dış sınırına en uzak iç nokta (bölge içindeki il sınırları sayılmaz: iki ilde de geçen kenarlar)
    bolge = []
    for kimlik, ad, kisa, gruplar in BOLGELER:
        ks = [k for g in gruplar for k in g]; sayac = defaultdict(int); hepsi = []
        for k in ks:
            for a, b in kenarlar(sade[k][:1]): sayac[frozenset((a, b))] += 1; hepsi.append((a, b))
        dis = [(a, b) for a, b in hepsi if sayac[frozenset((a, b))] == 1]
        en = (0.0, None)
        for k in ks:                                                # her ilin içinde ara; en iyisini seç
            n, c = en_ic_nokta(sade[k][:1], dis, adim=18)
            if n and c > en[0]: en = (c, n)
        bolge.append([kimlik, ad, kisa, [int(round(en[1][0])), int(round(en[1][1]))], gruplar])
    veri = {"vb": [GENISLIK, yukseklik], "bolge": bolge, "il": {str(k): v for k, v in il.items()}}
    govde = json.dumps(veri, ensure_ascii=False, separators=(",", ":"))
    bas = ("// ÜRETİLMİŞ DOSYA (harita_uret.py): elle düzenlemeyin. Ana sayfadaki \"Haritadan il seç\" bileşeninin harita verisi; assets/harita.js yükler.\n"
           "// 81 il sınırı: © OpenStreetMap katkıda bulunanlar (Open Database License, https://www.openstreetmap.org/copyright), geoBoundaries gbOpen TUR ADM1\n"
           "// (https://www.geoboundaries.org) üzerinden; sadeleştirilmiş türev veri, ODbL ile paylaşılır. vb: viewBox [genişlik, yükseklik];\n"
           "// bolge: [kimlik, ad, kısa ad, [etiket x, y], il kodu grupları]; il: kod -> [yol, etiket x, y, iç daire çapı, kutu x0, y0, x1, y1] (tümü viewBox birimi).\n")
    return veri, bas + "window.PlakaHaritaVeri=" + govde + ";\n", {"dugum": len(dugum), "yay": len(onbellek), "kose_once": sum(len(h) for hs in halkalar.values() for h in hs),
                                                                 "kose_sonra": sum(len(h) for hs in sade.values() for h in hs), "halka": sum(len(hs) for hs in sade.values())}

if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--kaynak", help="geoBoundaries TUR ADM1 (simplified) GeoJSON dosyası; verilmezse sabit adresten indirilir")
    ap.add_argument("--kuru", action="store_true", help="dosya yazma; yalnızca özet göster")
    a = ap.parse_args()
    veri, metin, ozet = uret(a.kaynak)
    import gzip
    print(f"viewBox 0 0 {veri['vb'][0]} {veri['vb'][1]} · düğüm {ozet['dugum']} · yay {ozet['yay']} · köşe {ozet['kose_once']} → {ozet['kose_sonra']} · halka {ozet['halka']}")
    print(f"{len(metin.encode('utf-8'))} bayt (gzip {len(gzip.compress(metin.encode('utf-8'), 9))} bayt)")
    if a.kuru: sys.exit("kuru çalıştırma: dosya yazılmadı")
    with open(CIKTI, "w", encoding="utf-8") as f: f.write(metin)
    print("yazıldı:", os.path.relpath(CIKTI, KOK))
