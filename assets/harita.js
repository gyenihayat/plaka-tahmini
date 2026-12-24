// "Haritadan il seç": ana sayfadaki il aramasının altındaki açılır bölüm. Türkiye haritası -> coğrafi bölge -> il -> mevcut /il/<slug> sayfası.
// Bu dosya yalnızca bölüm ilk kez açıldığında yüklenir (index.html içindeki <!--ANA:HARITA--> bölgesindeki kısa betik); sınır verisini (assets/harita-veri.js,
// harita_uret.py üretir) kendisi yükler. Kütüphane yoktur; harita satır içi SVG'dir. Tahmin motoruna, il aramasına ve hesaplayıcılara dokunmaz.
//  - İl adı ve adresi (slug) sayfadaki <datalist id="il-liste"> öğesinden okunur (tek kaynak: generate_il_pages.py); burada ikinci bir il listesi tutulmaz.
//  - Haritanın altındaki liste (bölge düğmeleri / il bağlantıları) haritayla AYNI işi görür ve klavye ile ekran okuyucunun kullandığı arayüzdür; SVG aria-hidden'dır.
//    Listede üzerine gelinen ya da odaklanan öğe haritada da vurgulanır.
//  - Fareyle: ile tıklamak doğrudan il sayfasını açar. Dokunmatik ekranda: ilk dokunuş ili seçer (ad + "Plaka sayfasını aç" düğmesi görünür), aynı ile ikinci dokunuş
//    ya da düğme sayfayı açar; böylece küçük illerde yanlış dokunuş sayfa değiştirmez. Çok küçük illerin (iç daire çapı 24 px altı) dokunma alanı etiket
//    noktası çevresinde 28 px'lik görünmez bir daireyle büyütülür.
//  - Karadeniz dar ekranda (560 px altı) batı ve doğu yarısı olarak alt alta iki haritada gösterilir (tek haritada iller dokunulamayacak kadar küçük kalıyor).
//  - Analitik: yalnızca bölüm ilk açıldığında tek bir anonim olay (ana-harita-ac); seçilen bölge ya da il gönderilmez.
(function () {
  "use strict";
  var kok = document.getElementById("harita-ic");
  if (!kok || kok.getAttribute("data-hazir")) return;
  kok.setAttribute("data-hazir", "1");
  try { if (typeof PlakaOlcum !== "undefined") PlakaOlcum.olay("ana-harita-ac"); } catch (e) { /* ölçüm hatası sayfayı etkilemez */ }

  // bölge kimliği -> [dolgu, vurgulu dolgu]; etiketler koyu (#15171c) yazılır, hepsinde kontrast 7:1 üstündedir
  var RENK = { "marmara": ["#a9c6ea", "#86aee0"], "ege": ["#a8d8b9", "#84c69c"], "akdeniz": ["#f3c88f", "#eab16a"], "ic-anadolu": ["#ece0a0", "#e0cf78"],
    "karadeniz": ["#9fd0cb", "#7bbdb6"], "dogu-anadolu": ["#d3b8e0", "#bf9bd1"], "guneydogu-anadolu": ["#f0b3a6", "#e89684"] };
  var YARI = ["Batı yarısı", "Doğu yarısı"];
  var DAR = 560, EN_YUKSEK_DAR = 320, EN_YUKSEK_GENIS = 420, KUCUK_IL_PX = 24, DOKUNMA_YARICAP_PX = 14;
  var STIL = "#harita-ic{font-size:15px;line-height:1.5}" +
    ".hr-ust{display:flex;flex-wrap:wrap;align-items:center;gap:6px 12px;margin:0 0 8px;min-height:44px}.hr-baslik{margin:0;font-size:1rem;font-weight:600}.hr-geri{min-height:44px}" +
    ".hr-svg{display:block;width:100%;-webkit-tap-highlight-color:transparent;-webkit-user-select:none;user-select:none;touch-action:manipulation}" +
    ".hr-svg path{stroke-linejoin:round;vector-effect:non-scaling-stroke}" +
    ".hr-svg text{font-family:\"IBM Plex Sans\",system-ui,sans-serif;font-weight:600;fill:#15171c;stroke:#fff;paint-order:stroke;stroke-linejoin:round;text-anchor:middle;dominant-baseline:central;pointer-events:none}" +
    ".hr-b{cursor:pointer}.hr-b path{fill:var(--a);stroke:var(--a);stroke-width:1px}.hr-b:hover path,.hr-b.hr-on path{fill:var(--k);stroke:var(--k)}" +
    ".hr-il{cursor:pointer}.hr-il path{fill:var(--a);stroke:#fff;stroke-width:1.2px}.hr-il:hover path,.hr-il.hr-on path{fill:var(--k)}.hr-il.hr-sec path{fill:#1f4fb0}" +
    ".hr-svg text.hr-sec{fill:#fff;stroke:#1f4fb0}.hr-dok{fill:transparent;stroke:none}" +
    ".hr-cevre{fill:#eceef2;stroke:#dde0e6;stroke-width:1px;pointer-events:none}.hr-komsu{fill:var(--a);stroke:#fff;stroke-width:1px;opacity:.45;pointer-events:none}" +
    ".hr-alt{font-size:13px;font-weight:600;letter-spacing:.06em;text-transform:uppercase;color:#5b6370;margin:12px 0 4px}" +
    ".hr-secim{display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:8px 12px;min-height:60px;margin:10px 0 0;padding:8px 12px;border:1px solid #dcdfe5;border-radius:10px;background:#fff}" +
    ".hr-secim b{font-size:1.0625rem;font-weight:600}.hr-ipucu{color:#4d5461}" +
    ".hr-ac{display:inline-block;min-height:44px;padding:10px 16px;line-height:24px;border-radius:8px;background:#1f4fb0;color:#fff;font-weight:600;text-decoration:none}.hr-ac:hover{background:#18408f}" +
    ".hr-cipler{list-style:none;display:flex;flex-wrap:wrap;gap:8px;margin:12px 0 0;padding:0}" +
    ".hr-cip{display:inline-flex;align-items:center;gap:6px;min-height:44px;padding:8px 12px;border:1px solid #8b94a5;border-radius:8px;background:#fff;color:#1f4fb0;font:inherit;font-size:15px;font-weight:600;text-decoration:none;cursor:pointer}" +
    ".hr-cip span{font-family:\"IBM Plex Mono\",monospace;font-size:14px;font-weight:400;color:#5b6370}.hr-cip i{display:inline-block;width:12px;height:12px;border-radius:3px;background:var(--a)}" +
    ".hr-cip:hover,.hr-cip.hr-on{background:#e3eefb;border-color:#2a78d6;color:#1f4fb0}.hr-cip.hr-sec{background:#1f4fb0;border-color:#1f4fb0;color:#fff}.hr-cip.hr-sec span{color:#dbe6fa}" +
    ".hr-not{font-size:13px;line-height:1.5;color:#5b6370;margin:12px 0 0}.hr-hata{margin:0 0 10px}";
  var NOT = "<p class=\"hr-not\">İller, il merkezinin bulunduğu coğrafi bölgede gösterilir. Harita verisi: © <a href=\"https://www.openstreetmap.org/copyright\" rel=\"noopener\">OpenStreetMap</a> katkıda bulunanlar (ODbL), " +
    "<a href=\"https://www.geoboundaries.org\" rel=\"noopener\">geoBoundaries</a> aracılığıyla.</p>";

  var V = null, iller = {}, sira = [], gorunum = -1, secili = null, sonIsaretci = "", sonGenislik = 0, vurgulu = null;
  var kac = function (s) { return String(s).replace(/[&<>"]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", "\"": "&quot;" }[c]; }); };
  var iki = function (k) { return (k < 10 ? "0" : "") + k; };
  var say = function (x) { return Math.round(x * 100) / 100; };

  function hata() {
    kok.innerHTML = "<p class=\"hr-hata\">Harita yüklenemedi. İlinizi yukarıdaki arama kutusundan ya da il listesinden seçebilirsiniz.</p> <button type=\"button\" class=\"hr-liste\">İl listesine git</button>";
  }
  function basla() {
    V = window.PlakaHaritaVeri;
    Array.prototype.forEach.call(document.querySelectorAll("#il-liste option"), function (o) {
      var k = +o.getAttribute("data-kod"); iller[k] = { kod: k, ad: o.getAttribute("data-ad"), slug: o.getAttribute("data-slug") }; sira.push(k);
    });
    var tamam = V && V.il && V.bolge && sira.length === 81 && sira.every(function (k) { return V.il[k] && iller[k].slug; });
    if (!tamam) { hata(); return; }
    if (!document.getElementById("hr-stil")) { var st = document.createElement("style"); st.id = "hr-stil"; st.textContent = STIL; document.head.appendChild(st); }
    ciz();
    if (typeof ResizeObserver !== "undefined") new ResizeObserver(function () { var g = Math.round(kok.clientWidth); if (g && Math.abs(g - sonGenislik) > 1) yenidenCiz(); }).observe(kok);
  }
  function genislik() { var cs = getComputedStyle(kok); return Math.max(200, kok.clientWidth - parseFloat(cs.paddingLeft) - parseFloat(cs.paddingRight)); }
  function bolgeKodlari(b) { return [].concat.apply([], b[4]); }
  function renkStili(b) { var r = RENK[b[0]] || ["#d5d9e0", "#b9c0cb"]; return "--a:" + r[0] + ";--k:" + r[1]; }

  // Türkiye görünümü: 7 bölge; il sınırları çizilmez (dolgu ile aynı renkte kenar, aradaki kılcal boşlukları kapatır)
  function svgTurkiye(cw) {
    var W = V.vb[0], H = V.vb[1], o = cw / W, punto = cw < DAR ? 12 : 14, s = "";
    V.bolge.forEach(function (b, i) {
      s += "<a class=\"hr-b\" data-b=\"" + i + "\" href=\"#harita\" tabindex=\"-1\" style=\"" + renkStili(b) + "\"><title>" + kac(b[1]) + " Bölgesi</title>";       // bağlantı: iOS Safari'de dokunuş her zaman click üretir
      bolgeKodlari(b).forEach(function (k) { s += "<path d=\"" + V.il[k][0] + "\"/>"; });
      s += "</a>";
    });
    V.bolge.forEach(function (b) {
      s += "<text x=\"" + b[3][0] + "\" y=\"" + b[3][1] + "\" font-size=\"" + say(punto / o) + "\" stroke-width=\"" + say(3 / o) + "\">" + kac(cw < DAR ? b[2] : b[1]) + "</text>";
    });
    return "<svg class=\"hr-svg\" data-harita=\"tr\" viewBox=\"0 0 " + W + " " + H + "\" style=\"height:" + Math.round(H * o) + "px\" aria-hidden=\"true\" focusable=\"false\">" + s + "</svg>";
  }
  // Bölge (ya da bölgenin bir yarısı) görünümü: kodlar seçilebilir iller; aynı bölgenin haritada görünen diğer illeri soluk, başka bölgelerin illeri gri çizilir
  function svgBolge(b, kodlar, cw, enYuksek) {
    var x0 = 1e9, y0 = 1e9, x1 = -1e9, y1 = -1e9, icinde = {}, bolgede = {};
    kodlar.forEach(function (k) { var v = V.il[k]; icinde[k] = 1; x0 = Math.min(x0, v[4]); y0 = Math.min(y0, v[5]); x1 = Math.max(x1, v[6]); y1 = Math.max(y1, v[7]); });
    bolgeKodlari(b).forEach(function (k) { bolgede[k] = 1; });
    var o = Math.min(cw / (x1 - x0), enYuksek / (y1 - y0)), bosluk = 6 / o;
    x0 -= bosluk; y0 -= bosluk; x1 += bosluk; y1 += bosluk; o = Math.min(cw / (x1 - x0), enYuksek / (y1 - y0));
    var yuk = Math.round((y1 - y0) * o), yarimGen = cw / o / 2, mx = (x0 + x1) / 2, cevre = "", il = "", yazi = "", dok = "";
    sira.forEach(function (k) {
      var v = V.il[k]; if (icinde[k] || v[6] < mx - yarimGen || v[4] > mx + yarimGen || v[7] < y0 || v[5] > y1) return;       // görünen alanın dışındaki iller çizilmez
      cevre += "<path class=\"" + (bolgede[k] ? "hr-komsu" : "hr-cevre") + "\" d=\"" + v[0] + "\"/>";
    });
    kodlar.forEach(function (k) {
      var v = V.il[k], a = "<a class=\"hr-il\" data-kod=\"" + k + "\" href=\"/il/" + kac(iller[k].slug) + "\" tabindex=\"-1\"><title>" + kac(iller[k].ad) + " (" + iki(k) + ")</title>";
      il += a + "<path d=\"" + v[0] + "\"/></a>";
      yazi += "<text data-kod=\"" + k + "\" x=\"" + v[1] + "\" y=\"" + v[2] + "\" font-size=\"" + say(12 / o) + "\" stroke-width=\"" + say(3 / o) + "\">" + iki(k) + "</text>";
      if (v[3] * o < KUCUK_IL_PX) dok += a + "<circle class=\"hr-dok\" cx=\"" + v[1] + "\" cy=\"" + v[2] + "\" r=\"" + say(DOKUNMA_YARICAP_PX / o) + "\"/></a>";
    });
    return "<svg class=\"hr-svg\" data-harita=\"bolge\" viewBox=\"" + say(x0) + " " + say(y0) + " " + say(x1 - x0) + " " + say(y1 - y0) + "\" style=\"height:" + yuk + "px;" + renkStili(b) +
      "\" aria-hidden=\"true\" focusable=\"false\">" + cevre + il + dok + yazi + "</svg>";
  }
  function secimMetni() {
    var k = secili != null ? secili : vurgulu;
    if (k == null) return "<span class=\"hr-ipucu\">Haritadan ya da aşağıdaki listeden bir il seçin.</span>";
    var s = "<b>" + kac(iller[k].ad) + " · " + iki(k) + "</b>";
    return secili != null ? s + " <a class=\"hr-ac\" href=\"/il/" + kac(iller[k].slug) + "\">Plaka sayfasını aç</a>" : s;
  }
  function ciz() {
    var cw = genislik(), dar = cw < DAR, h; sonGenislik = Math.round(kok.clientWidth); vurgulu = null;
    if (gorunum < 0) {
      h = "<div class=\"hr-ust\"><p class=\"hr-baslik\" id=\"hr-baslik\" aria-live=\"polite\">Bir bölge seçin</p></div>" + svgTurkiye(cw) + "<ul class=\"hr-cipler\" aria-label=\"Coğrafi bölgeler\">";
      V.bolge.forEach(function (b, i) {
        h += "<li><button type=\"button\" class=\"hr-cip\" data-b=\"" + i + "\" style=\"" + renkStili(b) + "\" aria-label=\"" + kac(b[1]) + " Bölgesi, " + bolgeKodlari(b).length + " il\"><i></i>" + kac(b[1]) + "</button></li>";
      });
      h += "</ul>" + NOT;
    } else {
      var b = V.bolge[gorunum], hepsi = bolgeKodlari(b), enYuksek = dar ? EN_YUKSEK_DAR : EN_YUKSEK_GENIS;
      h = "<div class=\"hr-ust\"><button type=\"button\" class=\"hr-geri\">← Türkiye haritasına dön</button><p class=\"hr-baslik\" id=\"hr-baslik\" aria-live=\"polite\">" + kac(b[1]) + " Bölgesi · " + hepsi.length + " il</p></div>";
      if (dar && b[4].length > 1) b[4].forEach(function (g, i) { h += "<p class=\"hr-alt\">" + kac(YARI[i] || "") + " · " + g.length + " il</p>" + svgBolge(b, g, cw, enYuksek); });
      else h += svgBolge(b, hepsi, cw, enYuksek);
      h += "<div class=\"hr-secim\" id=\"hr-secim\" aria-live=\"polite\">" + secimMetni() + "</div><ul class=\"hr-cipler\" aria-label=\"" + kac(b[1]) + " Bölgesi illeri\">";
      sira.forEach(function (k) {
        if (hepsi.indexOf(k) >= 0) h += "<li><a class=\"hr-cip\" data-kod=\"" + k + "\" href=\"/il/" + kac(iller[k].slug) + "\">" + kac(iller[k].ad) + " <span>" + iki(k) + "</span></a></li>";
      });
      h += "</ul>" + NOT;
    }
    kok.innerHTML = h;
    if (secili != null) isaretle("hr-sec", secili, true);
  }
  // Genişlik değişince (ekran döndürme, kaydırma çubuğu) yeniden çizilir; klavye odağı aynı öğede kalır
  function yenidenCiz() {
    if (!V) return;
    var a = document.activeElement, s = null;
    if (a && kok.contains(a)) {
      if (a.classList.contains("hr-geri")) s = ".hr-geri";
      else if (a.classList.contains("hr-ac")) s = ".hr-ac";
      else if (a.classList.contains("hr-cip")) s = a.hasAttribute("data-b") ? "button.hr-cip[data-b=\"" + a.getAttribute("data-b") + "\"]" : "a.hr-cip[data-kod=\"" + a.getAttribute("data-kod") + "\"]";
    }
    ciz();
    var e = s && kok.querySelector(s); if (e) e.focus({ preventScroll: true });
  }
  function isaretle(sinif, deger, ac, ozellik) {
    Array.prototype.forEach.call(kok.querySelectorAll("[" + (ozellik || "data-kod") + "=\"" + deger + "\"]"), function (e) { e.classList.toggle(sinif, ac); });
  }
  function bolgeAc(i) {
    if (!V || !V.bolge[i]) return; gorunum = i; secili = null; ciz();
    var g = kok.querySelector(".hr-geri"); if (g) g.focus({ preventScroll: true });
    if (kok.getBoundingClientRect().top < 0) kok.scrollIntoView({ block: "start" });
  }
  function turkiye() {
    var onceki = gorunum; gorunum = -1; secili = null; ciz();
    var d = kok.querySelector("button.hr-cip[data-b=\"" + onceki + "\"]"); if (d) d.focus({ preventScroll: true });
  }
  function sec(k) {
    if (secili != null) isaretle("hr-sec", secili, false);
    secili = k; isaretle("hr-sec", k, true);
    var s = document.getElementById("hr-secim"); if (s) { s.innerHTML = secimMetni(); if (s.scrollIntoView) s.scrollIntoView({ block: "nearest" }); }
  }
  function vurgula(ozellik, deger, ac) {
    isaretle("hr-on", deger, ac, ozellik);
    if (ozellik !== "data-kod") return;
    vurgulu = ac ? +deger : null;
    var s = document.getElementById("hr-secim"); if (s && secili == null) s.innerHTML = secimMetni();
  }
  function hedef(e) {          // olayın ilgili olduğu bölge ya da il: ["data-b" | "data-kod", değer]
    var t = e.target && e.target.closest ? e.target.closest("[data-b],[data-kod]") : null;
    if (!t || !kok.contains(t)) return null;
    return t.hasAttribute("data-b") ? ["data-b", t.getAttribute("data-b")] : ["data-kod", t.getAttribute("data-kod")];
  }

  kok.addEventListener("pointerdown", function (e) { sonIsaretci = e.pointerType || ""; }, true);
  kok.addEventListener("click", function (e) {
    var t = e.target && e.target.closest ? e.target : null; if (!t) return;
    if (t.closest(".hr-liste")) { var l = document.querySelector(".iller-liste"); if (l) { l.scrollIntoView(); var a = l.querySelector("a"); if (a) a.focus({ preventScroll: true }); } return; }
    if (t.closest(".hr-geri")) { turkiye(); return; }
    var b = t.closest("[data-b]"); if (b) { e.preventDefault(); bolgeAc(+b.getAttribute("data-b")); return; }
    var il = t.closest("a.hr-il");
    if (il) {                                            // haritadaki il: fareyle doğrudan gider; dokunmatikte önce seçilir, seçili ile ikinci dokunuş gider
      var k = +il.getAttribute("data-kod");
      if (sonIsaretci === "mouse" || k === secili) return;
      e.preventDefault(); sec(k);
    }
  });
  ["mouseover", "focusin"].forEach(function (ad) { kok.addEventListener(ad, function (e) { var h = hedef(e); if (h) vurgula(h[0], h[1], true); }); });
  ["mouseout", "focusout"].forEach(function (ad) { kok.addEventListener(ad, function (e) { var h = hedef(e); if (h) vurgula(h[0], h[1], false); }); });
  kok.addEventListener("keydown", function (e) { if (e.key === "Escape" && gorunum >= 0) { e.preventDefault(); turkiye(); } });

  window.PlakaHarita = { bolgeAc: bolgeAc, turkiye: turkiye, sec: sec, yenile: yenidenCiz, durum: function () { return { gorunum: gorunum, secili: secili, hazir: !!V }; } };
  if (window.PlakaHaritaVeri) basla();
  else { var s = document.createElement("script"); s.src = "/assets/harita-veri.js"; s.onload = basla; s.onerror = hata; document.body.appendChild(s); }
})();
