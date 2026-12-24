"""Ana sayfadaki "Haritadan il seç" bölümü: Türkiye haritası -> 7 coğrafi bölge -> il -> mevcut /il/<slug> sayfası (assets/harita.js + harita_uret.py'nin ürettiği assets/harita-veri.js).
Denetlenenler: il–bölge eşleştirmesi ve geometri, 81 ilin doğru adrese gitmesi, dar ekranda taşma olmaması ve küçük illerin dokunulabilirliği, Türkiye haritasına dönüş,
mevcut il araması/hesaplayıcının etkilenmemesi, statik HTML'in (SEO) ve sitemap'in değişmemesi, dosya boyutu. Tarayıcı testleri Chrome headless ister (yoksa atlanır)."""
import glob, gzip, html, json, math, os, re, shutil, subprocess, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _util as u
from test_ana_sayfa_regresyon import CHROME, CHROME_TEMEL
ANA = u.oku(os.path.join(u.ROOT, "index.html"))
VERI_YOLU = os.path.join(u.ROOT, "assets", "harita-veri.js"); VERI_METNI = u.oku(VERI_YOLU)
VERI = json.loads(re.search(r"window\.PlakaHaritaVeri=(\{.*\});\s*$", VERI_METNI, re.S)[1])
BOLGE_RE = r"<!--ANA:HARITA-->\n(.*?)\n<!--/ANA:HARITA-->\n"
IL = {int(k): (ad, sl) for ad, k, sl in re.findall(r'<option value="[^"]*" data-ad="([^"]+)" data-kod="(\d+)" data-slug="([^"]+)">', ANA)}        # kod -> (ad, slug): bileşenin okuduğu kaynak
# Bağımsız beklenen eşleştirme (il merkezinin bulunduğu coğrafi bölge; kaynak: Türkçe Vikipedi bölge maddelerindeki il listeleri, Aralık 2026)
BEKLENEN = {
    "Marmara": "İstanbul Edirne Kırklareli Tekirdağ Çanakkale Balıkesir Bursa Bilecik Kocaeli Sakarya Yalova",
    "Ege": "İzmir Manisa Aydın Denizli Muğla Uşak Kütahya Afyonkarahisar",
    "Akdeniz": "Antalya Isparta Burdur Mersin Adana Osmaniye Hatay Kahramanmaraş",
    "İç Anadolu": "Ankara Konya Kayseri Eskişehir Sivas Yozgat Kırıkkale Kırşehir Nevşehir Niğde Aksaray Karaman Çankırı",
    "Karadeniz": "Bolu Düzce Zonguldak Bartın Karabük Kastamonu Sinop Çorum Amasya Tokat Samsun Ordu Giresun Trabzon Gümüşhane Bayburt Rize Artvin",
    "Doğu Anadolu": "Erzurum Erzincan Kars Ardahan Iğdır Ağrı Van Hakkari Muş Bitlis Bingöl Tunceli Elazığ Malatya",
    "Güneydoğu Anadolu": "Gaziantep Kilis Şanlıurfa Adıyaman Diyarbakır Mardin Batman Siirt Şırnak",
}
GENISLIK = [320, 375, 390, 768, 1280]; ETKILESIM = [375, 1280]
def halkalar(d):
    """Yol verisini (M x y l dx dy … z) köşe listelerine çevirir."""
    cikti = []
    for parca in re.findall(r"M([^Mz]*)z", d):
        bas, _, gerisi = parca.partition("l"); x, y = (int(v) for v in re.findall(r"-?\d+", bas)); h = [(x, y)]; s = [int(v) for v in re.findall(r"-?\d+", gerisi)]
        for i in range(0, len(s), 2): x += s[i]; y += s[i + 1]; h.append((x, y))
        cikti.append(h)
    return cikti
def alan(h): return abs(sum(h[i][0] * h[(i + 1) % len(h)][1] - h[(i + 1) % len(h)][0] * h[i][1] for i in range(len(h)))) / 2
HALKA = {int(k): halkalar(v[0]) for k, v in VERI["il"].items()}
KOSE = {k: {p for h in hs for p in h} for k, hs in HALKA.items()}
def kod(ad): return next(k for k, (a, _) in IL.items() if a == ad)

