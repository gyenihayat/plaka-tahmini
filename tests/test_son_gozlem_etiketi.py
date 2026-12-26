"""Güncel plakanın etiketi: referans gün (Türkiye tarihinin en yakın önceki iş günü) son kayıtlı gözlem günüyse — yani gözlem günü ve ardından gelen hafta sonu/tatil —
gösterilen plaka tahmin değil gözlemin kendisidir; il sayfasında "tahmindir" yerine "son gözlem", ana sayfa kartında "Tahmindir" yerine "Son gözlem" yazar. Referans gün ilerleyince etiket
yeniden "tahmindir" olur. Statik HTML (Python) ile canlı JS (ortak motor: guncelSeriBilgisi().gozlem) aynı kuralı uygular. Etiket günlük değerdir: sitemap lastmod'unu ve ana sayfa izini oynatmaz.
Tarihler veriden türetilir (haftalık veri güncellemesinde kaydırma gerekmez)."""
import datetime as dt, json, os, re, shutil, subprocess, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import _util as u
from is_gunu import onceki_is_gunu
from test_il_sayfasi import veri, sayfa, E0
ANA = u.oku(os.path.join(u.ROOT, "index.html"))
IL_ETIKET = re.compile(r'<p class="alt"><span data-live="tarih">[^<]*</span> itibarıyla · <span data-live="etiket">([^<]*)</span></p>')
KART_ETIKET = re.compile(r'<span class="etiket" data-kart="etiket">([^<]*)</span>')
SON = E0 + dt.timedelta(days=max(s["obs"][-1][0] for s in veri()))                        # son kayıtlı gözlem günü
def ms(gun, saat=9): return int(dt.datetime(gun.year, gun.month, gun.day, saat, tzinfo=dt.timezone.utc).timestamp() * 1000)      # 09:00 UTC = 12:00 Türkiye
def lastmodlar(yol): return dict(re.findall(r"<loc>([^<]+)</loc>\s*<lastmod>([^<]+)</lastmod>", u.oku(yol)))
GUNLER = [SON + dt.timedelta(k) for k in range(0, 12)]                                    # gözlem günü ve sonraki 11 gün: hafta sonu ve en az 6 iş günü içerir

class Statik(unittest.TestCase):
    def test_depodaki_81_il_sayfasi_ve_kartlar_referans_gune_gore_etiketlenir(self):
        for s in veri():
            h = sayfa(s["il"]); bas = dt.date.fromisoformat(re.search(r'data-baslangic="([^"]+)"', h)[1])
            ld = E0 + dt.timedelta(days=s["obs"][-1][0]); self.assertEqual(IL_ETIKET.findall(h), ["son gözlem" if bas == ld else "tahmindir"], s["il"])
            self.assertEqual(h.count('data-live="etiket"'), 1, s["il"])
            if bas == ld: self.assertEqual(re.search(r'class="buyuk mono" data-live="plaka">([^<]*)<', h)[1], re.search(r'<dt>Son kayıtlı gözlem</dt><dd class="v mono nw">([^<]*)<', h)[1], s["il"])      # "son gözlem" yazıyorsa büyük plaka gözlemin kendisidir
        kart_bas = dt.date.fromisoformat(u.sayfa_bilgisi(os.path.join(u.ROOT, "il", "istanbul.html")))
        self.assertEqual(KART_ETIKET.findall(ANA), ["Son gözlem" if kart_bas == SON else "Tahmindir"] * 3)

    def test_uretim_gunune_gore_etiket_ve_lastmod_degismez(self):
        d = u.kopya(ekstra=("sitemap.xml", "il"), il_dizini=False)
        try:
            once = lastmodlar(os.path.join(d, "sitemap.xml")); iz = re.search(r"<!--ANA:SURUM-->\s*(\w+)", ANA)[1]; gorulen = set()
            for gun in (GUNLER[0], GUNLER[1], GUNLER[2], GUNLER[7]):                       # gözlem günü, ertesi iki gün, bir hafta sonrası
                r = u.uret(d, "--bugun", gun.isoformat()); self.assertEqual(r.returncode, 0, r.stderr)
                gozlem = onceki_is_gunu(gun) == SON; gorulen.add(gozlem); ana = u.oku(os.path.join(d, "index.html"))
                for sl in ("konya", "istanbul", "hakkari"):
                    h = u.oku(os.path.join(d, "il", sl + ".html")); self.assertEqual(IL_ETIKET.findall(h), ["son gözlem" if gozlem else "tahmindir"], (gun, sl))
                    buyuk = re.search(r'class="buyuk mono" data-live="plaka">([^<]*)<', h)[1]; son = re.search(r'<dt>Son kayıtlı gözlem</dt><dd class="v mono nw">([^<]*)<', h)[1]
                    self.assertEqual(buyuk == son, gozlem, (gun, sl))                      # etiket ile gösterilen değer tutarlı: gözlemse aynı plaka, tahminse ilerlemiş plaka
                self.assertEqual(KART_ETIKET.findall(ana), ["Son gözlem" if gozlem else "Tahmindir"] * 3, gun)
                self.assertEqual(lastmodlar(os.path.join(d, "sitemap.xml")), once, gun)    # etiketin değişmesi lastmod'u oynatmaz
                self.assertEqual(re.search(r"<!--ANA:SURUM-->\s*(\w+)", ana)[1], iz, gun)  # ana sayfa izi de aynı
            self.assertEqual(gorulen, {True, False})                                       # iki durum da gerçekten sınandı
        finally: shutil.rmtree(d, ignore_errors=True)

    def test_baslik_aciklama_ve_diger_metinler_degismedi(self):
        h = sayfa("Konya")
        self.assertIn('<h2 class="e">Konya Güncel Plaka Serisi (Tahmini)</h2>', h); self.assertIn('<p class="not">Son gözlemden hesaplanan tahmindir; resmî tahsis kaydı değildir.</p>', h)
        self.assertIn('<dd class="k">tahmin; gözlem değil</dd>', h); self.assertIn('<span class="k-gozlem">Son gözlem: ', ANA)
        self.assertEqual(len(re.findall(r'data-kart="etiket"', ANA)), 3); self.assertNotIn('<span class="etiket">', ANA)

