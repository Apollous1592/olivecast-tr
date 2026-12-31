"""
Birim ve il bazinda tahmin aciklamasi: tahmini en cok yukari ve asagi ceken etkenler (SHAP) + TUIK kalibrasyon etkisi.

Kayitli operasyonel modellerden (data/model/egitilmis/<yil>_kesim<k>/) hesaplanir. XGBoost'un yerlesik TreeSHAP
katkilari (pred_contribs) kullanilir: her birimin tahmini = taban deger + ozellik katkilari (kg/agac). Topluluk
modelinde (HGB + XGB) katkilar XGBoost uyesine aittir; HGB icin yerlesik SHAP yoktur. Son tahmin, model tahmininin
TUIK kalibrasyon carpaniyla carpimidir; aradaki fark "TUIK kalibrasyonu" etkisi olarak raporlanir.

  python src/aciklama.py          # model_tahmin.py sonunda da cagrilir
Ciktilar: data/model/aciklama_<yil>.csv (birim), data/model/aciklama_ozet.md (Turkiye ve il)
"""
import json
import re
from pathlib import Path

import numpy as np
import pandas as pd
import xgboost as xgb

import model_kaydet as mk
import ozellik_uret as oz

ROOT = Path(__file__).resolve().parents[1]
M = ROOT / "data/model"

DONEM_AD = {"oyaz": "önceki yaz", "osonb": "önceki sonbahar", "o_eylul": "önceki Eylül", "o_aralik": "Aralık",
            "kis": "kış", "djf": "kış (Ara–Şub)", "subat": "Şubat", "mart": "Mart", "cicek": "çiçeklenme (Nis–May)",
            "mayis": "Mayıs", "yaz": "yaz", "agustos": "Ağustos", "sonb": "sonbahar", "eylul": "Eylül",
            "hidro": "su yılı"}
GRUP = {"oyaz": "Önceki yaz–sonbahar", "osonb": "Önceki yaz–sonbahar", "o_eylul": "Önceki yaz–sonbahar",
        "o_aralik": "Kış", "kis": "Kış", "djf": "Kış", "subat": "Kış", "mart": "Kış",
        "cicek": "Çiçeklenme", "mayis": "Çiçeklenme",
        "yaz": "Yaz–sonbahar", "agustos": "Yaz–sonbahar", "sonb": "Yaz–sonbahar", "eylul": "Yaz–sonbahar",
        "hidro": "Yaz–sonbahar"}
GRUPLAR = ["Geçmiş verim (var/yok yılı)", "Ağaç sayısı, trend, il", "Önceki yaz–sonbahar", "Kış", "Çiçeklenme",
           "Yaz–sonbahar"]
DEGISKEN_AD = {
    "sicak35": "35 °C üstü gün", "suacigi": "su açığı", "toprak": "toprak nemi", "yagis": "yağış", "alti7": "7 °C altı gün",
    "alti12": "12 °C altı gün", "tmin": "minimum sıcaklık", "don": "don günü", "t": "sıcaklık", "tmax": "maksimum sıcaklık",
    "sicak30": "30 °C üstü gün", "rad": "güneş radyasyonu", "gdd": "etkili sıcaklık (GDD)", "soguksaat": "soğuklama saati",
    "def": "su açığı (TerraClimate)", "soil": "toprak suyu", "pdsi": "PDSI kuraklık", "vpd": "buhar basıncı açığı",
    "vpdn": "buhar basıncı açığı", "aet": "gerçek ET", "ozgulnem": "özgül nem", "et": "evapotranspirasyon",
    "profil": "profil toprak nemi", "uzundalga": "uzun dalga radyasyon", "lstg": "gündüz yüzey sıcaklığı",
    "lstn": "gece yüzey sıcaklığı"}