class Veri(unittest.TestCase):
    def test_81_il_tam_bir_bolgede_ve_eslestirme_dogru(self):
        self.assertEqual(len(IL), 81); self.assertEqual([b[1] for b in VERI["bolge"]], list(BEKLENEN))
        hepsi = [k for b in VERI["bolge"] for g in b[4] for k in g]; self.assertEqual(sorted(hepsi), list(range(1, 82)))          # her il tam bir kez
        for b in VERI["bolge"]:
            self.assertEqual(sorted(IL[k][0] for g in b[4] for k in g), sorted(BEKLENEN[b[1]].split()), b[1])
        self.assertEqual([sum(len(g) for g in b[4]) for b in VERI["bolge"]], [11, 8, 8, 13, 18, 14, 9])
        self.assertEqual([len(b[4]) for b in VERI["bolge"]], [1, 1, 1, 1, 2, 1, 1])                                                # yalnızca Karadeniz dar ekranda iki haritaya bölünür
        bati = {IL[k][0] for k in VERI["bolge"][4][4][0]}; self.assertEqual(bati, set("Bolu Düzce Zonguldak Bartın Karabük Kastamonu Sinop Çorum".split()))

    def test_il_geometrisi_gecerli_ve_gorunum_kutusunda(self):
        W, H = VERI["vb"]; self.assertEqual(W, 2000); self.assertTrue(700 < H < 1000, H)
        self.assertEqual(sorted(int(k) for k in VERI["il"]), list(range(1, 82)))
        for k, (d, lx, ly, cap, x0, y0, x1, y1) in ((int(k), v) for k, v in VERI["il"].items()):
            self.assertRegex(d, r"^(?:M\d+ \d+l[-\d ]+z)+$", k); hs = HALKA[k]; self.assertTrue(all(len(h) >= 3 for h in hs), k)
            xs = [p[0] for h in hs for p in h]; ys = [p[1] for h in hs for p in h]
            self.assertEqual((min(xs), min(ys), max(xs), max(ys)), (x0, y0, x1, y1), k); self.assertTrue(0 <= x0 < x1 <= W and 0 <= y0 < y1 <= H, k)
            self.assertTrue(x0 < lx < x1 and y0 < ly < y1 and cap > 0, k)                                                         # etiket noktası ilin içinde
        for b in VERI["bolge"]:
            ks = [k for g in b[4] for k in g]; x, y = b[3]
            self.assertTrue(min(VERI["il"][str(k)][4] for k in ks) < x < max(VERI["il"][str(k)][6] for k in ks) and min(VERI["il"][str(k)][5] for k in ks) < y < max(VERI["il"][str(k)][7] for k in ks), b[1])

    def test_yuzolcumleri_ve_komsuluklar_gercekle_tutarli(self):
        # yüzölçümü (km², yaklaşık, göller dahil): harita alanlarının Konya'ya oranı gerçek oranla %5 içinde tutmalı (kaba/yanlış sınır verisini yakalar: Natural Earth'te Bilecik %27 fazlaydı)
        km2 = {"Konya": 40838, "Sivas": 28164, "Ankara": 25632, "İstanbul": 5461, "Bilecik": 4179, "Uşak": 5555, "Kilis": 1412, "Yalova": 798}
        a = {ad: sum(alan(h) for h in HALKA[kod(ad)]) for ad in km2}
        for ad in km2: self.assertAlmostEqual(a[ad] / a["Konya"] / (km2[ad] / km2["Konya"]), 1, delta=0.05, msg=ad)
        buyukluk = sorted(HALKA, key=lambda k: sum(alan(h) for h in HALKA[k])); self.assertEqual((IL[buyukluk[0]][0], IL[buyukluk[-1]][0]), ("Yalova", "Konya"))
        komsu = lambda x, y: len(KOSE[kod(x)] & KOSE[kod(y)]) >= 2                                                                 # ortak sınır: en az iki ortak köşe
        for x, y in (("Yalova", "Bursa"), ("Yalova", "Kocaeli"), ("Kilis", "Gaziantep"), ("İstanbul", "Kocaeli"), ("İstanbul", "Tekirdağ"), ("Düzce", "Bolu"), ("Osmaniye", "Adana"), ("Bartın", "Zonguldak"), ("Iğdır", "Kars")):
            self.assertTrue(komsu(x, y), (x, y))
        for x, y in (("Kilis", "Hatay"), ("Yalova", "İstanbul"), ("İstanbul", "Bursa"), ("Ankara", "Sivas"), ("İzmir", "Muğla")): self.assertFalse(komsu(x, y), (x, y))
        self.assertEqual(sorted(IL[k][0] for k in HALKA if k != kod("Kilis") and len(KOSE[k] & KOSE[kod("Kilis")]) >= 2), ["Gaziantep"])     # Kilis'in tek il komşusu

    def test_komsu_iller_ayni_siniri_paylasir_bosluk_yok(self):
        # her ilin halkalarındaki kenarların çoğu ya başka bir ilin kenarıyla birebir aynıdır ya da dış sınırdır (kıyı/ülke sınırı); iç kısımda eşleşmeyen kenar kalmamalı.
        # Denetim: iki ilin ortak köşeleri ardışık geliyorsa aradaki kenar iki ilde de bulunur (ters yönde).
        kenar = {}
        for k, hs in HALKA.items():
            for h in hs:
                for a, b in zip(h, h[1:] + h[:1]): kenar.setdefault(frozenset((a, b)), []).append(k)
        self.assertTrue(all(len(v) <= 2 for v in kenar.values()))                                                                   # bir kenar en çok iki ile aittir (bindirme yok)
        ortak = sum(1 for v in kenar.values() if len(v) == 2); self.assertGreater(ortak, 2000, ortak)
        # ortak köşesi olan her il çiftinin en az bir ortak KENARI da vardır (köşeler aynı ama kenarlar farklıysa sınır iki ilde ayrı sadeleşmiş, arada boşluk kalmış demektir)
        cift = {frozenset(v) for v in kenar.values() if len(v) == 2}
        for x in HALKA:
            for y in HALKA:
                if x < y and len(KOSE[x] & KOSE[y]) >= 3: self.assertIn(frozenset((x, y)), cift, (IL[x][0], IL[y][0]))

    def test_dosya_boyutu_butcesi(self):
        ham = VERI_METNI.encode("utf-8"); betik = u.oku(os.path.join(u.ROOT, "assets", "harita.js")).encode("utf-8")
        self.assertLess(len(ham), 45000, len(ham)); self.assertLess(len(gzip.compress(ham, 9)), 18000); self.assertLess(len(betik), 20000, len(betik)); self.assertLess(len(gzip.compress(betik, 9)), 7000)
        self.assertLess(len(re.search(BOLGE_RE, ANA, re.S)[1].encode("utf-8")), 1200)                                               # ana sayfaya eklenen: tek satırlık bölüm + kısa yükleyici

    def test_veri_dosyasi_atif_ve_lisans_notu_tasir(self):
        bas = VERI_METNI.split("window.PlakaHaritaVeri=")[0]
        for x in ("ÜRETİLMİŞ DOSYA (harita_uret.py)", "OpenStreetMap", "Open Database License", "https://www.openstreetmap.org/copyright", "geoBoundaries"): self.assertIn(x, bas)
        self.assertNotRegex(VERI_METNI, r"[İıĞğŞşÇçÖöÜü]*\b(?:istanbul|ankara)\b")                                                  # il adı/slug burada tutulmaz (tek kaynak: datalist)

    @unittest.skipUnless(os.path.exists(os.path.join(u.ROOT, ".harita_kaynak", "geoBoundaries-TUR-ADM1_simplified.geojson")), "harita kaynak dosyası yok (harita_uret.py indirir)")
    def test_uretim_betigi_depodaki_dosyayi_uretir(self):
        sys.path.insert(0, u.ROOT); import harita_uret
        _, metin, ozet = harita_uret.uret(); self.assertEqual(metin, VERI_METNI); self.assertLess(ozet["kose_sonra"], ozet["kose_once"] / 3)

