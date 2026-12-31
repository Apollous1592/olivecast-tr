"""
Kis soguklamasi: 45 yillik egilim ve verimle iliski (teshis; model egitmez).

Gunluk NASA POWER (1981-2003: data/weather/nasa_power_1981, 2003 sonrasi: data/weather/nasa_power_gunluk), il17
birimleri. Kis Y = 1 Kasim Y-1 - 28/29 Subat Y; soguklama saati: 7,2 C altinda gecen saat (gunluk min/max sinus
yaklasimi, nasa_power_indir.soguk_saat; Aydin icin ~818 saat ihtiyac, Colakoglu ve Tunalioglu 2010).
  A) egilim 1982-2026: 17 il ortalamasi (Theil-Sen, Mann-Kendall), on yillara gore ortalama ve 818 saat alti
     birim-kis payi, il bazinda 1982-1991 ile 2016-2025 karsilastirmasi
  B) birim duzeyi 2005-2025: log(verim / ort3) [ort3: Y-1..Y-3] ile soguklama anomalisi (birim ortalamasina gore),
     yil etkisi cikarilarak, var/yok yili ayri (var: Y-1 verimi ort3'un altinda); 818 saat alti kislar
  C) model artigi (1 Kasim, secili model, TUIK'siz) ile ayni iliski: model bu bilgiyi kaciriyor mu
  D) birimler arasi: 2004-2025 soguklama egilimi ile log verim egilimi
  E) ulusal 1983-2024: FAOSTAT/TUIK uretimi log yillik degisimi ile 17 il ortalama soguklama anomalisi
  python src/deneyler/v3_soguklama.py
Cikti: data/model/v2/soguklama_kis.csv, soguklama_sonuc.csv
"""
import sys
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import kendalltau, spearmanr, theilslopes

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # src/: operasyonel moduller

import model_tahmin as mt  # noqa: E402
from nasa_power_indir import soguk_saat  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "data/model/v2"
IHTIYAC = 818
E = 0.5


def kislar():
    birim = pd.read_csv(ROOT / "data/il17/olive_birim_panel_il17.csv")[["birim_id", "il"]].drop_duplicates("birim_id")
    fs = sorted((ROOT / "data/weather/nasa_power_1981/nasa_power_gunluk").glob("*.csv.gz")) + \
        sorted((ROOT / "data/weather/nasa_power_gunluk").glob("*.csv.gz"))
    g = pd.concat([pd.read_csv(f, usecols=["birim_id", "tarih", "T2M_MAX", "T2M_MIN"]) for f in fs], ignore_index=True)
    g = g[g.birim_id.isin(birim.birim_id)].drop_duplicates(["birim_id", "tarih"])
    if g[["T2M_MAX", "T2M_MIN"]].isna().mean().max() > 0.01:
        raise ValueError("sicaklikta %1'den fazla eksik gun")
    t = pd.to_datetime(g.tarih)
    ay = t.dt.month
    g = g[(ay >= 11) | (ay <= 2)].copy()
    g["Y"] = t[g.index].dt.year + (ay[g.index] >= 11)
    g["ss"] = soguk_saat(g.T2M_MIN, g.T2M_MAX)
    k = g.groupby(["birim_id", "Y"]).agg(gun=("ss", "size"), soguk_saat=("ss", "sum")).reset_index()
    eksik = k[k.gun < 118]
    k = k[k.gun >= 118].drop(columns="gun").rename(columns={"Y": "yil"})
    print(f"kis: {len(k)} birim-kis, {k.birim_id.nunique()} birim, {k.yil.min()}-{k.yil.max()}; "
          f"eksik gunlu {len(eksik)} birim-kis disarida (yillar: {sorted(eksik.Y.unique())})")
    return k.merge(birim, on="birim_id", how="left")


def rho_yil_ici(df, x, y):
    w = df[[x, y, "yil"]].dropna().copy()
    for c in (x, y):
        w[c] = w[c] - w.groupby("yil")[c].transform("mean")
    r = spearmanr(w[x], w[y])
    ry = df.groupby("yil").apply(lambda g: spearmanr(g[x], g[y])[0] if len(g) >= 8 and g[x].nunique() > 1 else np.nan).dropna()
    return r[0], r[1], int((ry < 0).sum()), int((ry > 0).sum())