OZEL = {"nao_djf": ("Kış", "kış NAO indeksi"), "ea_djf": ("Kış", "kış Doğu Atlantik indeksi"),
        "eawr_djf": ("Kış", "kış EA/WR indeksi"), "nino_osonb": ("Önceki yaz–sonbahar", "önceki sonbahar ENSO (Niño 3.4)"),
        "agac_log": ("Ağaç sayısı, trend, il", "meyve veren ağaç sayısı"), "yil": ("Ağaç sayısı, trend, il", "yıl (trend)"),
        "il_kod": ("Ağaç sayısı, trend, il", "il"), "ort3": ("Geçmiş verim (var/yok yılı)", "son 3 yılın ortalama verimi"),
        "il_lag1": ("Geçmiş verim (var/yok yılı)", "ilin son bilinen verimi"),
        "tr_lag1": ("Geçmiş verim (var/yok yılı)", "Türkiye'nin son bilinen verimi"),
        "lag1_ort3": ("Geçmiş verim (var/yok yılı)", "son verim / 3 yıl ortalaması")}


def etiket(f, Y, h):
    """(grup, okunur ad)"""
    if f in ("lag1", "lag2", "lag3"):
        yil = Y - h - int(f[-1]) + 1
        return "Geçmiş verim (var/yok yılı)", f"{yil} verimi"
    if f in OZEL:
        return OZEL[f]
    an = f.endswith("_an")
    taban = f[:-3] if an else f
    tanim = {a: (d, c) for a, d, c, _ in oz.OZELLIK}.get(taban)
    if tanim is None:
        return "Ağaç sayısı, trend, il", f
    donem, _ = tanim
    parca = taban.split("_", 1)
    if taban.startswith(("ndvi_", "nem_")):
        deg = "NDVI" if taban.startswith("ndvi") else "nem indeksi"
    elif taban.startswith("spei"):
        deg = taban.split("_")[0].upper()
    elif taban == "npp_onceki":
        deg = "net birincil üretim"
    else:
        deg = DEGISKEN_AD.get(parca[1] if len(parca) > 1 else parca[0], taban)
    ad = f"{DONEM_AD.get(donem, donem)} {deg}" + (" anomalisi" if an else "")
    return GRUP.get(donem, "Kış"), ad


def acikla(d):
    ms, meta = mk.yukle(d)
    xs = [m for m in ms if hasattr(m, "get_booster")]
    if not xs:
        return None, meta
    X = pd.read_csv(Path(d) / "girdi.csv")
    feats = meta["ozellikler"]
    c = xs[0].get_booster().predict(xgb.DMatrix(X[feats]), pred_contribs=True)
    return pd.DataFrame(c[:, :-1], columns=feats).assign(_taban=c[:, -1], birim_id=X.birim_id.values), meta


def yil_tablosu(Y, d):
    C, meta = acikla(d)
    if C is None:
        return None, meta
    k = meta["kesim"]
    h = 2 if k <= 4 else 1
    T = pd.read_csv(M / f"tahmin_{Y}.csv")
    et = {f: etiket(f, Y, h) for f in meta["ozellikler"]}
    satirlar = []
    for _, r in C.iterrows():
        katki = r[meta["ozellikler"]].astype(float)
        grup = katki.groupby(lambda f: et[f][0]).sum().reindex(GRUPLAR).fillna(0)
        en = katki.sort_values()
        arti = [f"{et[f][1]} ({v:+.1f})" for f, v in en[::-1].items() if v > 0.05][:3]
        eksi = [f"{et[f][1]} ({v:+.1f})" for f, v in en.items() if v < -0.05][:3]
        satirlar.append(dict(birim_id=r.birim_id, taban_kg=round(r._taban, 2), **{g: round(v, 2) for g, v in grup.items()},
                             artiran=", ".join(arti), azaltan=", ".join(eksi)))
    A = pd.DataFrame(satirlar)
    A = T[["birim_id", "il", "birim_adi", "verim_tahmin_kg", "agac_veren_son", "tuik_kalibrasyon_carpani"]].merge(A, on="birim_id")
    A["model_kg"] = (A.verim_tahmin_kg / A.tuik_kalibrasyon_carpani).round(2)
    A["TÜİK kalibrasyonu"] = (A.verim_tahmin_kg - A.model_kg).round(2)
    A["xgb_uyesi"] = len(meta["model_dosyalari"]) > 1
    A.insert(0, "yil", Y)
    A.to_csv(M / f"aciklama_{Y}.csv", index=False)
    return A, meta


