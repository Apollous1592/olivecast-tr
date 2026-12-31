"""
Model v2 deneyleri (5): GDD tabanli dinamik ciceklenme penceresi ve Huber kaybi.

Ciceklenme tarihi: 1 Ocak'tan itibaren gunluk ortalama sicaklikla 10 °C esikli gun-derece (GDD10) birikimi, birimin
2004-2011 (dogrulama oncesi) yillarinda 10 Mayis'a kadar biriktirdigi GDD10'un medyanina ulastigi gun. Pencere:
tahmini ciceklenme gunu +-7 gun. Pencere ozellikleri: Tmax, >=30 °C gun, yagis, yagisli gun (>=1 mm), bagil nem,
radyasyon, ruzgar, sicak-kuru gun (Tmax >= 30 °C ve RH < %40), ciceklenme gunu sapmasi (gun). Pencere kesim tarihinden
once bitmediyse ozellik bilinmiyor (NaN) sayilir.
Huber: XGBoost reg:pseudohubererror (huber_slope, kg/agac).

Degerlendirme: rolling-origin 2012-2025, ham ve TUIK kalibrasyonlu; kabul esigi 2024 haric yil ortalamasi wMAPE'de
>= 0,005 iyilesme (docs/Yontem.md 8c).
  python src/deneyler/v2_fenoloji.py --kesim=6,10
Cikti: data/model/v2/fenoloji_<kesim>.csv
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from xgboost import XGBRegressor

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # src/: operasyonel moduller

import model_tahmin as mt  # noqa: E402
import ozellik_uret as oz  # noqa: E402
import tuik_kalibrasyon as tk  # noqa: E402
from model_arama import kur  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "data/model/v2"
YILLAR = range(2012, 2026)
FENO = ["fen_doy_sapma", "fen_tmax", "fen_sicak30", "fen_yagis", "fen_yagisli", "fen_rh", "fen_rad", "fen_ruzgar",
        "fen_sicakkuru"]


def fenoloji():
    from nasa_power_indir import gunluk_oku
    g = gunluk_oku(ROOT / "data/weather/nasa_power_gunluk",
                   usecols=["birim_id", "tarih", "T2M", "T2M_MAX", "PRECTOTCORR", "RH2M", "ALLSKY_SFC_SW_DWN", "WS2M"])
    g["tarih"] = pd.to_datetime(g.tarih)
    g = g[g.tarih.dt.month <= 7].copy()
    g["yil"], g["doy"] = g.tarih.dt.year, g.tarih.dt.dayofyear
    g = g.sort_values(["birim_id", "tarih"])
    g["gdd"] = g.groupby(["birim_id", "yil"]).T2M.transform(lambda s: s.sub(10).clip(lower=0).cumsum())
    ref = g[(g.yil <= 2011) & (g.tarih.dt.month == 5) & (g.tarih.dt.day == 10)].groupby("birim_id").gdd.median()
    g["esik"] = g.birim_id.map(ref)
    bas = g[(g.gdd >= g.esik) & (g.doy >= 91)].groupby(["birim_id", "yil"]).doy.min().rename("cicek_doy")
    ref_doy = bas[bas.index.get_level_values("yil") <= 2011].groupby("birim_id").median()
    g = g.join(bas, on=["birim_id", "yil"])
    w = g[(g.doy >= g.cicek_doy - 7) & (g.doy <= g.cicek_doy + 7)]
    F = w.groupby(["birim_id", "yil"]).agg(
        fen_tmax=("T2M_MAX", "mean"), fen_sicak30=("T2M_MAX", lambda s: (s >= 30).sum()),
        fen_yagis=("PRECTOTCORR", "sum"), fen_yagisli=("PRECTOTCORR", lambda s: (s >= 1).sum()),
        fen_rh=("RH2M", "mean"), fen_rad=("ALLSKY_SFC_SW_DWN", "mean"), fen_ruzgar=("WS2M", "mean"),
        cicek_doy=("cicek_doy", "first"), bitis=("tarih", "max"), n=("tarih", "size"))
    sk = w.assign(sk=(w.T2M_MAX >= 30) & (w.RH2M < 40)).groupby(["birim_id", "yil"]).sk.sum()
    F["fen_sicakkuru"] = sk
    F["fen_doy_sapma"] = F.cicek_doy - F.index.get_level_values("birim_id").map(ref_doy).values
    F = F[F.n >= 15].reset_index()
    return F[["birim_id", "yil", "bitis"] + FENO]


def xgb_huber(p, slope):
    q = {k: v for k, v in p.items() if k not in ("motor", "kayip")}
    return XGBRegressor(tree_method="hist", random_state=42, n_jobs=4, objective="reg:pseudohubererror",
                        huber_slope=slope, **q)


def olc(v, m):
    v = v.dropna(subset=["y", m])
    yil = v.groupby("yil").apply(lambda g: mt.wmape(g.y, g[m], g.uretim_ton))
    s = v[v.y > 0].assign(t=lambda x: x.uretim_ton * x[m] / x.y).groupby("yil")[["uretim_ton", "t"]].sum()
    th = (s.t / s.uretim_ton - 1) * 100
    return dict(yil_ort=round(float(yil.mean()), 4), haric2024=round(float(yil.drop(2024, errors="ignore").mean()), 4),
                t23_25=round(float(yil.loc[2023:].mean()), 4), toplam_mutlak_pct=round(float(th.abs().mean()), 1),
                toplam_23_25=" ".join(f"{x:+.0f}" for x in th.loc[2023:]))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--kesim", default="6,10")
    a = ap.parse_args()
    ayar = json.loads((mt.OUT / "dogrulama_ayar.json").read_text(encoding="utf-8"))
    mt.GENIS = ayar["genis"]
    mt.SECILI = mt.secili_yukle(mt.GENIS)
    d = mt.panel(mt.GENIS)
    G = oz.izgara(oz.aylik_tablo(), 2026)
    F = fenoloji()
    print(f"fenoloji: {len(F)} birim-yil; ciceklenme sapmasi std {F.fen_doy_sapma.std():.1f} gun", flush=True)
    OUT.mkdir(parents=True, exist_ok=True)
    for k in [int(x) for x in a.kesim.split(",")]:
        D = mt.veri(d, G, k, 2025).merge(F, on=["birim_id", "yil"], how="left")
        D = D[D.yil >= 2006].copy()
        # pencere kesimden once bitmediyse bilinmiyor
        kes = D.yil.map(lambda y: tk.kesim_tarihi(int(y), k))
        D.loc[~(D.bitis < kes), FENO] = np.nan
        c = mt.SECILI[k]
        ps = [c["parametre"]] if c["motor"] != "topluluk" else [c["parametre"]["hgb"], c["parametre"]["xgb"]]
        xp = c["parametre"] if c["motor"] == "xgb" else c["parametre"]["xgb"]
        temel = mt.ozellik_setleri(D)[c["set"]]
        val = D[D.yil.isin(YILLAR) & D.il17].copy()
        adaylar = {"v1|l1": ("kur", temel, "l1"), "v1+fen|l1": ("kur", temel + FENO, "l1"),
                   "v1|huber2": ("huber", temel, 2.0), "v1|huber5": ("huber", temel, 5.0),
                   "v1+fen|huber5": ("huber", temel + FENO, 5.0)}
        sonuc = [dict(kesim=k, model=m, **olc(val, m)) for m in ("naive", "ort3")]
        for ad, (tur, feats, par) in adaylar.items():
            pr = []
            for Y in YILLAR:
                tr = D[(D.yil < Y) & D.y.notna() & D.ort3.notna()]
                te = D[(D.yil == Y) & D.il17]
                if tur == "kur":
                    p = np.mean([kur({**q, "kayip": par}, feats).fit(tr[feats], tr.y).predict(te[feats]) for q in ps], axis=0)
                else:
                    p = xgb_huber(xp, par).fit(tr[feats], tr.y).predict(te[feats])
                pr.append(pd.Series(np.clip(p, 0, None), index=te.index))
            val[ad] = pd.concat(pr)
            if mt.ufuk(k) == 1:
                s_yil = {Y: tk.carpan(g[ad], g.lag1, g.agac_son, tk.oran(Y, tk.kesim_tarihi(Y, k))[0])
                         for Y, g in val.groupby("yil")}
                val[ad + "+tuik"] = val[ad] * val.yil.map(s_yil)
            for m in (ad, ad + "+tuik"):
                if m in val:
                    r = dict(kesim=k, model=m, **olc(val, m))
                    sonuc.append(r)
                    print(r, flush=True)
        pd.DataFrame(sonuc).to_csv(OUT / f"fenoloji_{k}.csv", index=False)
        kap = val[FENO[0]].notna().mean()
        print(f"kesim {k}: fenoloji ozellik kapsami (dogrulama satirlari) %{kap * 100:.0f}", flush=True)


if __name__ == "__main__":
    main()