def main():
    warnings.simplefilter("ignore", category=FutureWarning)
    OUT.mkdir(parents=True, exist_ok=True)
    K = kislar()
    K.to_csv(OUT / "soguklama_kis.csv", index=False)
    sonuc = []

    # A) egilim
    s = K.groupby("yil").soguk_saat.mean()
    sl = theilslopes(s.values, s.index.values)
    tau, p = kendalltau(s.index, s.values)
    print(f"A) 17 il ortalamasi {s.index.min()}-{s.index.max()}: egim {sl[0] * 10:+.0f} saat/10 yil "
          f"(%95 {sl[2] * 10:+.0f} / {sl[3] * 10:+.0f}), Mann-Kendall p = {p:.4f}")
    sonuc.append(dict(analiz="egilim_17il", deger=round(sl[0] * 10, 1), p=round(p, 4), n=len(s)))
    K["onyil"] = (K.yil - 2) // 10 * 10 + 2
    oy = K.groupby("onyil").agg(ort=("soguk_saat", "mean"), alti_pay=("soguk_saat", lambda x: (x < IHTIYAC).mean()),
                                n=("soguk_saat", "size"))
    print(oy.round(2).to_string())
    a = K[K.yil.between(1982, 1991)].groupby("il").soguk_saat.mean()
    b = K[K.yil.between(2016, 2025)].groupby("il").soguk_saat.mean()
    il = pd.DataFrame({"1982_1991": a, "2016_2025": b})
    il["degisim_%"] = (il["2016_2025"] / il["1982_1991"] - 1) * 100
    print(il.round(0).sort_values("2016_2025").to_string())

    # B) birim duzeyi verim
    d = mt.panel(False)
    d = d.sort_values(["birim_id", "yil"])
    g = d.groupby("birim_id").y
    d["ort3"] = pd.concat([g.shift(1), g.shift(2), g.shift(3)], axis=1).mean(axis=1)
    d["y_t1"] = g.shift(1)
    d["sapma"] = np.log((d.y + E) / (d.ort3 + E))
    d["var_yili"] = d.y_t1 < d.ort3
    V = d[d.yil.between(2005, 2025)].merge(K[["birim_id", "yil", "soguk_saat"]], on=["birim_id", "yil"], how="inner")
    V = V.dropna(subset=["sapma", "soguk_saat"])
    V["ss_an"] = V.soguk_saat - V.groupby("birim_id").soguk_saat.transform("mean")
    V["alti"] = (V.soguk_saat < IHTIYAC).astype(float)
    print(f"B) birim-yil {len(V)} (var yili {int(V.var_yili.sum())})")
    for ad, w in (("tum", V), ("var_yili", V[V.var_yili]), ("yok_yili", V[~V.var_yili])):
        r, pp, neg, pos = rho_yil_ici(w, "ss_an", "sapma")
        print(f"   {ad}: soguklama anomalisi ~ verim sapmasi, yil ici rho {r:+.3f} (p {pp:.4f}); yillarda +:{pos} -:{neg}")
        sonuc.append(dict(analiz=f"birim_sapma_{ad}", deger=round(r, 3), p=round(pp, 4), n=len(w), yil_pozitif=pos, yil_negatif=neg))
    # 818 alti kislar: ayni birimin diger kislarina gore (birim ici), yil etkisi cikarilmis
    W = V.copy()
    W["sapma_y"] = W.sapma - W.groupby("yil").sapma.transform("mean")
    birim_alti = W.groupby("birim_id").alti.agg(["min", "max"])
    karisik = birim_alti[(birim_alti["min"] == 0) & (birim_alti["max"] == 1)].index
    X = W[W.birim_id.isin(karisik)].copy()
    X["sapma_yb"] = X.sapma_y - X.groupby("birim_id").sapma_y.transform("mean")
    for ad, w in (("tum", X), ("var_yili", X[X.var_yili]), ("yok_yili", X[~X.var_yili])):
        fark = w[w.alti == 1].sapma_yb.mean() - w[w.alti == 0].sapma_yb.mean()
        print(f"   818 saat alti kis ({ad}): birim ici log sapma farki {fark:+.3f} "
              f"(alti {int((w.alti == 1).sum())}, ustu {int((w.alti == 0).sum())}; {len(karisik)} birim iki durumu da yasamis)")
        sonuc.append(dict(analiz=f"esik_alti_fark_{ad}", deger=round(fark, 3), n=int((w.alti == 1).sum())))

    # C) model artigi
    t = pd.read_csv(ROOT / "data/model/dogrulama_tahminleri.csv.gz")
    t = t[(t.kesim == 11) & t.y.notna() & t["arama|secili"].notna()].copy()
    t["artik"] = np.log((t.y + E) / (t["arama|secili"] + E))
    C = t.merge(V[["birim_id", "yil", "ss_an", "var_yili"]], on=["birim_id", "yil"], how="inner")
    for ad, w in (("tum", C), ("var_yili", C[C.var_yili]), ("yok_yili", C[~C.var_yili])):
        r, pp, neg, pos = rho_yil_ici(w, "ss_an", "artik")
        print(f"C) model artigi ({ad}): yil ici rho {r:+.3f} (p {pp:.4f}); yillarda +:{pos} -:{neg}")
        sonuc.append(dict(analiz=f"model_artigi_{ad}", deger=round(r, 3), p=round(pp, 4), n=len(w), yil_pozitif=pos, yil_negatif=neg))

    # D) birimler arasi egilim
    eg = []
    for b, w in V[V.yil.between(2004, 2025)].groupby("birim_id"):
        if w.yil.nunique() >= 15:
            eg.append(dict(birim_id=b, ss_egim=theilslopes(w.soguk_saat, w.yil)[0],
                           ly_egim=theilslopes(np.log(w.y + E), w.yil)[0]))
    eg = pd.DataFrame(eg)
    r = spearmanr(eg.ss_egim, eg.ly_egim)
    print(f"D) {len(eg)} birim: soguklama egilimi ~ log verim egilimi rho {r[0]:+.3f} (p {r[1]:.4f}); "
          f"soguklamasi azalan birim payi {(eg.ss_egim < 0).mean():.2f}")
    sonuc.append(dict(analiz="birimler_arasi_egilim", deger=round(r[0], 3), p=round(r[1], 4), n=len(eg)))

    # E) ulusal uzun seri
    P = pd.read_csv(ROOT / "data/raw/fao/fao_tr_zeytin.csv").set_index("yil").uretim_ton
    tk = pd.read_csv(ROOT / "data/raw/tuik_tahmin/zeytin_tahminleri.csv")
    kes = tk[(tk.kaynak == "TÜİK") & (tk.tur == "toplam") & (tk.tahmin_turu == "kesin")].set_index("yil").zeytin_ton
    P = P.combine_first(kes)
    dl = np.log(P).diff().rename("dlogP")
    an = (s - s.mean()).rename("ss_an")
    N = pd.concat([dl, dl.shift(1).rename("dlogP_onceki"), an], axis=1).loc[1983:2024].dropna()
    r1 = spearmanr(N.ss_an, N.dlogP)
    # periyodisite etkisi cikarilarak: dlogP'nin onceki degisime regresyon artigi
    c = np.polyfit(N.dlogP_onceki, N.dlogP, 1)
    N["dl_art"] = N.dlogP - np.polyval(c, N.dlogP_onceki)
    r2 = spearmanr(N.ss_an, N.dl_art)
    print(f"E) ulusal {N.index.min()}-{N.index.max()} (n={len(N)}): soguklama anomalisi ~ dlogP rho {r1[0]:+.3f} "
          f"(p {r1[1]:.3f}); periyodisite cikarilinca {r2[0]:+.3f} (p {r2[1]:.3f})")
    for a_, b_ in ((1983, 2003), (2004, 2024)):
        w = N.loc[a_:b_]
        rr = spearmanr(w.ss_an, w.dl_art)
        print(f"   {a_}-{b_}: {rr[0]:+.3f} (p {rr[1]:.3f})")
        sonuc.append(dict(analiz=f"ulusal_{a_}_{b_}", deger=round(rr[0], 3), p=round(rr[1], 4), n=len(w)))
    sonuc.append(dict(analiz="ulusal_1983_2024", deger=round(r2[0], 3), p=round(r2[1], 4), n=len(N)))
    pd.DataFrame(sonuc).to_csv(OUT / "soguklama_sonuc.csv", index=False)


if __name__ == "__main__":
    main()