class StatikHtmlVeSeo(unittest.TestCase):
    def test_bolum_arama_formunun_altinda_tek_ve_ureticinin_yazdigi_gibi(self):
        self.assertEqual(len(re.findall(BOLGE_RE, ANA, re.S)), 1); b = re.search(BOLGE_RE, ANA, re.S)[1]
        self.assertIn('      <p id="il-hata" class="hata" role="alert"></p>\n    </form>\n<!--ANA:HARITA-->\n', ANA); self.assertIn("<!--/ANA:HARITA-->\n  </section>\n\n  <section class=\"arac\" id=\"hesapla\"", ANA)
        self.assertTrue(b.startswith('<details class="harita" id="harita" hidden style="margin:14px 0 0"><summary style="')); self.assertIn(">Haritadan il seç</summary><div id=\"harita-ic\"", b)
        self.assertLess(ANA.index('id="il-ara"'), ANA.index("<!--ANA:HARITA-->")); self.assertLess(ANA.index("<!--ANA:HARITA-->"), ANA.index('id="hesapla"'))
        self.assertLess(ANA.index("<!--ANA:KARTLAR-->"), ANA.index("<!--ANA:HARITA-->")); self.assertLess(ANA.index('class="cta"'), ANA.index("<!--ANA:HARITA-->"))      # kartlar ve ana eylem haritanın üstünde kalır

    def test_statik_html_e_baglanti_baslik_ve_gorunen_metin_eklenmez(self):
        b = re.search(BOLGE_RE, ANA, re.S)[1]
        self.assertNotRegex(b, r"<a\b|href=|<h[1-6]\b|<img\b|<svg\b|<link\b"); self.assertEqual(b.count("<script"), 1); self.assertNotRegex(b, r"<script[^>]+src=")           # betik dosyası yalnızca bölüm açılınca eklenir
        gorunen = html.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"<script>.*?</script>", "", b, flags=re.S))).split(); self.assertEqual(" ".join(gorunen), "Haritadan il seç")
        kalan = re.sub(BOLGE_RE, "", ANA, flags=re.S); self.assertNotRegex(kalan, r"(?i)harita")                                    # özellik tümüyle işaretli bölgenin içinde: head, H1/H2, JSON-LD, bağlantılar ve betik sırası aynen
        self.assertEqual(len(re.findall(r'<a [^>]*href="/il/[a-z]+"', ANA)), 81 + 3); self.assertEqual(len(re.findall(r"<h1\b", ANA)), 1)                    # 81 il bağlantısı + 3 kart
        self.assertEqual(re.findall(r"<h2[^>]*>(.*?)</h2>", ANA), ["İlinizin plaka sırasını öğrenin", "Plakam ne zaman çıkar?", "Belirli bir tarihte hangi plakada?", "Tahminler nasıl hesaplanıyor?",
                                                                    "Son gözlemler ve veri kaynağı", "Tahminlerin sınırlamaları", "İllere Göre Güncel Plaka Serileri"])
        for x in ('id="il-ara"', 'list="il-liste"', '<nav class="iller-liste"', 'class="kart"', 'src="/assets/olcum.js"'): self.assertIn(x, ANA)

    def test_js_yokken_bolum_gizli_js_varken_ilk_boyamadan_once_gorunur(self):
        b = re.search(BOLGE_RE, ANA, re.S)[1]; self.assertRegex(b, r'<details class="harita" id="harita" hidden ')
        self.assertRegex(b, r'</details>\n<script>\(function\(\)\{var d=document\.getElementById\("harita"\)')                     # betik öğenin hemen ardında: ayrıştırma sırasında çalışır, düzen kayması olmaz
        self.assertIn("d.hidden=false;", b); self.assertIn('s.src="/assets/harita.js"', b); self.assertIn('addEventListener("toggle"', b)
        self.assertIn("[hidden]{display:none!important}", ANA)

    def test_bolum_ana_sayfa_parmak_izine_ve_sitemap_e_girmez_uretici_yeniden_yazar(self):
        d = u.kopya(ekstra=("sitemap.xml", "il"), il_dizini=False)
        try:
            yol = os.path.join(d, "index.html"); bos = re.sub(BOLGE_RE, "<!--ANA:HARITA-->\n\n<!--/ANA:HARITA-->\n", ANA, flags=re.S); self.assertNotEqual(bos, ANA)
            with open(yol, "w", encoding="utf-8") as f: f.write(bos)                                                               # bölümün içeriği silinmiş ana sayfa
            r = u.uret(d, "--bugun", u.sayfa_bilgisi(os.path.join(u.ROOT, "il", "konya.html"))); self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(u.oku(yol), ANA)                                                                                       # üretici bölümü aynen geri yazar; parmak izi (ANA:SURUM) değişmez
            self.assertEqual(u.oku(os.path.join(d, "sitemap.xml")), u.oku(os.path.join(u.ROOT, "sitemap.xml")))                   # sitemap bayt bayt aynı (lastmod oynamaz)
        finally: shutil.rmtree(d, ignore_errors=True)
        k = u.oku(os.path.join(u.ROOT, "generate_il_pages.py")); self.assertIn(r"<!--ANA:HARITA-->.*?<!--/ANA:HARITA-->\n", k)

    def test_il_sayfalari_istatistik_robots_etkilenmez(self):
        for p in sorted(glob.glob(os.path.join(u.ROOT, "il", "*.html"))) + [os.path.join(u.ROOT, "istatistik.html"), os.path.join(u.ROOT, "sitemap.xml"), os.path.join(u.ROOT, "robots.txt")]:
            self.assertNotRegex(u.oku(p), r"(?i)harita", p)

    def test_bilesen_il_listesi_tutmaz_ve_kutuphane_yuklemez(self):
        js = u.oku(os.path.join(u.ROOT, "assets", "harita.js"))
        self.assertIn('document.querySelectorAll("#il-liste option")', js); self.assertNotRegex(js, r"istanbul|konya|İstanbul|Konya")                         # ad ve slug sayfadaki datalist'ten
        self.assertEqual(re.findall(r'\.src = "([^"]+)"', js), ["/assets/harita-veri.js"]); self.assertNotRegex(js, r"https?://(?!www\.openstreetmap\.org/copyright|www\.geoboundaries\.org)")   # dış kaynak yok; yalnızca iki atıf bağlantısı
        self.assertNotRegex(js, r"fetch\(|XMLHttpRequest|localStorage|cookie|@keyframes|transition|animation")
        self.assertEqual(re.findall(r'PlakaOlcum\.olay\("([^"]+)"\)', js), ["ana-harita-ac"])

    @unittest.skipUnless(u.NODE, "node kurulu değil")
    def test_olcum_listesine_yalnizca_tek_sabit_olay_eklendi(self):
        r = json.loads(subprocess.run([u.NODE, "-e", r"""const m=require('fs').readFileSync(process.argv[1]+'/assets/olcum.js','utf8').match(/IZINLI = (\/.*\/);/)[1], re=eval(m);
console.log(JSON.stringify(process.argv.slice(2).map(a=>re.test(a))))""", u.ROOT, "ana-harita-ac", "ana-harita-ac/marmara", "ana-harita", "ana-harita-il", "ana-harita-il/istanbul", "harita-ac", "ana-harita-ac "],
                                      capture_output=True, text=True, check=True).stdout)
        self.assertEqual(r, [True, False, False, False, False, False, False])