def agirlikli(A, by=None):
    cols = ["taban_kg"] + GRUPLAR + ["TÜİK kalibrasyonu", "verim_tahmin_kg"]
    w = A.agac_veren_son.fillna(0)
    f = lambda g: pd.Series({c: np.average(g[c], weights=w.loc[g.index]) for c in cols})  # noqa: E731
    if not by:
        return f(A)
    return pd.DataFrame({k: f(g) for k, g in A.groupby(by)}).T


def aktif_modeller(m_dir):
    """Her hedef yil icin aktif (son) egitilmis model klasorunu secer."""
    secili = {}
    durum_f = m_dir / "tahmin_durumu.json"
    if durum_f.exists():
        durum = json.loads(durum_f.read_text(encoding="utf-8"))
        for o in durum.get("ozet", []):
            Y = int(o["yil"])
            k = o.get("kesim_no")
            if k is not None:
                d = m_dir / "egitilmis" / f"{Y}_kesim{k}"
                if d.is_dir() and (m_dir / f"tahmin_{Y}.csv").exists():
                    secili[Y] = d
    yedek = {}
    for d in m_dir.glob("egitilmis/*_kesim*"):
        m = re.fullmatch(r"(\d+)_kesim(-?\d+)", d.name)
        if not m or not d.is_dir():
            continue
        Y, k = int(m.group(1)), int(m.group(2))
        if Y in secili or not (m_dir / f"tahmin_{Y}.csv").exists() or not (d / "meta.json").exists():
            continue
        meta = json.loads((d / "meta.json").read_text(encoding="utf-8"))
        anahtar = (meta.get("tahmin_tarihi", ""), k)
        if Y not in yedek or anahtar > yedek[Y][0]:
            yedek[Y] = (anahtar, d)
    for Y, (_, d) in yedek.items():
        secili[Y] = d
    return sorted(secili.items())


def main():
    parts = ["# Tahmin açıklaması", "",
             "Her birimin tahmini = **taban** (modelin ortalama verimi) + **etken katkıları** (kg/ağaç, XGBoost TreeSHAP) "
             "+ **TÜİK kalibrasyonu**. Pozitif değer tahmini yukarı, negatif aşağı çeker. Türkiye ve il değerleri meyve "
             "veren ağaç sayısıyla ağırlıklı ortalamadır. Birim ayrıntısı ve en etkili üç değişken: `aciklama_<yıl>.csv`.", ""]
    for Y, d in aktif_modeller(M):
        A, meta = yil_tablosu(Y, d)
        if A is None:
            parts += [f"## {Y}", "", "Seçili model yalnız HGB; yerleşik SHAP yok.", ""]
            continue
        tr = agirlikli(A)
        not_ = " Katkılar topluluğun XGBoost üyesine aittir." if A.xgb_uyesi.iloc[0] else ""
        parts += [f"## {Y} hasadı (tahmin tarihi {meta['tahmin_tarihi']}, model `{meta['secim']}`)", "",
                  f"Türkiye (17 il) ortalaması: taban {tr.taban_kg:.1f} kg/ağaç → son tahmin {tr.verim_tahmin_kg:.1f} kg/ağaç."
                  + not_ + (f" TÜİK: {meta.get('tuik_kaynak')}." if meta.get("tuik_kaynak") else ""), "",
                  "| Etken grubu | Katkı (kg/ağaç) |", "|---|---|"]
        parts += [f"| {g} | {tr[g]:+.1f} |" for g in GRUPLAR + ["TÜİK kalibrasyonu"]]
        il = agirlikli(A, "il").sort_values("verim_tahmin_kg", ascending=False)
        parts += ["", "| İl | Taban | " + " | ".join(GRUPLAR) + " | TÜİK | Tahmin |", "|" + "---|" * (len(GRUPLAR) + 4)]
        for i, r in il.iterrows():
            parts.append(f"| {i} | {r.taban_kg:.1f} | " + " | ".join(f"{r[g]:+.1f}" for g in GRUPLAR)
                         + f" | {r['TÜİK kalibrasyonu']:+.1f} | {r.verim_tahmin_kg:.1f} |")
        parts.append("")
        print(f"{Y}: {len(A)} birim aciklandi")
    (M / "aciklama_ozet.md").write_text("\n".join(parts), encoding="utf-8")


if __name__ == "__main__":
    main()
