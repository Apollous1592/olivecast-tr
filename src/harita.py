"""
Etkilesimli ilce haritasi: docs/harita/index.html (tek dosya; veri gomulu, Leaflet cdnjs'den).

Her ilce icin: uretim tahmini ve P5-P95 araligi, verim, son bilinen uretim ve degisim, 2004'ten beri uretim gecmisi,
tahmini yukari/asagi ceken etken gruplari (aciklama_<yil>.csv) ve TUIK kalibrasyon etkisi. Sinirlar:
data/geo/ilce_sinirlari.geojson (geoBoundaries / OpenStreetMap, ODbL 1.0; src/harita_sinirlar.py).

  python src/harita.py          # model_tahmin.py sonunda da cagrilir
"""
import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
M = ROOT / "data/model"
CIKTI = ROOT / "docs/harita/index.html"
GRUPLAR = ["Geçmiş verim (var/yok yılı)", "Ağaç sayısı, trend, il", "Önceki yaz–sonbahar", "Kış", "Çiçeklenme",
           "Yaz–sonbahar", "TÜİK kalibrasyonu"]


def yuvarla(x, n=1):
    return None if pd.isna(x) else round(float(x), n)


def veri():
    durum = json.loads((M / "tahmin_durumu.json").read_text(encoding="utf-8"))
    long = pd.read_csv(ROOT / "data/processed/olive_long.csv")
    long = long[long.tur.isin(["yaglik", "sofralik"])]
    gecmis = long[long.gosterge == "uretim_ton"].groupby(["kod", "yil"]).deger.sum().unstack(fill_value=None)
    il_ozet = pd.read_csv(M / "tahmin_il_ozet.csv")
    yillar, ilce, il = [], {}, {}
    for o in durum["ozet"]:
        Y = int(o["yil"])
        f = M / f"tahmin_ilce_{Y}.csv"
        if not f.exists():
            continue
        T = pd.read_csv(f)
        A = pd.read_csv(M / f"aciklama_{Y}.csv") if (M / f"aciklama_{Y}.csv").exists() else pd.DataFrame()
        A = A.set_index("birim_id") if len(A) else A
        yillar.append(dict(yil=Y, kesim=o["kesim"], toplam=o["uretim_ton"], alt=o["uretim_alt_ton"],
                           ust=o["uretim_ust_ton"], tuik=o.get("tuik_kalibrasyon", "yok")))
        for r in T.itertuples():
            k = str(int(r.kod))
            e = ilce.setdefault(k, {"il": r.il, "ilce": r.ilce, "birlesik": bool(r.birlesik_birim), "t": {},
                                    "g": {str(y): yuvarla(v, 0) for y, v in gecmis.loc[r.kod].items()
                                          if pd.notna(v)} if r.kod in gecmis.index else {}})
            d = dict(u=yuvarla(r.uretim_tahmin_ton, 0), a=yuvarla(r.uretim_alt_ton, 0), b=yuvarla(r.uretim_ust_ton, 0),
                     v=yuvarla(r.verim_tahmin_kg, 1), s=yuvarla(r.son_uretim_ton, 0), sy=int(r.son_veri_yili),
                     d=yuvarla(r.degisim_pct, 0))
            if len(A) and r.birim_id in A.index:
                x = A.loc[r.birim_id]
                d["x"] = dict(taban=yuvarla(x.taban_kg), k={g: yuvarla(x[g], 2) for g in GRUPLAR if g in x},
                              art=x.artiran if isinstance(x.artiran, str) else "",
                              az=x.azaltan if isinstance(x.azaltan, str) else "")
            e["t"][str(Y)] = d
        for r in il_ozet[il_ozet.yil == Y].itertuples():
            il.setdefault(r.il, {})[str(Y)] = dict(u=int(r.uretim_tahmin_ton), a=int(r.uretim_alt_ton),
                                                    b=int(r.uretim_ust_ton))
    ozet = json.loads((M / "dogrulama_ozeti.json").read_text(encoding="utf-8")) \
        if (M / "dogrulama_ozeti.json").exists() else []
    sinir = json.loads((ROOT / "data/geo/ilce_sinirlari.geojson").read_text(encoding="utf-8"))
    sinir["zemin"] = json.loads((ROOT / "data/geo/il_sinirlari.geojson").read_text(encoding="utf-8"))
    return dict(tarih=durum["tarih"], yillar=yillar, ilce=ilce, il=il, dogrulama=ozet), sinir