@unittest.skipUnless(u.NODE, "node kurulu değil")
class Canli(unittest.TestCase):
    def test_il_sayfasi_etiketi_referans_gunle_degisir_ve_statikle_ayni(self):
        for sl in ("konya", "istanbul", "hakkari"):
            yol = os.path.join(u.ROOT, "il", sl + ".html"); r = u.canli_sonuc(yol, [ms(g) for g in GUNLER]); gorulen = set()
            for gun, x in zip(GUNLER, r):
                gozlem = onceki_is_gunu(gun) == SON; gorulen.add(gozlem)
                self.assertIsNone(x["hata"], (sl, gun)); self.assertEqual(x["canli"]["etiket"], "son gözlem" if gozlem else "tahmindir", (sl, gun))
                son = re.search(r'<dt>Son kayıtlı gözlem</dt><dd class="v mono nw">([^<]*)<', u.oku(yol))[1]; self.assertEqual(x["canli"]["plaka"] == son, gozlem, (sl, gun))
            self.assertEqual(gorulen, {True, False})
        # gece yarısı geçişi (Türkiye saati): gözlemden sonraki ilk iş günü 00:00'da etiket "tahmindir" olur, bir saniye öncesinde "son gözlem"dir
        ilk = next(g for g in GUNLER[1:] if onceki_is_gunu(g) == g); gece = ms(ilk, 0) - 3 * 3600 * 1000
        r = u.canli_sonuc(os.path.join(u.ROOT, "il", "konya.html"), [gece - 1000, gece]); self.assertEqual([x["canli"]["etiket"] for x in r], ["son gözlem", "tahmindir"])

    def test_ana_sayfa_kartlari_ayni_kurali_uygular(self):
        kod = r"""const fs=require("fs"),vm=require("vm"),R=process.argv[1],anlar=JSON.parse(process.argv[2]);
const ctx=vm.createContext({console,Math,Date}); for(const f of ["takvim.js","tahmin-motoru.js","ana-sayfa.js"]) vm.runInContext(fs.readFileSync(R+"/assets/"+f,"utf8"),ctx);
const d=JSON.parse(fs.readFileSync(R+"/data/tahmin_data.json","utf8")), byName={}; d.iller.forEach(s=>byName[s.il]=s);
const out=anlar.map(an=>{ const kart=(il,etiketli)=>{ const a={plaka:{textContent:""},tarih:{textContent:""}}; if(etiketli) a.etiket={textContent:"?"};
    return {il,a,getAttribute:()=>il,querySelector:s=>a[s.match(/data-kart="(\w+)"/)[1]]||null}; };
  const kartlar=[kart("İstanbul",true),kart("Ankara",true),kart("İzmir",false)], doc={querySelectorAll:()=>kartlar};
  ctx.__d=doc; ctx.__b=byName; ctx.__an=an; vm.runInContext("PlakaAnaSayfa.kartlariGuncelle(__d,__b,trReferansGun(__an))",ctx);
  return kartlar.map(k=>({il:k.il,plaka:k.a.plaka.textContent,tarih:k.a.tarih.textContent,etiket:k.a.etiket?k.a.etiket.textContent:null})); });
console.log(JSON.stringify(out));"""
        r = subprocess.run([u.NODE, "-e", kod, u.ROOT, json.dumps([ms(g) for g in GUNLER])], capture_output=True, text=True, check=True); gorulen = set()
        iller = {s["il"]: s for s in veri()}
        for gun, kartlar in zip(GUNLER, json.loads(r.stdout)):
            gozlem = onceki_is_gunu(gun) == SON; gorulen.add(gozlem)
            self.assertEqual([k["etiket"] for k in kartlar], ["Son gözlem" if gozlem else "Tahmindir"] * 2 + [None], gun)      # etiket öğesi olmayan (eski önbellekten gelen) kart hata vermez
            for k in kartlar: self.assertRegex(k["plaka"], r"^\d\d [A-Z]{3} \d{3}$"); self.assertTrue(k["tarih"])
        self.assertEqual(gorulen, {True, False})

if __name__ == "__main__":
    unittest.main()
