// Plaka tahmin motoru: index.html ve il sayfalarının ORTAK hesaplama kodu (tek mantık). forecast.py ile aynı matematik
// (tests/test_motor_golden.py ve tests/golden/ ile korunur). Klasik script: üst düzey const/let/function bildirimleri sayfadaki
// diğer scriptlerle paylaşılır. DOM ve sayfa verisine bağımlı değildir.
const A1="ABCDEFGHJKLMNPRSTUVYZ", A2="ABCDEFGHIJKLMNOPRSTUVYZ", A3="ABCDEFGHJKLMNPRSTUVYZ";
const DAY = 86400000, EPOCH = Date.UTC(2024,0,1);
const fmt = n => n.toLocaleString("tr-TR");
const dstr = d => { const x = new Date(EPOCH + d*DAY); return String(x.getUTCDate()).padStart(2,"0")+"."+String(x.getUTCMonth()+1).padStart(2,"0")+"."+x.getUTCFullYear(); };
const toDay = iso => Math.round((Date.UTC(+iso.slice(0,4), +iso.slice(5,7)-1, +iso.slice(8,10)) - EPOCH)/DAY);
const invN = n => { n = Math.round(n); let num = ((n % 1000)+1000)%1000; let g = Math.floor(n/1000); const i3 = g % A3.length; g = Math.floor(g/A3.length); const i2 = g % A2.length; const i1 = Math.floor(g/A2.length); if (i1 >= A1.length || i1 < 0) return null; return {let: A1[i1]+A2[i2]+A3[i3], num: Math.min(999, Math.max(1, num))}; };
const toN = (let3, num) => { const i1=A1.indexOf(let3[0]), i2=A2.indexOf(let3[1]), i3=A3.indexOf(let3[2]); if (i1<0||i2<0||i3<0) return null; return ((i1*A2.length+i2)*A3.length+i3)*1000 + (num||1); };
let EXCL = [];   // dışlanan [başlangıç, bitiş) nominal aralıkları, sıralı ve birleşik
function parseExcl(txt){
  const items = [], bad = [];
  const push = (a,b,lab)=>{ if (b>a) items.push([a,b,lab]); };
  txt.toUpperCase().split(/[,;\s]+/).filter(Boolean).forEach(tok=>{
    const t = tok.replace(/[^A-Z-]/g,"");
    if (!t) return;
    const range = t.match(/^([A-Z]{3})-([A-Z]{3})$/);
    if (range){
      const a = toN(range[1],1), b = toN(range[2],1);
      if (a==null || b==null || b < a){ bad.push(tok); return; }
      push(a-1, b-1+1000, range[1]+"–"+range[2]); return;
    }
    const p = t.replace(/X+$/,"");   // sondaki X'ler joker (X plakalarda zaten yok)
    if (!/^[A-Z]{1,3}$/.test(p) || /X/.test(p)){ bad.push(tok); return; }
    if (p[0] && !A1.includes(p[0])){ bad.push(tok); return; }
    if (p[1] && !A2.includes(p[1])){ bad.push(tok); return; }
    if (p.length===3 && !A3.includes(p[2])){ bad.push(tok); return; }
    const first = p + "A".repeat(3-p.length);
    const last  = p[0] + (p[1]||"Z") + (p.length===3 ? p[2] : "Z");
    push(toN(first,1)-1, toN(last,1)-1+1000, p.length===1 ? p+" grubu" : (p.length===2 ? p+"A–"+p+"Z" : p));
  });
  items.sort((x,y)=>x[0]-y[0]);
  const merged = [];
  items.forEach(iv=>{ const m = merged[merged.length-1]; if (m && iv[0] <= m[1]) { m[1] = Math.max(m[1], iv[1]); m[2] += ", "+iv[2]; } else merged.push([...iv]); });
  return {intervals: merged, bad};
}
function skipAdvance(cur, adv, intervals){
  // cur'dan başlayıp adv kadar "verilebilir" nominal ilerledikten sonraki konum (dışlananların üstünden atlar)
  let pos = cur, rem = adv;
  for (const [a,b] of intervals){
    if (b <= pos) continue;
    if (pos >= a) { pos = b; continue; }        // dışlananın içindeysek sonuna atla
    const gap = a - pos;
    if (rem <= gap) { return pos + rem; }
    rem -= gap; pos = b;
  }
  return pos + rem;
}
function exclOverlap(a, b, intervals){
  let s = 0;
  for (const [x,y] of intervals) s += Math.max(0, Math.min(b,y) - Math.max(a,x));
  return s;
}
function inExcl(n, intervals){ for (const [a,b,l] of intervals) if (n >= a && n < b) return l; return null; }
function fit(s, upto){
  // robust rate: median of interval rates (dN/dt) over 365 days; one-off block skips (e.g. Kutahya ADZ->AHZ) are ignored by the median.
  let win = 365, w;
  const o = s.obs;
  do { w = o.filter(x=>x[0] <= upto && x[0] > upto - win); win *= 2; } while (w.length < 10 && win < 8000);
  const rates = [], dts = [];
  for (let i=1;i<w.length;i++){ const dt = w[i][0]-w[i-1][0]; if (dt>0){ rates.push((w[i][1]-w[i-1][1])/dt); dts.push(dt); } }
  const med = a => { const b=[...a].sort((x,y)=>x-y); const m=b.length>>1; return b.length%2 ? b[m] : (b[m-1]+b[m])/2; };
  const slope = Math.max(rates.length ? med(rates) : 0, 0.01);
  const mdt = dts.length ? med(dts) : 7;
  const mad = rates.length ? 1.4826*med(rates.map(r=>Math.abs(r-slope))) : 0;
  const rstd = mad * mdt;   // typical per-interval deviation in nominal units
  const skipped = rates.filter(r => r > 6*slope && r*mdt > 5000).length;  // detected block skips in window
  return {slope, rstd, n: w.length, win: win/2, last: o[o.length-1], skipped};
}
function cleanCum(s){
  if (s._c) return s._c;
  const o = s.obs, med = a => { const b=[...a].sort((x,y)=>x-y); const m=b.length>>1; return b.length%2 ? b[m] : (b[m-1]+b[m])/2; };
  const c = [[o[0][0], o[0][1]]];
  for (let i=1;i<o.length;i++){
    const dt = o[i][0]-o[i-1][0]; if (dt<=0) continue;
    let rr = (o[i][1]-o[i-1][1])/dt;
    const loc = [];
    for (let j=Math.max(1,i-10); j<Math.min(o.length,i+11); j++){ const d=o[j][0]-o[j-1][0]; if (d>0) loc.push((o[j][1]-o[j-1][1])/d); }
    const lm = med(loc);
    if (rr > 6*Math.max(lm,0.5) && rr*dt > 5000) rr = lm;
    c.push([o[i][0], c[c.length-1][1] + Math.max(rr,0)*dt]);
  }
  return s._c = c;
}
function atC(c, day){
  if (day <= c[0][0]) return c[0][1];
  if (day >= c[c.length-1][0]) return c[c.length-1][1];
  let lo = 0, hi = c.length-1;
  while (hi-lo > 1){ const m=(lo+hi)>>1; if (c[m][0] <= day) lo=m; else hi=m; }
  const dx = c[hi][0]-c[lo][0];
  return c[lo][1] + (dx ? (c[hi][1]-c[lo][1])*(day-c[lo][0])/dx : 0);
}
// Hafta içi dağılım (Kasım 2026): plaka yalnızca iş günlerinde ilerler; hafta sonu birikimiyle birlikte Pazartesi diğer günlerden yoğundur. Bir haftalık ilerlemenin günlere payı
// Pzt %26 (Cmt+Paz+Pzt birlikte) · Sal %18 · Çar %18 · Per %18 · Cum %20 · Cmt/Paz %0. Ölçüm: Şubat 2024 – Kasım 2026 arası art arda günlere denk gelen gözlem aralıkları, 81 ilin medyanı,
// resmî tatil içeren aralıklar hariç (Pzt %25,7 · Sal %17,7 · Çar %18,3 · Per %17,9 · Cum %19,4; hafta sonu gözlemi olmadığından Cmt/Paz Pazartesi'den ayrılamaz). Geriye dönük test
// (paylar yalnızca 2024'ten, sınama 2025+; Cuma–Cuma ara değerin aradaki gerçek gözleme göre medyan mutlak hatası, iş günü): takvim gününe eşit dağıtımda Pzt 0,90 · Sal 0,63 · Çar 0,44 · Per 0,28;
// bu paylarla 0,17 · 0,17 · 0,17 · 0,13 (yanlılık ≈ 0). "Etkin gün": hafta 7 birimdir (haftalık hız ve Cuma–Cuma değerleri DEĞİŞMEZ), birimler günlere bu paylarla dağıtılır.
// Kullanıldığı yerler: gözlemler arası ara değer (estimateAt geçmiş, reachDate geçilmiş) ve ileri tahmin ufku (advAt). Hız kestirimi (fit, cleanCum, eğilim) ve geriye dönük model takvim günüyle kalır.
// Resmî tatil günleri ayrıca düşülmez (tatil günü, hafta gününün payını alır). forecast.py (etkin_gun) ile aynı sabitler ve aynı işlem sırası.
const HAFTA_GUN_SONU = [1.82, 3.08, 4.34, 5.6, 7, 7, 7], HAFTA_GUN_PAYI = [1.82, 1.26, 1.26, 1.26, 1.4, 0, 0];     // [0]=Pazartesi (EPOCH 1 Ocak 2024 Pazartesi'dir); gün SONU birikimi ve günün payı
function haftaKonumu(d){ const g = Math.floor(d), k = Math.floor(g/7), w = g - 7*k; return [k, HAFTA_GUN_SONU[w] + (d - g)*HAFTA_GUN_PAYI[(w+1)%7]]; }      // d. günün sonu; kesirli gün: sonraki günün payından
function etkinGun(a, b){ const x = haftaKonumu(a), y = haftaKonumu(b); return 7*(y[0]-x[0]) + (y[1]-x[1]); }                                               // a gününün sonundan b gününün sonuna etkin gün
// Ileri ilerleme: son 365 gun medyan hizi ile gecen yilin ayni takvim araliginin ilerlemesinin ortalamasi (temel), eğilim düzeltmesiyle.
// Geriye donuk test (hata gun): 30g %20, 90g %25, 180g %30 daha iyi (yalniz medyan180'e gore).
// Eğilim düzeltmesi (Kasım 2026): r = son 8 haftadaki (56 gün) gözlem aralığı hızlarının medyanı / geçen yılın aynı 8 haftasındaki medyan.
// Katsayı = 1 + 0,75*(r-1), [0,6; 1,4] ile sınırlı: önümüzdeki 56 günlük temel ilerleme bu katsayıyla düzeltilir, sonrasında yıllık hıza dönülür
// (düzeltme miktarı sabit kalır; tahmin zamanla artmaya devam eder). Medyan, tek seferlik seri atlamalarına ve kayıt kırılmalarına dayanıklıdır.
// Düzeltme yapılmaz (katsayı 1): geçen yılın penceresi ilk gözlemden önceyse, pencerelerden birinde 3'ten az aralık varsa ya da geçen yılın medyanı > 0 değilse.
// Geriye dönük test (Nisan 2025 – Kasım 2026, 81 il, her gözlemden; düzeltmesiz modele göre medyan hata): Eylül 2026'dan beri 1/4/9 haftada %45/%51/%67 azalır;
// tüm dönemde 9/13/26 haftada %14/%28/%13 azalır, 1/4 haftada %4/%6 artar. Ağırlık 0,5 tüm dönemde biraz daha iyiydi; son haftaların koşullarının
// sürmesine daha çok ağırlık vermek için 0,75 seçildi (Kasım 2026). Bu ağırlıkta en iyi düzeltme süresi 56 gündü.
// forecast.py (egilim_orani, advance) ile aynı formül ve aynı işlem sırası: Python ve JS ham tahmini bit-bit aynıdır.
const EGILIM_PENCERE = 56, EGILIM_AGIRLIK = 0.75, EGILIM_UFUK = 56, EGILIM_MIN = 0.6, EGILIM_MAKS = 1.4, EGILIM_EN_AZ_ARALIK = 3;
function egilimHizlari(o, a, b){ const r = []; for (let i=1;i<o.length;i++) if (o[i][0] > a && o[i][0] <= b && o[i][0] > o[i-1][0]) r.push((o[i][1]-o[i-1][1])/(o[i][0]-o[i-1][0])); return r; }
function egilimKatsayisi(o, T){
  if (T - 365 - EGILIM_PENCERE < o[0][0]) return 1;
  const med = a => { const b=[...a].sort((x,y)=>x-y); const m=b.length>>1; return b.length%2 ? b[m] : (b[m-1]+b[m])/2; };
  const simdi = egilimHizlari(o, T-EGILIM_PENCERE, T), gecen = egilimHizlari(o, T-365-EGILIM_PENCERE, T-365);
  if (simdi.length < EGILIM_EN_AZ_ARALIK || gecen.length < EGILIM_EN_AZ_ARALIK) return 1;
  const g = med(gecen); if (!(g > 0)) return 1;
  const r = Math.max(0, med(simdi)) / g;
  return Math.min(EGILIM_MAKS, Math.max(EGILIM_MIN, 1 + EGILIM_AGIRLIK*(r - 1)));
}
function advAt(s, f, h){      // h: takvim günü (son gözlemden beri); hesap etkin günle yapılır
  const c = cleanCum(s), T = f.last[0]; h = etkinGun(T, T + h);
  const temel = x => { const Y = atC(c,T) - atC(c,T-365), k = Math.floor(x/365), rem = x - 365*k; const seas = k*Y + atC(c, T-365+rem) - atC(c, T-365); return 0.5*f.slope*x + 0.5*seas; };
  const a = temel(h);
  return a + (egilimKatsayisi(s.obs.filter(x => x[0] <= T), T) - 1)*(h <= EGILIM_UFUK ? a : temel(EGILIM_UFUK));
}
function errDays(s, f, horizon){
  const base = Math.max(s.bterr || 0, f.rstd/f.slope || 0, 2);
  return Math.max(2, Math.round(base * Math.max(1, Math.abs(horizon)/60)));
}
function estimateAt(s, day){
  const o = s.obs;
  if (day < o[0][0]) return estimateBack(s, day);      // ilk kayıtlı gözlemden ÖNCE: geriye dönük tahmin (backEstimate ile aynı model; eskiden ilk gözleme sabitleniyordu)
  if (day <= o[o.length-1][0]){  // historical: interpolate observations
    let lo = o[0], hi = o[o.length-1];
    if (day <= o[0][0]) return {n: o[0][1], real: true};
    for (let i=1;i<o.length;i++){ if (o[i][0] >= day){ hi = o[i]; lo = o[i-1]; break; } }
    const te = etkinGun(lo[0], hi[0]), t = te > 0 ? etkinGun(lo[0], day)/te : (day >= hi[0] ? 1 : 0);      // ara değer etkin günle: hafta sonu ilerleme sayılmaz
    return {n: lo[1] + t*(hi[1]-lo[1]), real: true};
  }
  const f = fit(s, o[o.length-1][0]);
  const adv = advAt(s, f, day - o[o.length-1][0]);
  return {n: skipAdvance(o[o.length-1][1], adv, EXCL), real: false, f, err: errDays(s, f, day - o[o.length-1][0])};
}
// Kayıt öncesi plaka: ilk gözlemin ilk 365 gündeki medyan hızı ile ertesi yılın aynı takvim aralığının ilerlemesinin karışımı, geriye doğru.
function backAdv(s, c, rate0, h){
  const F = s.obs[0][0], Y = atC(c,F+365) - atC(c,F), k = Math.floor(h/365), rem = h - 365*k;
  const seas = k*Y + atC(c,F+365) - atC(c,F+365-rem);
  return 0.5*rate0*h + 0.5*seas;
}
// Geriye dönük modelin hızı: ilk gözlemden sonraki ilk 365 gündeki ardışık aralık hızlarının medyanı (sıra/gün). backEstimate (plaka -> tarih) ve estimateBack (tarih -> plaka) AYNI hızı kullanır.
function backRate0(s){
  if (s._r0 !== undefined) return s._r0;
  const o = s.obs, F = o[0][0], rates = []; for (let i=1;i<o.length && o[i][0] <= F+365;i++){ const dt=o[i][0]-o[i-1][0]; if (dt>0) rates.push((o[i][1]-o[i-1][1])/dt); }
  const med = a => { const b=[...a].sort((x,y)=>x-y); const m=b.length>>1; return b.length%2 ? b[m] : (b[m-1]+b[m])/2; };
  return s._r0 = Math.max(rates.length ? med(rates) : 0, 0.01);
}
// ---- Tarihsel referanslarla KALİBRASYON (yalnızca assets/tarihsel-referanslar.js'te kaydı olan il; şimdilik Ankara: iki referans) ---------------------------------------------------------------------
// Referans: gözlem verisinden AYRI, kullanıcı bildirimli, resmî olmayan noktalar. Çapalar ilk gözlemden uzaklığa (h = F − gün) göre sıralanır; g(h) = backAdv model eğrisidir (mevsimsel şekli verir).
//   İlk gözlem ile en yakın çapa (h1) arasında: A(h) = g(h) · (1 − (1 − κ)·h/h1),  κ = (n0 − n1)/g(h1).   A(0) = 0 (ilk gözlemde süreklilik: sıçrama yok), A(h1) = n0 − n1.
//     Düzeltme ilk gözlemden uzaklaştıkça artar: ilk gözlem yakınında model zaten doğrudur (Ankara hold-out'ta ±8 gün); tek katsayılı ölçek bunu bozardı.
//   Çapalar arasında (h_i, h_{i+1}): A(h) = A(h_i) + κ_i · (g(h) − g(h_i)),  κ_i = (a_{i+1} − a_i)/(g(h_{i+1}) − g(h_i)),  a_i = n0 − n_i: her çapadan tam geçer, mevsimsel şekil g'den gelir.
//   En eski çapadan önce: o çapadan sonraki ilk yılın ortalama hızıyla (rR) doğrusal geriye gidilir (süreklilik korunur).
// Tek çapada monotonluk bozulursa (olağan dışı veri) tek katsayılı ölçeğe düşülür; birden çok çapada bozulursa kalibrasyon uygulanmaz (kalibresiz model).
function tarihselReferanslar(s){ const r = (typeof PlakaReferanslar !== "undefined") ? PlakaReferanslar[s.kod] : null; return r && r.length ? r : []; }
function tarihselReferans(s){ const r = tarihselReferanslar(s); return r.length ? r[0] : null; }
function kalibrasyon(s){
  if (s._kal !== undefined) return s._kal;
  s._kal = null; const refler = tarihselReferanslar(s); if (!refler.length) return null;
  const o = s.obs, F = o[0][0], n0 = o[0][1], c = cleanCum(s), rate0 = backRate0(s), g = h => backAdv(s, c, rate0, h), caps = [];
  for (const r of refler){
    const m = /^(\d\d) ([A-Z]{3}) (\d{3})$/.exec(r.plaka); if (!m || +m[1] !== s.kod) return null;
    const R = toDay(r.tarih), nR = toN(m[2], +m[3]), H = F - R; if (nR == null || !(H > 0) || !(nR < n0)) return null;
    caps.push({r, R, nR, H, a: n0 - nR, taban: 2 * (r.tarihBelirsizligiGun || 30)});
  }
  caps.sort((x, y) => x.H - y.H); for (let i = 1; i < caps.length; i++) if (!(caps[i].H > caps[i-1].H && caps[i].a > caps[i-1].a)) return null;      // çapalar zaman sırasıyla artan ilerleme vermeli
  const kap = []; for (let i = 0; i < caps.length; i++){
    const g0 = i ? g(caps[i-1].H) : 0, d = g(caps[i].H) - g0, kx = ((caps[i].a) - (i ? caps[i-1].a : 0)) / d; if (!(d > 0) || !(kx > 0) || !isFinite(kx)) return null; kap.push(kx);
  }
  const H1 = caps[0].H, Hmax = caps[caps.length-1].H;
  let A = h => {
    if (h <= H1) return g(h) * (1 - (1 - kap[0]) * h / H1);
    let i = 1; while (i < caps.length - 1 && h > caps[i].H) i++;
    return caps[i-1].a + kap[i] * (g(h) - g(caps[i-1].H));
  }, mono = true;
  for (let h = 1; h <= Hmax; h++) if (!(A(h) > A(h - 1))) { mono = false; break; }
  if (!mono){ if (caps.length > 1) return null; A = h => g(h) * kap[0]; }
  const rR = Hmax > 365 ? (A(Hmax) - A(Hmax - 365)) / 365 : A(Hmax) / Hmax;
  return s._kal = {r: caps[caps.length-1].r, refler: caps.slice().reverse().map(x => x.r), caps, R: caps[caps.length-1].R, nR: caps[caps.length-1].nR, H: Hmax, kappa: kap[0], mono, A, rR, taban: caps[caps.length-1].taban};
}
// Kullanıcıya gösterilen referans özeti (eskiden yeniye): "06 BYS 922, yaklaşık 1 Haziran 2020; 06 DDA 690, 1 Temmuz 2022"
function referansOzet(refler){ return refler.map(r => r.plaka + ", " + (r.tarihKesinligi === "yaklaşık" ? "yaklaşık " : "") + trTarihGun(toDay(r.tarih))).join("; "); }
// Geriye dönük göreli belirsizlik oranı: ±%25 (≤ 1 yıl), 1 yıldan sonra yılda +%5, en çok %50 (tarih aracı ve kalibre hata aynı kuralı kullanır).
function geriOran(d){ return Math.min(0.5, 0.25 + 0.05 * Math.max(0, d - 365) / 365); }
// Kalibre belirsizlik (gün): en yakın çapaya uzaklığa göre. İlk gözlem kesin (min ±10); referanslar yaklaşık/belgesiz ve az sayıda olduğundan çapa yakınında bile en az 2×tarih belirsizliği + uzaklık payı: aşırı kesinlik üretilmez.
function kalibreHata(k, h){
  const yakin = Math.min(...k.caps.map(cp => cp.taban + Math.round(geriOran(Math.abs(h - cp.H)) * Math.abs(h - cp.H))));
  return h > k.H ? yakin : Math.min(Math.max(10, Math.round(geriOran(h) * h)), yakin);
}
function backAdvKal(s, h){
  const k = kalibrasyon(s); if (!k) return backAdv(s, cleanCum(s), backRate0(s), h);
  return h <= k.H ? k.A(h) : k.A(k.H) + k.rR * (h - k.H);
}
// Tarih -> plaka (ilk gözlemden önce): backEstimate'in tam tersi; n = ilk gözlem - ilerleme(h). h büyüdükçe n kesin azalır. Sonuç yuvarlanmamış ham sıradır (invN yuvarlar; n < 1 ise geçerli plaka yoktur).
function estimateBack(s, day){
  const o = s.obs, h = o[0][0] - day, k = kalibrasyon(s), r = {n: o[0][1] - backAdvKal(s, h), real: false, back: true, h};
  if (k) { r.kalibre = h <= k.H ? "ara" : "once"; r.err = kalibreHata(k, h); r.ref = k.r; r.refler = k.refler; }
  return r;
}
// Geriye dönük TARİH tahmininin MODEL alt tarih sınırı (yalnızca bu araçta uygulanan bir kural): 1 Şubat 2018'den önceki tarihler için tahmin üretilmez. Bu tarih, üç harf–üç rakam plakaların hiçbir ilde fiilen dağıtılmaya başladığı gün olarak SUNULMAZ ve hiçbir ilin gerçek başlangıç serisi/tarihi anlamına gelmez.
const GERI_SINIR_ISO = "2018-02-01", GERI_SINIR_GUN = toDay(GERI_SINIR_ISO);
// Hedef plaka aracı: modelin geriye hesapladığı tarih bu model sınırından önceye düşüyorsa tarih verilmez (tarih aracıyla aynı kural).
const GERI_SINIR_HEDEF_MESAJI = "Bu plaka için tarih tahmini üretilemiyor: modelin hesapladığı tarih, bu aracın tahmin ürettiği alt tarih sınırından (1 Şubat 2018) önceye düşüyor. Bu, modelin uyguladığı bir sınırdır; plakanın o tarihte verilmediği anlamına gelmez.";
// Hedef aracı (ana sayfa ve il sayfası ortak): üç harften sonra 1–2 rakam yazıldıysa numaranın nasıl okunduğunu söyleyen not; üç rakamlı ya da rakamsız girişte null.
// İki rakamda ek cümle: "34 ABC 55" gibi üç harf + iki rakamlı plakalar ayrı bir biçimdir, araç onları hesaplamaz (girdi 055 olarak okunur).
function kisaRakamNotu(kodTxt, let3, rakam) {
  if (!rakam || rakam.length >= 3) return null;
  return rakam + ", " + String(+rakam).padStart(3, "0") + " olarak okundu." + (rakam.length === 2 ? " Üç harf + iki rakamlı plakalar (" + kodTxt + " " + let3 + " " + rakam + ") hesaplanmaz." : "");
}
function backEstimate(s, targetN){
  const o = s.obs, F = o[0][0], dist = o[0][1] - targetN, c = cleanCum(s);
  const rate0 = backRate0(s);
  let hi = Math.max(1, dist/rate0); while (backAdvKal(s,hi) < dist && hi < 80000) hi *= 2;
  let lo = 0; for (let i=0;i<60;i++){ const m=(lo+hi)/2; if (backAdvKal(s,m) < dist) lo=m; else hi=m; }
  const h = Math.round(hi), k = kalibrasyon(s);
  const r = {passed:true, back:true, day: F - h, err: Math.max(7, Math.round(0.15*h)), back_h: h, first: o[0]};
  if (k) { r.kalibre = h <= k.H ? "ara" : "once"; r.err = kalibreHata(k, h); r.ref = k.r; r.refler = k.refler; }      // referanslı il: tarih aracıyla AYNI kalibre eğri ve belirsizlik
  return r;
}
function reachDate(s, targetN){
  const o = s.obs; const last = o[o.length-1];
  if (targetN <= last[1]){  // passed: find crossing in history
    for (let i=0;i<o.length;i++){ if (o[i][1] >= targetN){ if (i===0) return targetN === o[0][1] ? {passed:true, day:o[0][0]} : backEstimate(s, targetN); const lo=o[i-1], hi=o[i]; const x=(targetN-lo[1])/(hi[1]-lo[1])*etkinGun(lo[0], hi[0]); let g=lo[0]+1; while (g < hi[0] && etkinGun(lo[0], g) < x - 1e-9) g++; return {passed:true, day: g}; } }      // plakanın verildiği gün: etkin ilerlemenin hedefe ulaştığı ilk gün (hafta sonuna düşmez)
  }
  const exLab = inExcl(targetN, EXCL);
  if (exLab) return {excluded: exLab};
  const f = fit(s, last[0]);
  if (f.slope <= 0) return {never:true};
  const dist = (targetN - last[1]) - exclOverlap(last[1], targetN, EXCL);
  let hi = Math.max(1, dist/f.slope);
  while (advAt(s, f, hi) < dist && hi < 80000) hi *= 2;
  if (advAt(s, f, hi) < dist) return {never:true};
  let lo = 0;
  for (let i=0;i<60;i++){ const m=(lo+hi)/2; if (advAt(s, f, m) < dist) lo=m; else hi=m; }
  const d = last[0] + hi;      // hedefe ulaşılan an (kesirli takvim günü); gün = o anı içeren gün (advAt hafta sonunda düz olduğundan hafta sonuna düşmez)
  return {passed:false, day: Math.ceil(d - 1e-6), err: errDays(s, f, d - last[0]), f, atlanan: Math.round(exclOverlap(last[1], targetN, EXCL)/1000)};
}

