"""
Kis soguklamasi senaryo analizi (model egitmez; verim tahmini degil, maruziyet analizi).

Esikler (7,2 C alti saat): Gundesli ve Kuden (2020), Cukurova 2016-2017: Adana Topagi 346, Gemlik 410, Ayvalik 509,
Memecik 520, Domat 552; Aydin icin bildirilen ihtiyac 818 (Colakoglu ve Tunalioglu, 2010).
Soguklama saati: gunluk min/max sinus yaklasimi (nasa_power_indir.soguk_saat), kis = 1 Kasim Y-1 - Subat Y, 123 birim.

A) Delta yontemi (ana): 2016-2025 kislarinin gunluk Tmin/Tmax'ina +1, +2, +3 C eklenir ve soguklama yeniden hesaplanir.
   Gunluk dagilimi ve yillar arasi degiskenligi korur; isinma miktarini bir senaryo olarak verir.
   Gozlenen kis Tmin egilimi (17 il, 1982-2026, Theil-Sen) isinma miktarini yillara cevirmek icin raporlanir.
B) Egilim yontemi (kontrol): her birimde 1982-2026 soguklama saatine Theil-Sen dogrusu; beklenen degerin esigi
   gectigi yil. Dogrusal uzatma; iklim modeli projeksiyonu degildir.
  python src/deneyler/v3_soguklama_senaryo.py   (once v3_soguklama.py: data/model/v2/soguklama_kis.csv)
Cikti: data/model/v2/soguklama_senaryo_birim.csv, soguklama_senaryo_il.csv
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import theilslopes

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # src/: operasyonel moduller

from nasa_power_indir import soguk_saat  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "data/model/v2"
ESIK = {"Adana Topagi": 346, "Gemlik": 410, "Ayvalik": 509, "Memecik": 520, "Domat": 552, "Aydin (818)": 818}
DELTA = (0, 1, 2, 3)
SON = (2016, 2025)


def gunluk_kis():
    birim = pd.read_csv(ROOT / "data/il17/olive_birim_panel_il17.csv")[["birim_id", "il"]].drop_duplicates("birim_id")
    fs = [f for f in sorted((ROOT / "data/weather/nasa_power_gunluk").glob("*.csv.gz"))
          if SON[0] - 1 <= int(f.name[:4]) <= SON[1]]
    g = pd.concat([pd.read_csv(f, usecols=["birim_id", "tarih", "T2M_MAX", "T2M_MIN"]) for f in fs], ignore_index=True)
    g = g[g.birim_id.isin(birim.birim_id)].drop_duplicates(["birim_id", "tarih"])
    t = pd.to_datetime(g.tarih)
    ay = t.dt.month
    g = g[(ay >= 11) | (ay <= 2)].copy()
    g["yil"] = t[g.index].dt.year + (ay[g.index] >= 11)
    g = g[g.yil.between(*SON)]
    n = g.groupby(["birim_id", "yil"]).size()
    eksik = n[n < 118]
    if len(eksik):
        print(f"UYARI: {len(eksik)} birim-kis 118 gunden kisa, disarida: {eksik.head().to_dict()}")
        g = g.set_index(["birim_id", "yil"]).drop(eksik.index).reset_index()
    if g[["T2M_MAX", "T2M_MIN"]].isna().any().any():
        raise ValueError("gunluk sicaklikta eksik deger")
    return g.merge(birim, on="birim_id")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    # A) delta
    g = gunluk_kis()
    kis = []
    for dT in DELTA:
        ss = soguk_saat(g.T2M_MIN + dT, g.T2M_MAX + dT)
        k = g.assign(ss=ss).groupby(["birim_id", "il", "yil"]).ss.sum().rename("soguk_saat").reset_index()
        kis.append(k.assign(delta=dT))
    K = pd.concat(kis)
    print(f"A) {K.birim_id.nunique()} birim, kislar {SON[0]}-{SON[1]}")
    il = K.groupby(["il", "delta"]).soguk_saat.mean().unstack("delta").round(0)
    il.columns = [f"ort_+{c}C" for c in il.columns]
    for ad, e in ESIK.items():
        pay = K.assign(alti=K.soguk_saat < e).groupby(["il", "delta"]).alti.mean().unstack("delta")
        for dT in DELTA:
            il[f"{ad}_alti_+{dT}C"] = (pay[dT] * 100).round(0)
    tr = K.groupby("delta").agg(ort=("soguk_saat", "mean"),
                                **{f"alti_{e}": ("soguk_saat", lambda s, e=e: round((s < e).mean() * 100, 1))
                                   for e in ESIK.values()})
    print("17 il, birim-kis (2016-2025 hava + delta):")
    print(tr.round(1).to_string())
    # uretim agirlikli maruziyet: birimin 2016-2025 ortalama soguklamasi esigin altindaysa, birimin 2004-2025 uretim payi
    pay = pd.read_csv(ROOT / "data/points/zeytin_il17_noktalar.csv")[["birim_id", "uretim_ton_2004_2025"]].drop_duplicates("birim_id")
    bo = K.groupby(["birim_id", "delta"]).soguk_saat.mean().unstack("delta").join(pay.set_index("birim_id"))
    if bo.uretim_ton_2004_2025.isna().any():
        raise ValueError("uretim payi olmayan birim")
    w = bo.uretim_ton_2004_2025 / bo.uretim_ton_2004_2025.sum()
    mz = pd.DataFrame({f"+{dT}C": {ad: round(float(w[bo[dT] < e].sum() * 100), 1) for ad, e in ESIK.items()} for dT in DELTA})
    print("Uretim payi (%), birimin ortalama soguklamasi esigin altinda:")
    print(mz.to_string())
    mz.to_csv(OUT / "soguklama_senaryo_uretim_payi.csv")

    # isinma hizi: gozlenen kis Tmin egilimi
    eski = pd.read_csv(OUT / "soguklama_kis.csv")
    gecmis_fs = sorted((ROOT / "data/weather/nasa_power_1981/nasa_power_gunluk").glob("*.csv.gz")) + \
        sorted((ROOT / "data/weather/nasa_power_gunluk").glob("*.csv.gz"))
    h = pd.concat([pd.read_csv(f, usecols=["birim_id", "tarih", "T2M_MIN", "T2M_MAX"]) for f in gecmis_fs], ignore_index=True)
    h = h[h.birim_id.isin(eski.birim_id.unique())].drop_duplicates(["birim_id", "tarih"]).reset_index(drop=True)
    t = pd.to_datetime(h.tarih)
    ay = t.dt.month
    h = h[(ay >= 11) | (ay <= 2)].copy()
    h["yil"] = t[h.index].dt.year + (ay[h.index] >= 11)
    h["tort"] = (h.T2M_MIN + h.T2M_MAX) / 2
    yt = h[h.yil.between(1982, 2026)].groupby("yil").tort.mean()
    sl = theilslopes(yt.values, yt.index.values)
    print(f"kis ortalama sicakligi egilimi 1982-2026: {sl[0] * 10:+.2f} C/10 yil (%95 {sl[2] * 10:+.2f} / {sl[3] * 10:+.2f}); "
          f"bu hizla +1 C ~{1 / sl[0]:.0f} yil, +2 C ~{2 / sl[0]:.0f} yil")

    # B) egilim uzatma, birim bazinda
    rows = []
    for (b, ilad), w in eski.groupby(["birim_id", "il"]):
        w = w[w.yil.between(1982, 2026)]
        s, a0, lo, hi = theilslopes(w.soguk_saat.values, w.yil.values)
        r = dict(birim_id=b, il=ilad, egim_10yil=round(s * 10, 1), ort_2016_2025=round(w[w.yil.between(*SON)].soguk_saat.mean(), 0))
        for ad, e in ESIK.items():
            y = (e - a0) / s if s < 0 else np.inf
            r[f"{ad}_gecis_yili"] = int(np.ceil(y)) if np.isfinite(y) else None
        rows.append(r)
    B = pd.DataFrame(rows)
    B.to_csv(OUT / "soguklama_senaryo_birim.csv", index=False)
    ozet = B.groupby("il").agg(birim=("birim_id", "size"), egim_10yil=("egim_10yil", "median"),
                              ort_2016_2025=("ort_2016_2025", "mean"))
    for ad in ("Gemlik", "Memecik", "Domat", "Aydin (818)"):
        c = f"{ad}_gecis_yili"
        ozet[f"{ad}: 2050'ye kadar gecen birim"] = B.groupby("il")[c].apply(lambda s: int((s.fillna(9999) <= 2050).sum()))
        ozet[f"{ad}: medyan gecis"] = B.groupby("il")[c].median()
    ozet = ozet.join(il)
    ozet.to_csv(OUT / "soguklama_senaryo_il.csv")
    print(ozet[["birim", "egim_10yil", "ort_2016_2025", "ort_+0C", "ort_+1C", "ort_+2C", "ort_+3C",
                "Memecik: 2050'ye kadar gecen birim", "Memecik: medyan gecis", "Domat: 2050'ye kadar gecen birim"]]
          .sort_values("ort_+0C").to_string())
    for ad in ("Gemlik", "Memecik", "Domat", "Aydin (818)"):
        c = f"{ad}_gecis_yili"
        v = B[c].dropna()
        print(f"B) {ad}: beklenen degeri 2026'dan once esigin altinda {int((v <= 2026).sum())}, 2027-2050 {int(v.between(2027, 2050).sum())}, "
              f"2050 sonrasi/hic {len(B) - int((v <= 2050).sum())} birim")


if __name__ == "__main__":
    main()