def _calistir(mod, genislikler, etkilesim, engelle=()):
    from test_il_yerlesim import sunucu
    d = tempfile.mkdtemp(prefix="plaka_harita_", dir=u.ROOT)
    try:
        h = u.oku(os.path.join(u.ROOT, "tests", "ui", "harita.html")).replace("__GENISLIKLER__", json.dumps(genislikler)).replace("__ETKILESIM__", json.dumps(etkilesim)).replace("__MOD__", json.dumps(mod))
        with open(os.path.join(d, "h.html"), "w", encoding="utf-8") as f: f.write(h)
        srv, port = sunucu(engelle)
        try: r = subprocess.run([*CHROME_TEMEL, "--virtual-time-budget=240000", "--dump-dom", f"http://127.0.0.1:{port}/{os.path.basename(d)}/h.html"], capture_output=True, text=True, timeout=280)
        finally: srv.shutdown(); srv.server_close()
        m = re.search(r"SONUC (\[.*\])\s*</pre>", r.stdout, re.S); assert m, r.stderr[-400:] + r.stdout[-600:]
        return json.loads(html.unescape(m[1]))
    finally: shutil.rmtree(d, ignore_errors=True)

@unittest.skipUnless(CHROME, "Chrome yok")
class Tarayici(unittest.TestCase):
    @classmethod
    def setUpClass(cls): cls.sonuc = _calistir("tam", GENISLIK, ETKILESIM)

    def test_acilmadan_once_yalnizca_tek_satir_ve_ek_istek_yok(self):
        self.assertEqual([r["w"] for r in self.sonuc], GENISLIK)
        for r in self.sonuc:
            o = r["once"]; w = r["w"]; self.assertEqual((o["gizli"], o["acik"], o["icBos"], o["ozetMetin"]), (False, False, True, "Haritadan il seç"), w)
            self.assertEqual(o["kaynak"], [], w); self.assertNotIn("ana-harita-ac", o["olay"])                                     # harita betiği/verisi istenmedi, olay yok
            self.assertTrue(44 <= o["ozetYuk"] <= 52, (w, o["ozetYuk"])); self.assertTrue(8 <= o["ozetUst"] - o["formAlt"] <= 24, (w, o["ozetUst"] - o["formAlt"]))       # dokunulabilir tek satır, formun hemen altında
            self.assertLessEqual(o["sw"], r["cw"], w); self.assertTrue(o["ilBolumde"] and o["aramaVar"]); self.assertEqual((o["ilBag"], o["kart"]), (81, 3), w)

    def test_turkiye_gorunumu_7_bolge_tasma_yok(self):
        for r in self.sonuc:
            w = r["w"]; t = r["tr"]; self.assertTrue(r["hazir"] and t["acik"], w); self.assertEqual(t["baslik"], "Bir bölge seçin")
            self.assertEqual(sorted(t["kaynak"]), ["/assets/harita-veri.js", "/assets/harita.js"], w); self.assertEqual(t["olay"].count("ana-harita-ac"), 1, w)
            self.assertLessEqual(t["sw"], r["cw"], f"{w}px sayfa taşıyor"); self.assertLessEqual(t["svg"]["sag"], r["cw"] - 15.5, w); self.assertGreaterEqual(t["svg"]["sol"], 15.5, w)
            self.assertAlmostEqual(t["svg"]["gen"], min(w, 720) - 32, delta=1.5, msg=w); self.assertAlmostEqual(t["svg"]["yuk"] / t["svg"]["gen"], VERI["vb"][1] / VERI["vb"][0], delta=0.01, msg=w)      # harita içerik sütununun tamamını kullanır
            self.assertEqual([(b["i"], b["il"], b["baslik"]) for b in t["bolge"]], [(i, n, ad + " Bölgesi") for i, (ad, n) in enumerate(zip(BEKLENEN, [11, 8, 8, 13, 18, 14, 9]))], w)
            for b in t["bolge"]: self.assertGreaterEqual(min(b["gen"], b["yuk"]), 40, (w, b))                                       # en küçük bölge bile parmakla seçilir (320 px'te 40 px üstü)
            self.assertEqual([e["metin"] for e in t["etiket"]], [b[2] if w < 600 else b[1] for b in VERI["bolge"]], w)
            for e in t["etiket"]: self.assertTrue(e["sol"] >= t["svg"]["sol"] - 1 and e["sag"] <= t["svg"]["sag"] + 1, (w, e))     # bölge adları haritadan taşmaz
            self.assertEqual([c["metin"] for c in t["cip"]], list(BEKLENEN), w); self.assertEqual(t["cip"][4]["etiket"], "Karadeniz Bölgesi, 18 il")
            for c in t["cip"]: self.assertGreaterEqual(c["yuk"], 44, (w, c))
            self.assertEqual(t["atif"], [["https://www.openstreetmap.org/copyright", "OpenStreetMap"], ["https://www.geoboundaries.org", "geoBoundaries"]], w)
            self.assertIn("il merkezinin bulunduğu coğrafi bölgede", t["not"]); self.assertIn("ODbL", t["not"]); self.assertEqual((t["ariaGizli"], t["ilBagHaritada"]), ("true", 0), w)
            self.assertGreater(t["hesaplaKaydi"], 150, w)                                                                         # açılınca alttaki içerik aşağı iner (kullanıcı eylemiyle); kapalıyken yer tutmaz

    def test_7_bolgede_81_il_dogru_adrese_gider_ve_bolge_eslesmesi_dogru(self):
        for r in self.sonuc:
            w = r["w"]; gorulen = {}
            self.assertEqual([b["baslik"] for b in r["bolgeler"]], [f"{ad} Bölgesi · {n} il" for ad, n in zip(BEKLENEN, [11, 8, 8, 13, 18, 14, 9])], w)
            for b, (ad, iller) in zip(r["bolgeler"], BEKLENEN.items()):
                self.assertEqual(sorted(c["metin"] for c in b["cipler"]), sorted(f"{x} {kod(x):02d}" for x in iller.split()), (w, ad))                # listedeki iller = beklenen bölge illeri
                self.assertEqual([c["kod"] for c in b["cipler"]], [k for k in IL if IL[k][0] in iller.split()], (w, ad))                              # ana sayfadaki il listesiyle aynı (alfabetik) sıra
                self.assertEqual(sorted(int(k) for k in b["harita"]), sorted(c["kod"] for c in b["cipler"]), (w, ad))                                  # haritadaki iller = listedeki iller
                for c in b["cipler"]:
                    self.assertEqual(c["href"], "/il/" + IL[c["kod"]][1], (w, c)); self.assertTrue(os.path.isfile(os.path.join(u.ROOT, "il", IL[c["kod"]][1] + ".html")), c); self.assertGreaterEqual(c["yuk"], 44, (w, c))
                for k, x in b["harita"].items():
                    k = int(k); self.assertEqual((x["href"], x["etiket"], x["baslik"], x["tabindex"]), ("/il/" + IL[k][1], f"{k:02d}", f"{IL[k][0]} ({k:02d})", "-1"), (w, k)); gorulen[k] = gorulen.get(k, 0) + 1
            self.assertEqual(gorulen, {k: 1 for k in range(1, 82)}, w)                                                                                 # 81 ilin her biri tam bir bölgede

    def test_yatay_tasma_yok_ve_harita_ekrana_sigar(self):
        for r in self.sonuc:
            w = r["w"]; dar = w < 600
            for b in r["bolgeler"]:
                self.assertLessEqual(b["sw"], r["cw"], f"{w}px, bölge {b['i']} taşıyor"); self.assertEqual(len(b["svg"]), 2 if (dar and b["i"] == 4) else 1, (w, b["i"]))
                self.assertEqual(b["altBaslik"], ["Batı yarısı · 8 il", "Doğu yarısı · 10 il"] if (dar and b["i"] == 4) else [], (w, b["i"]))
                for s in b["svg"]:
                    self.assertAlmostEqual(s["gen"], min(w, 720) - 32, delta=1.5, msg=(w, b["i"])); self.assertLessEqual(s["sag"], r["cw"] - 15.5, (w, b["i"])); self.assertLessEqual(s["yuk"], (320 if dar else 420) + 1, (w, b["i"]))
                self.assertGreaterEqual(b["geriYuk"], 44, w); self.assertGreaterEqual(b["secimYuk"], 60, w); self.assertEqual(b["secim"], "Haritadan ya da aşağıdaki listeden bir il seçin."); self.assertEqual(b["atif"], 2)
                self.assertGreater(b["cevreIl"], 0, (w, b["i"]))                                                                  # komşu iller bağlam olarak çizilir

    def test_kucuk_iller_dahil_her_il_etiket_noktasinda_ve_cevresinde_secilir(self):
        # her ilin etiket noktasına ve 9 px sağına/soluna/üstüne/altına (parmak sapması) dokunmak o ili verir; çok küçük illerde 28 px'lik görünmez dokunma dairesi vardır
        for r in self.sonuc:
            w = r["w"]; daireli = set()
            for b in r["bolgeler"]:
                for k, x in b["harita"].items():
                    self.assertEqual(x["merkez"], int(k), (w, IL[int(k)][0])); self.assertEqual(x["cevre"], [int(k)] * 4, (w, IL[int(k)][0], x["cevre"]))
                    if x["daire"]: daireli.add(IL[int(k)][0])
            if w <= 390: self.assertTrue({"Yalova", "Kilis"} <= daireli, (w, daireli)); self.assertLess(len(daireli), 12 if w >= 375 else 24, (w, daireli))      # dokunma dairesi yalnızca gerçekten küçük illerde
            if w >= 768: self.assertTrue(daireli <= {"Yalova", "Kilis", "Bartın"}, (w, daireli))

    def test_bolgeden_turkiye_haritasina_donus(self):
        for r in self.sonuc:
            for b in r["bolgeler"]:
                self.assertEqual(b["adresEki"], "", (r["w"], b["i"]))                                                              # haritadaki bölge bağlantısı (#harita) izlenmez: adres değişmez
                self.assertTrue(b["geriOdak"], (r["w"], b["i"]))                                                                   # bölge açılınca odak "Türkiye haritasına dön" düğmesinde
                self.assertEqual((b["geri"]["gorunum"], b["geri"]["baslik"], b["geri"]["svg"]), (-1, "Bir bölge seçin", 1), (r["w"], b["i"])); self.assertTrue(b["geri"]["odak"], (r["w"], b["i"]))      # dönünce odak o bölgenin düğmesinde

    def test_dokunmatikte_ilk_dokunus_secer_ikinci_dokunus_ve_dugme_acar(self):
        for r in (x for x in self.sonuc if x["w"] in ETKILESIM):
            w = r["w"]; self.assertEqual([x["kod"] for x in r["dokunma"]], [77, 79, 34, 41])
            for x in r["dokunma"]:
                ad, sl = IL[x["kod"]]
                self.assertTrue(x["ilkEngellendi"], (w, ad)); self.assertEqual(x["secili"], x["kod"], (w, ad))                     # ilk dokunuş sayfa değiştirmez, ili seçer
                self.assertEqual(x["metin"], f"{ad} · {x['kod']:02d} Plaka sayfasını aç", (w, ad)); self.assertEqual(x["acHref"], "/il/" + sl, (w, ad)); self.assertGreaterEqual(x["acYuk"], 44, (w, ad))
                self.assertTrue(x["acGorunur"] and x["cipSecili"], (w, ad)); self.assertGreaterEqual(x["secSinif"], 3, (w, ad))    # haritadaki il, etiketi ve listedeki bağlantı işaretli
                self.assertFalse(x["ikinciEngellendi"], (w, ad)); self.assertLessEqual(x["sw"], r["cw"], (w, ad))                  # seçili ile ikinci dokunuş bağlantıyı izler
            self.assertEqual((r["degisim"]["engellendi"], r["degisim"]["secili"], r["degisim"]["eskiSecim"], r["degisim"]["metin"]), (True, 16, 0, "Bursa · 16 Plaka sayfasını aç"), w)       # başka ile dokununca seçim taşınır
            self.assertEqual((r["fare"]["engellendi"], r["fare"]["secili"]), (False, None), w)                                     # fareyle tıklama doğrudan gider
            self.assertEqual(r["gitDugme"]["yol"], "/il/yalova", w); self.assertIn("Yalova", r["gitDugme"]["baslik"])
            self.assertEqual(r["olaySon"], 1, w)                                                                                   # tüm gezinme boyunca tek olay

    def test_klavye_odak_ve_ekran_okuyucu(self):
        for r in (x for x in self.sonuc if x["w"] in ETKILESIM):
            o = r["odak"]; self.assertTrue(o["aktif"] and o["gorunur"] and o["vurgu"] and o["svgSekme"] and o["ariaGizli"], (r["w"], o))      # listedeki il odaklanınca haritada vurgulanır; SVG sekme sırasında değil
            self.assertRegex(o["cerceve"], r"^solid [3-9]"); self.assertEqual(o["kutu"], "İzmir · 35"); self.assertEqual(o["sonra"], {"vurgu": False, "kutu": "Haritadan ya da aşağıdaki listeden bir il seçin."})
            y = r["yeniden"]; self.assertEqual((y["ayniOge"], y["odak"], y["secili"], y["kutu"]), (True, True, 35, "İzmir · 35 Plaka sayfasını aç"), (r["w"], y))      # genişlik değişince yeniden çizilir; odak ve seçim kaybolmaz
            self.assertLessEqual(y["sw"], y["cw"], r["w"]); self.assertLessEqual(y["svgGen"], y["cw"], r["w"])
            self.assertEqual(r["escape"], -1, r["w"])                                                                             # Escape Türkiye haritasına döner

    def test_harita_acikken_liste_baglantisi_il_aramasi_ve_hesaplayici_calisir(self):
        for r in (x for x in self.sonuc if x["w"] in ETKILESIM):
            self.assertEqual(r["gitListe"]["yol"], "/il/kilis", r["w"]); self.assertIn("Kilis", r["gitListe"]["baslik"])
            self.assertEqual(r["gitArama"]["yol"], "/il/konya", r["w"]); self.assertIn("Konya", r["gitArama"]["baslik"])
            self.assertTrue(r["hesap"]["gorunur"], r["w"]); self.assertLessEqual(r["hesap"]["sw"], r["hesap"]["cw"], r["w"])