// Türkiye yerel takvim günü (UTC+3, yaz saati yok; tarayıcı saat diliminden bağımsız).
const TR_KAYMA_MS = 3*3600*1000;
const trBugunGun = (now = Date.now()) => Math.floor((now + TR_KAYMA_MS - EPOCH)/DAY);
const trBugunIso = (now = Date.now()) => new Date(now + TR_KAYMA_MS).toISOString().slice(0,10);
// "Güncel tahmin"in referans günü: Türkiye yerel tarihinin en yakın önceki İŞ GÜNÜ. Cumartesi, Pazar ve tam gün resmî tatilde değer değişmez
// (arife/yarım günler iş günü sayılır). Takvim: assets/takvim.js (is_gunu.py'den üretilen PlakaTakvim); tahmin hesabının kendisi değişmez, yalnızca "hangi gün" seçilir.
// Takvim yüklenemezse ya da yıl kapsam dışındaysa yalnızca hafta sonu kuralı uygulanır ve kapsamDisi=true döner (sessizce doğru kabul edilmez).
function trReferansGun(now = Date.now()){
  let gun = trBugunGun(now);
  const T = (typeof PlakaTakvim !== "undefined") ? PlakaTakvim : null, yil = new Date(EPOCH + gun*DAY).getUTCFullYear();
  const kapsamDisi = !T || yil < T.ilkYil || yil > T.sonYil, tatil = T ? T.tatiller : [];
  const isGunu = g => { const d = new Date(EPOCH + g*DAY), w = d.getUTCDay(); return w !== 0 && w !== 6 && tatil.indexOf(d.toISOString().slice(0,10)) < 0; };
  while (!isGunu(gun)) gun--;
  return {gun, iso: new Date(EPOCH + gun*DAY).toISOString().slice(0,10), kapsamDisi};
}

