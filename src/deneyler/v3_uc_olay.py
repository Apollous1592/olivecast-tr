"""
Uc hava olayi teshisi (olay calismasi; model egitmez).

Hipotez: verimi donem ortalamasi degil, dar pencerelerde tek yonlu esik asimlari belirler.
Kayitli dogrulama artiklari (1 Kasim, secili model, TUIK kalibrasyonsuz; butun sezon havasi gozlenmis) ile
gunluk NASA POWER (~0,5 derece) ve ERA5-Land (~9 km, Open-Meteo; repodaki dosyada yalniz sicaklik var) verisinden
hasat yili Y icin uc olay gostergeleri:
  kis (1 Kas Y-1 - 28/29 Sub Y): Tmin < -5 ve < -7 gun sayisi, Tort <= 7,2 gun sayisi (soguklama; dusuk = yetersiz)
  cicek (20 Nis - 31 May Y):     Tmax > 32 ve > 35 gun sayisi, toplam yagis, en yuksek gunluk yagis (yalniz NASA)
  yaz (1 Haz - 31 Agu Y):        Tmax > 38 gun sayisi, Hargreaves ET0 toplami (yalniz NASA)
Artik: log((y + 0,5) / (tahmin + 0,5)). Coku kumesi: en negatif artikli 20 birim-yil; birimler, meyve veren agac
sayisi medyaninin ustundekilerle sinirlanir (kucuk birimlerin oransal gurultusu dislanir).
Karsilastirmalar (gosterge anomalisi = deger - birimin 2004-2025 ortalamasi):
  a) coku kumesi ile diger birim-yillar (Mann-Whitney)
  b) yil ici: coku birimi ile ayni yilin diger birimleri (yil etkisi cikarilir)
  c) artik ile gosterge Spearman korelasyonu: tum birim-yillar ve yalniz "var yili" alt kumesi
     (var yili: Y-1 verimi birimin ort3'unun altinda, yani periyodisiteye gore yuksek verim beklenen yil)
  python src/deneyler/v3_uc_olay.py
Cikti: data/model/v2/uc_olay_gosterge.csv, uc_olay_coku.csv, uc_olay_sonuc.csv
"""
import sys
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import mannwhitneyu, spearmanr

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # src/: operasyonel moduller

import model_tahmin as mt  # noqa: E402
from nasa_power_indir import ra_mj  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "data/model/v2"
KESIM = 11
M = "arama|secili"
E = 0.5
N_COKU = 20


def hasat_yili_pencere(t):
    """Gunluk tarih -> (hasat yili, pencere adi). Kasim-Aralik bir sonraki hasat yilinin kisina sayilir."""
    ay, gun = t.dt.month, t.dt.day
    Y = t.dt.year + (ay >= 11).astype(int)
    p = np.select([(ay >= 11) | (ay <= 2), ((ay == 4) & (gun >= 20)) | (ay == 5), ay.isin([6, 7, 8])],
                  ["kis", "cicek", "yaz"], "")
    return Y, p


def gostergeler(g, kaynak, tmax, tmin, tmean, yagis=None, et0=None):
    t = pd.to_datetime(g.tarih)
    Y, p = hasat_yili_pencere(t)
    d = pd.DataFrame({"birim_id": g.birim_id.to_numpy(), "yil": Y.to_numpy(), "p": p, "tmax": tmax.to_numpy(),
                      "tmin": tmin.to_numpy(), "tmean": tmean.to_numpy()})
    if yagis is not None:
        d["yagis"], d["et0"] = yagis.to_numpy(), et0.to_numpy()
    d = d[d.p != ""]
    eksik = d[["tmax", "tmin", "tmean"]].isna().mean()
    if (eksik > 0.01).any():
        raise ValueError(f"{kaynak}: sicaklikta %1'den fazla eksik gun: {eksik.round(3).to_dict()}")
    k, c, y = d[d.p == "kis"], d[d.p == "cicek"], d[d.p == "yaz"]
    key = ["birim_id", "yil"]
    parcalar = [
        k.groupby(key).agg(kis_gun=("tmin", "size"), kis_don5=("tmin", lambda s: (s < -5).sum()),
                           kis_don7=("tmin", lambda s: (s < -7).sum()), kis_soguk=("tmean", lambda s: (s <= 7.2).sum())),
        c.groupby(key).agg(cicek_gun=("tmax", "size"), cicek_32=("tmax", lambda s: (s > 32).sum()),
                           cicek_35=("tmax", lambda s: (s > 35).sum())),
        y.groupby(key).agg(yaz_gun=("tmax", "size"), yaz_38=("tmax", lambda s: (s > 38).sum())),
    ]
    if yagis is not None:
        parcalar.append(c.groupby(key).agg(cicek_yagis=("yagis", "sum"), cicek_yagis_max=("yagis", "max")))
        parcalar.append(y.groupby(key).agg(yaz_et0=("et0", "sum")))
    G = pd.concat(parcalar, axis=1).reset_index()
    # eksik pencereli yillar (seri basi/sonu) atilir, sessizce sifirlanmaz
    tam = (G.kis_gun >= 118) & (G.cicek_gun >= 41) & (G.yaz_gun >= 91)
    G = G[tam].drop(columns=["kis_gun", "cicek_gun", "yaz_gun"])
    return G.rename(columns={c: f"{kaynak}_{c}" for c in G.columns if c not in key})