@unittest.skipUnless(CHROME, "Chrome yok")
class Yuklenemezse(unittest.TestCase):
    def test_veri_yuklenemezse_il_listesine_yonlendirir(self):
        for r in _calistir("veri-yok", [375], [], engelle=("/assets/harita-veri.js",)):
            e = r["engel"]; self.assertTrue(e["acik"] and e["dugme"] and not e["hazir"]); self.assertEqual(e["svg"], 0); self.assertLessEqual(e["sw"], r["cw"])
            self.assertEqual(e["metin"], "Harita yüklenemedi. İlinizi yukarıdaki arama kutusundan ya da il listesinden seçebilirsiniz. İl listesine git")
            self.assertTrue(e["odakIlListesi"]); self.assertEqual(e["ilkBag"], "/il/adana")                                        # düğme 81 il bağlantısına götürür

    def test_betik_yuklenemezse_kisa_mesaj_gosterir_sayfa_calisir(self):
        for r in _calistir("betik-yok", [375], [], engelle=("/assets/harita.js",)):
            e = r["engel"]; self.assertTrue(e["acik"] and not e["dugme"] and not e["hazir"]); self.assertLessEqual(e["sw"], r["cw"])
            self.assertEqual(e["metin"], "Harita yüklenemedi. İlinizi yukarıdaki arama kutusundan ya da sayfanın altındaki il listesinden seçebilirsiniz.")
            self.assertEqual((r["once"]["ilBag"], r["once"]["kart"]), (81, 3))

if __name__ == "__main__": unittest.main()