// Türkçe uzun tarih ("30 Ekim 2026"): gün numarası (EPOCH'tan beri) -> metin. Ana sayfa kartları, il sayfası ve araç ortak kullanır.
const AYLAR_TR = ["Ocak","Şubat","Mart","Nisan","Mayıs","Haziran","Temmuz","Ağustos","Eylül","Ekim","Kasım","Aralık"];
const trTarihGun = day => { const x = new Date(EPOCH + day*DAY); return x.getUTCDate() + " " + AYLAR_TR[x.getUTCMonth()] + " " + x.getUTCFullYear(); };
// Bir ilin verilen takvim gününe ait tahmini serisi (kullanıcının "atlanacak seriler" seçimi etkilemez: EXCL geçici olarak boşaltılır).
// Ana sayfa kartları ve il sayfasındaki büyük tahmin AYNI fonksiyonu kullanır; null: alfabe dışı.
// gozlem: gün son kayıtlı gözlem günüyse (gözlem günü, ardından gelen hafta sonu/tatil: referans gün ilerlemez) değer tahmin değil gözlemin kendisidir; etiket buna göre yazılır.
function guncelSeriBilgisi(s, gun){
  const eski = EXCL; EXCL = [];
  try {
    const n = estimateAt(s, gun).n, iv = invN(n); if (!iv) return null;
    const kod = String(s.kod).padStart(2,"0");
    return {n, seri: kod + " " + iv.let, plaka: kod + " " + iv.let + " " + String(iv.num).padStart(3,"0"), grup: iv.let[0], tarih: trTarihGun(gun), gozlem: gun === s.obs[s.obs.length-1][0]};
  } finally { EXCL = eski; }
}