def nasa():
    fs = sorted((ROOT / "data/weather/nasa_power_gunluk").glob("*.csv.gz"))
    g = pd.concat([pd.read_csv(f, usecols=["birim_id", "lat", "tarih", "T2M", "T2M_MAX", "T2M_MIN", "PRECTOTCORR"])
                   for f in fs], ignore_index=True)
    doy = pd.to_datetime(g.tarih).dt.dayofyear.to_numpy()
    ra = ra_mj(g.lat.to_numpy(), doy)
    rng = (g.T2M_MAX - g.T2M_MIN).clip(lower=0)
    et0 = (0.0023 * 0.408 * ra * (g.T2M + 17.8) * np.sqrt(rng)).clip(lower=0)  # nasa_power_indir.turet ile ayni
    return gostergeler(g, "nasa", g.T2M_MAX, g.T2M_MIN, g.T2M, g.PRECTOTCORR, et0)


def era5():
    g = pd.read_csv(ROOT / "data/weather/openmeteo/hava_gunluk_gecmis.csv.gz",
                    usecols=lambda c: c in {"birim_id", "tarih", "temperature_2m_max", "temperature_2m_min",
                                            "temperature_2m_mean", "precipitation_sum"})
    if g.precipitation_sum.notna().any():
        print("not: ERA5-Land dosyasinda yagis var ama bu teshiste kullanilmiyor")
    return gostergeler(g, "era5", g.temperature_2m_max, g.temperature_2m_min, g.temperature_2m_mean)


def main():
    warnings.simplefilter("ignore", category=FutureWarning)
    OUT.mkdir(parents=True, exist_ok=True)
    t = pd.read_csv(ROOT / "data/model/dogrulama_tahminleri.csv.gz")
    v = t[(t.kesim == KESIM) & t.y.notna() & t[M].notna() & t.ort3.notna()].copy()
    d = mt.panel(True)
    v = v.merge(d[["birim_id", "yil", "agac_veren"]], on=["birim_id", "yil"], how="left", validate="one_to_one")
    lag = d[["birim_id", "yil", "y"]].assign(yil=d.yil + 1).rename(columns={"y": "y_t1"})
    v = v.merge(lag, on=["birim_id", "yil"], how="left", validate="one_to_one")
    v["artik"] = np.log((v.y + E) / (v[M] + E))
    v["var_yili"] = v.y_t1 < v.ort3
    buyuk = v.groupby("birim_id").agac_veren.mean()
    v = v[v.birim_id.isin(buyuk[buyuk >= buyuk.median()].index)]
    G = nasa().merge(era5(), on=["birim_id", "yil"], how="inner")
    G.to_csv(OUT / "uc_olay_gosterge.csv", index=False)
    gost = [c for c in G if c not in ("birim_id", "yil")]
    A = G[(G.yil >= 2004) & (G.yil <= 2025)].copy()
    for c in gost:
        A[c + "_an"] = A[c] - A.groupby("birim_id")[c].transform("mean")
    n0 = len(v)
    v = v.merge(A, on=["birim_id", "yil"], how="inner")
    if len(v) < 0.95 * n0:
        raise ValueError(f"gosterge birlestirmesi satirlarin %5'inden fazlasini dusurdu ({n0} -> {len(v)})")
    v["coku"] = False
    v.loc[v.artik.nsmallest(N_COKU).index, "coku"] = True
    C = v[v.coku].sort_values("artik")
    kol = ["birim_id", "il", "yil", "y", M, "artik", "var_yili"] + gost
    C[kol].round(3).to_csv(OUT / "uc_olay_coku.csv", index=False)
    print(C[["il", "yil", "y", M, "artik", "var_yili", "nasa_kis_don5", "era5_kis_don5", "nasa_cicek_32", "era5_cicek_32",
             "nasa_yaz_38", "era5_yaz_38", "nasa_cicek_yagis"]].round(2).to_string(index=False))
    print("coku yillari:", C.yil.value_counts().to_dict(), " var yili payi:", round(C.var_yili.mean(), 2),
          "(tum:", round(v.var_yili.mean(), 2), ")")
    rows = []
    for c in gost:
        a = c + "_an"
        x_c, x_d = v.loc[v.coku, a], v.loc[~v.coku, a]
        p_mw = mannwhitneyu(x_c, x_d).pvalue if x_c.nunique() > 1 or x_d.nunique() > 1 else np.nan
        # yil ici: coku birimi - ayni yilin diger birimlerinin ortalamasi
        yo = v.groupby("yil")[a].transform("mean")
        n_y = v.groupby("yil")[a].transform("size")
        diger = (yo * n_y - v[a]) / (n_y - 1)
        yil_ici = (v.loc[v.coku, a] - diger[v.coku]).mean()
        r_all = spearmanr(v[a], v.artik)
        w = v[v.var_yili]
        r_var = spearmanr(w[a], w.artik)
        r_yok = spearmanr(v.loc[~v.var_yili, a], v.loc[~v.var_yili, "artik"])
        rows.append(dict(gosterge=c, coku_ort_an=round(x_c.mean(), 2), diger_ort_an=round(x_d.mean(), 2),
                         p_mannwhitney=round(p_mw, 4), yil_ici_fark=round(yil_ici, 2),
                         rho_tum=round(r_all[0], 3), p_tum=round(r_all[1], 4),
                         rho_var_yili=round(r_var[0], 3), p_var_yili=round(r_var[1], 4),
                         rho_yok_yili=round(r_yok[0], 3), p_yok_yili=round(r_yok[1], 4),
                         gun_ort=round(v[c].mean(), 2)))
    R = pd.DataFrame(rows)
    R.to_csv(OUT / "uc_olay_sonuc.csv", index=False)
    print(f"n birim-yil = {len(v)} (var yili {int(v.var_yili.sum())}); test sayisi {len(gost)} x 4, "
          f"Bonferroni esigi ~{0.05 / (len(gost) * 4):.4f}")
    print(R.to_string(index=False))


if __name__ == "__main__":
    main()