SAYFA = r"""<!doctype html>
<html lang="tr">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>OliveCast-TR Harita</title>
<link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/leaflet.min.css">
<script src="https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/leaflet.min.js"></script>
<style>
:root{--bg:#f7f6f2;--yuzey:#ffffff;--metin:#1f2421;--soluk:#5f6661;--cizgi:#dcdad3;--vurgu:#4d6b2f;
--arti:#3f7d3a;--eksi:#b5473a;--notr:#c9c6bd;--golge:0 1px 3px rgba(0,0,0,.08);--zemin:#ebe9e2;--zeminCizgi:#ffffff;--deniz:#dfe7ea}
@media (prefers-color-scheme: dark){:root:not([data-theme="light"]){--bg:#151816;--yuzey:#1e2320;--metin:#e7e9e4;
--soluk:#a3aaa4;--cizgi:#343a36;--vurgu:#a9c97f;--arti:#7fbf74;--eksi:#e2806f;--notr:#4a504c;--golge:none;--zemin:#2a302c;--zeminCizgi:#1e2320;--deniz:#18201f}}
:root[data-theme="dark"]{--bg:#151816;--yuzey:#1e2320;--metin:#e7e9e4;--soluk:#a3aaa4;--cizgi:#343a36;--vurgu:#a9c97f;
--arti:#7fbf74;--eksi:#e2806f;--notr:#4a504c;--golge:none;--zemin:#2a302c;--zeminCizgi:#1e2320;--deniz:#18201f}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--metin);font:15px/1.5 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}
header{padding:16px 20px 8px;max-width:1280px;margin:0 auto}
h1{font-size:22px;margin:0 0 2px}
.alt{color:var(--soluk);font-size:13px}
.kontroller{display:flex;flex-wrap:wrap;gap:8px;margin:12px 0 4px}
.grup{display:inline-flex;border:1px solid var(--cizgi);border-radius:8px;overflow:hidden;background:var(--yuzey)}
.grup button{border:0;background:transparent;color:var(--metin);padding:6px 12px;font:inherit;font-size:14px;cursor:pointer}
.grup button[aria-pressed="true"]{background:var(--vurgu);color:var(--yuzey)}
main{display:grid;grid-template-columns:minmax(0,1fr) 380px;gap:16px;max-width:1280px;margin:0 auto;padding:8px 20px 24px}
#harita{height:600px;border-radius:10px;border:1px solid var(--cizgi);background:var(--deniz)}
.leaflet-container{background:var(--deniz)}
.kpi b.kucuk{font-size:16px}
.panel{background:var(--yuzey);border:1px solid var(--cizgi);border-radius:10px;padding:16px;box-shadow:var(--golge)}
.panel h2{font-size:18px;margin:0}
.kpi{display:grid;grid-template-columns:1fr 1fr;gap:10px;margin:12px 0}
.kpi div{border:1px solid var(--cizgi);border-radius:8px;padding:8px 10px}
.kpi b{display:block;font-size:20px}
.kpi span{color:var(--soluk);font-size:12px}
h3{font-size:14px;margin:16px 0 6px;color:var(--soluk);font-weight:600}
svg text{fill:var(--soluk);font-size:10px}
.cubuk{display:grid;grid-template-columns:150px 1fr 48px;align-items:center;gap:6px;font-size:13px;margin:3px 0}
.cubuk .yol{position:relative;height:12px;background:var(--bg);border-radius:3px}
.cubuk .yol i{position:absolute;top:0;height:12px;border-radius:3px}
.cubuk .yol .orta{position:absolute;left:50%;top:-2px;width:1px;height:16px;background:var(--cizgi)}
.cubuk em{font-style:normal;text-align:right;font-variant-numeric:tabular-nums}
.not{font-size:12px;color:var(--soluk);margin-top:8px}
table{width:100%;border-collapse:collapse;font-size:13px;font-variant-numeric:tabular-nums}
th,td{text-align:left;padding:5px 6px;border-bottom:1px solid var(--cizgi)}
td.s,th.s{text-align:right}
.tablo{max-width:1280px;margin:0 auto;padding:0 20px 32px}
@media (max-width:900px){.lejant{font-size:11px;padding:6px 8px}}
.lejant{background:var(--yuzey);color:var(--metin);padding:8px 10px;border-radius:8px;border:1px solid var(--cizgi);font-size:12px;line-height:1.4}
.lejant i{display:inline-block;width:14px;height:10px;margin-right:6px;vertical-align:middle}
.leaflet-container{font:inherit}
@media (max-width:900px){main{grid-template-columns:1fr;padding:8px 16px 16px}#harita{height:420px}header,.tablo{padding-left:16px;padding-right:16px}
.cubuk{grid-template-columns:120px 1fr 44px}}
</style>
</head>
<body>
<header>
  <h1>OliveCast-TR: ilçe bazında zeytin üretim tahmini</h1>
  <div class="alt" id="altbaslik"></div>
  <div class="kontroller">
    <div class="grup" id="yilSec" role="group" aria-label="Hasat yılı"></div>
    <div class="grup" id="olcuSec" role="group" aria-label="Gösterilen değer">
      <button data-o="u" aria-pressed="true">Üretim (t)</button>
      <button data-o="d" aria-pressed="false">Değişim %</button>
      <button data-o="v" aria-pressed="false">Verim (kg/ağaç)</button>
    </div>
  </div>
</header>
<main>
  <div id="harita" role="region" aria-label="İlçe haritası"></div>
  <section class="panel" id="panel" aria-live="polite"></section>
</main>
<div class="tablo"><div class="panel"><h2 id="ilBaslik">İl toplamları</h2><table id="ilTablo"></table>
<p class="not">Aralık: P5–P95 (geçmiş yıllarda gerçek değer 14 yılın 11'inde aralıkta kaldı). İlçe tahmini birim tahmininden
türetilir; birleşik birimlerde üretim ağaç sayısı payıyla dağıtılır. Sınırlar: geoBoundaries, © OpenStreetMap katkıcıları (ilçe: ODbL 1.0; il: CC BY-SA 2.0).
Yöntem: docs/Yontem.md.</p></div></div>
<script>
const VERI = __VERI__;
const SINIR = __SINIR__;
const fmt = (x, n=0) => x == null ? "–" : x.toLocaleString("tr-TR", {maximumFractionDigits:n, minimumFractionDigits:n});
const mt = x => x == null ? "–" : (x >= 1e6 ? fmt(x/1e6, 2) + " Mt" : fmt(x/1e3, 1) + " bin t");
const aralik = (a, b) => a == null || b == null ? "–" : (a >= 1e6 ? `${fmt(a/1e6,2)}–${fmt(b/1e6,2)} Mt`
  : b < 1e6 ? `${fmt(a/1e3,1)}–${fmt(b/1e3,1)} bin t` : `${mt(a)} – ${mt(b)}`);
let yil = String(VERI.yillar[0].yil), olcu = "u", secili = null, katman;

function stil(){ const c = getComputedStyle(document.documentElement);
  return k => c.getPropertyValue(k).trim(); }
const AY = ["#eef3e6","#cfe0b6","#a9c97f","#7fae52","#58903a","#3c6f2a","#25501d"];
const FARK = ["#b5473a","#d9897c","#efc7bf","#ebe8e0","#c6dfb9","#8cc07d","#3f7d3a"];
function renk(e){
  const t = e.t[yil]; if(!t) return "transparent";
  if(olcu === "d"){ if(t.d == null) return "#bbb";
    const s = [-60,-30,-10,10,30,60]; let i = 0; while(i < s.length && t.d > s[i]) i++; return FARK[i]; }
  const v = olcu === "u" ? t.u : t.v; if(v == null) return "#bbb";
  const s = olcu === "u" ? [2000,5000,10000,20000,40000,80000] : [8,12,16,20,25,30];
  let i = 0; while(i < s.length && v > s[i]) i++; return AY[i];
}
function lejant(){
  const s = olcu === "d" ? ["< −60","−60…−30","−30…−10","±10","10…30","30…60","> 60"]
    : olcu === "u" ? ["< 2","2–5","5–10","10–20","20–40","40–80","> 80"] : ["< 8","8–12","12–16","16–20","20–25","25–30","> 30"];
  const b = olcu === "d" ? "Geçen yıla göre %" : olcu === "u" ? "Üretim (bin ton)" : "Verim (kg/ağaç)";
  const p = olcu === "d" ? FARK : AY;
  return `<b>${b}</b><br>` + s.map((t,i)=>`<i style="background:${p[i]}"></i>${t}`).join("<br>");
}
const harita = L.map("harita", {zoomSnap:0.25, attributionControl:true}).setView([38.6, 31.5], 6);
harita.attributionControl.setPrefix(false).addAttribution("Sınırlar: geoBoundaries, © OpenStreetMap katkıcıları");
L.geoJSON(SINIR.zemin, {interactive:false, style: () => ({fillColor:"var(--zemin)", fillOpacity:1, color:"var(--zeminCizgi)", weight:.8})}).addTo(harita);
const leg = L.control({position:"bottomleft"}); leg.onAdd = () => { const d = L.DomUtil.create("div","lejant"); d.id="lejant"; return d; }; leg.addTo(harita);

function ciz(){
  if(katman) katman.remove();
  katman = L.geoJSON(SINIR, {
    style: f => { const e = VERI.ilce[f.properties.kod]; const s = secili === String(f.properties.kod);
      return {fillColor: e ? renk(e) : "#ccc", fillOpacity:.85, color: s ? "#111" : "#ffffff", weight: s ? 2.5 : .6}; },
    onEachFeature: (f, l) => { const e = VERI.ilce[f.properties.kod]; if(!e) return; const t = e.t[yil] || {};
      l.bindTooltip(`<b>${e.ilce}</b> (${e.il})<br>${mt(t.u)} · ${t.d == null ? "" : (t.d > 0 ? "+" : "") + fmt(t.d) + "%"}`, {sticky:true});
      l.on("click", () => { secili = String(f.properties.kod); panel(); ciz(); }); }
  }).addTo(harita);
  if(!ciz.ilk){ harita.fitBounds(katman.getBounds(), {padding:[10,10]}); ciz.ilk = true; }
  document.getElementById("lejant").innerHTML = lejant();
}

function gecmisSvg(e){
  const g = Object.entries(e.g).map(([y,v]) => [+y, v]).sort((a,b)=>a[0]-b[0]);
  const t = e.t[yil]; if(t) g.push([+yil, t.u, t.a, t.b]);
  const W = 340, H = 130, p = 22, sag = 14, mx = Math.max(...g.map(x => x[3] || x[1] || 0)) || 1;
  const bw = (W - p - sag) / g.length;
  const yy = v => H - 16 - (v / mx) * (H - 26);
  let s = `<svg viewBox="0 0 ${W} ${H}" width="100%" role="img" aria-label="Üretim geçmişi ve tahmin">`;
  g.forEach((x,i) => { const tahmin = x.length > 2; const X = p + i*bw;
    s += `<rect x="${X+1}" y="${yy(x[1]||0)}" width="${bw-2}" height="${H-16-yy(x[1]||0)}" rx="1"
      fill="${tahmin ? "var(--vurgu)" : "var(--notr)"}"><title>${x[0]}: ${fmt(x[1])} t${tahmin ? " (tahmin)" : ""}</title></rect>`;
    if(tahmin && x[2] != null) s += `<line x1="${X+bw/2}" x2="${X+bw/2}" y1="${yy(x[3])}" y2="${yy(x[2])}" stroke="var(--metin)" stroke-width="1.5"/>`;
    const sonGercek = !tahmin && i === g.length - 2 && g[g.length-1].length > 2;
    if((x[0] % 5 === 0 && !sonGercek) || tahmin) s += `<text x="${X+bw/2}" y="${H-3}" text-anchor="middle">${x[0]}</text>`; });
  s += `<text x="0" y="10">${mt(mx)}</text></svg>`;
  return s;
}
function aciklamaHtml(x){
  if(!x) return '<p class="not">Bu birim için açıklama yok.</p>';
  const k = Object.entries(x.k).filter(([,v]) => v != null);
  const m = Math.max(1, ...k.map(([,v]) => Math.abs(v)));
  let h = `<p class="not" style="margin-top:0">Taban (model ortalaması): ${fmt(x.taban,1)} kg/ağaç. Çubuklar etken gruplarının katkısı (kg/ağaç).</p>`;
  k.forEach(([g,v]) => { const w = Math.abs(v)/m*50; const sol = v < 0 ? 50 - w : 50;
    h += `<div class="cubuk"><span>${g}</span><span class="yol"><span class="orta"></span><i style="left:${sol}%;width:${w}%;background:${v<0?"var(--eksi)":"var(--arti)"}"></i></span><em>${v>0?"+":""}${fmt(v,1)}</em></div>`; });
  if(x.art) h += `<p class="not"><b>Yukarı çekenler:</b> ${x.art}</p>`;
  if(x.az) h += `<p class="not"><b>Aşağı çekenler:</b> ${x.az}</p>`;
  return h;
}
function panel(){
  const P = document.getElementById("panel");
  if(!secili || !VERI.ilce[secili]){ const y = VERI.yillar.find(z => String(z.yil) === yil);
    P.innerHTML = `<h2>${yil} hasadı, 17 il</h2><div class="kpi"><div><b>${mt(y.toplam)}</b><span>Üretim tahmini</span></div>
      <div><b class="kucuk">${aralik(y.alt, y.ust)}</b><span>Aralık (P5–P95)</span></div></div>
      <p class="not">Tahmin tarihi: ${y.kesim}. TÜİK kalibrasyonu: ${y.tuik}.</p><p>Ayrıntı için haritada bir ilçeye tıklayın.</p>`; return; }
  const e = VERI.ilce[secili], t = e.t[yil] || {};
  P.innerHTML = `<h2>${e.ilce} <span class="alt">${e.il}</span></h2>
    <div class="kpi"><div><b>${mt(t.u)}</b><span>${yil} üretim tahmini</span></div>
    <div><b class="kucuk">${aralik(t.a, t.b)}</b><span>Aralık (P5–P95)</span></div>
    <div><b>${fmt(t.v,1)}</b><span>Verim, kg/ağaç</span></div>
    <div><b>${t.d == null ? "–" : (t.d>0?"+":"") + fmt(t.d) + "%"}</b><span>${t.sy} üretimine göre (${mt(t.s)})</span></div></div>
    <h3>Üretim geçmişi ve tahmin</h3>${gecmisSvg(e)}
    <h3>Tahmini ne belirliyor?</h3>${aciklamaHtml(t.x)}
    ${e.birlesik ? '<p class="not">Bu ilçe birleşik bir birimin parçası: verim birim için tahmin edilir, üretim ağaç payıyla dağıtılır.</p>' : ""}`;
}
function tablo(){
  const s = Object.entries(VERI.il).map(([il, v]) => [il, v[yil]]).filter(x => x[1]).sort((a,b) => b[1].u - a[1].u);
  document.getElementById("ilBaslik").textContent = `${yil} hasadı: il toplamları`;
  document.getElementById("ilTablo").innerHTML = "<tr><th>İl</th><th class=s>Tahmin</th><th class=s>Aralık (P5–P95)</th></tr>" +
    s.map(([il,v]) => `<tr><td>${il}</td><td class=s>${fmt(v.u)} t</td><td class=s>${fmt(v.a)} – ${fmt(v.b)}</td></tr>`).join("");
}
const ys = document.getElementById("yilSec");
VERI.yillar.forEach(y => { const b = document.createElement("button"); b.textContent = `${y.yil} hasadı`; b.dataset.y = y.yil;
  b.setAttribute("aria-pressed", String(y.yil) === yil); ys.appendChild(b); });
ys.onclick = ev => { const b = ev.target.closest("button"); if(!b) return; yil = b.dataset.y;
  ys.querySelectorAll("button").forEach(x => x.setAttribute("aria-pressed", x === b)); ciz(); panel(); tablo(); };
document.getElementById("olcuSec").onclick = ev => { const b = ev.target.closest("button"); if(!b) return; olcu = b.dataset.o;
  b.parentNode.querySelectorAll("button").forEach(x => x.setAttribute("aria-pressed", x === b)); ciz(); };
document.getElementById("altbaslik").textContent = `Güncelleme: ${VERI.tarih} · 17 il, 142 ilçe · model: XGBoost/HGB + TÜİK kalibrasyonu`;
ciz(); panel(); tablo();
</script>
</body>
</html>
"""


def main():
    v, s = veri()
    html = SAYFA.replace("__VERI__", json.dumps(v, ensure_ascii=False, separators=(",", ":"))) \
                .replace("__SINIR__", json.dumps(s, ensure_ascii=False, separators=(",", ":")))
    CIKTI.parent.mkdir(parents=True, exist_ok=True)
    CIKTI.write_text(html, encoding="utf-8")
    print(f"harita: {CIKTI.relative_to(ROOT)} ({len(html) / 1024:.0f} KB, {len(v['ilce'])} ilce)")


if __name__ == "__main__":
    main()
