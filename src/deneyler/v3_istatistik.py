"""
Raporlama istatistikleri (model egitmez; kayitli dogrulama tahminlerinden).

  1) Skill score: SS = 1 - MSE_model / MSE_ref (birim-yil, kg/agac) ve yil ortalamasi wMAPE ile
     SS_w = 1 - wMAPE_model / wMAPE_ref; ref: naive t-1, naive t-2, ort3.
  2) HLN duzeltmeli Diebold-Mariano (Harvey, Leybourne, Newbold 1997): kayip farki yil duzeyinde
     (o yilin wMAPE'si; ayni yilin birimleri bagimsiz olmadigi icin birim-yil degil yil birim alinir), h = 1,
     DM = dbar / sqrt(var(d) / T), HLN = DM * sqrt((T + 1 - 2h + h(h - 1) / T) / T), t_{T-1}.
  3) Moran's I: model artigi log((y + 0,5) / (tahmin + 0,5)), her yil ayri; agirlik: en yakin 5 birim
     (birim koordinatlari), satir standart; 999 permutasyonla p.
  4) Iki yillik dalgalanma indeksi ABI_i = ortalama |y_t - y_t-1| / (y_t + y_t-1), birim (ilce) ve il duzeyinde,
     2004-2025; birim ABI'si ile birimin ortalama mutlak log hatasi arasindaki iliski.
  python src/deneyler/v3_istatistik.py
Cikti: data/model/v2/istatistik_dm.csv, istatistik_moran.csv, istatistik_abi.csv
"""
import sys
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import spearmanr, t as t_dag

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # src/: operasyonel moduller

import model_tahmin as mt  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "data/model/v2"
E = 0.5
RNG = np.random.default_rng(0)
M = "arama|secili"


def hln_dm(d, h=1):
    d = np.asarray(d, float)
    T = len(d)
    dm = d.mean() / np.sqrt(d.var(ddof=1) / T)
    hln = dm * np.sqrt((T + 1 - 2 * h + h * (h - 1) / T) / T)
    p = 2 * t_dag.sf(abs(hln), T - 1)
    return hln, p


def yillik(v, m):
    return v.groupby("yil").apply(lambda g: mt.wmape(g.y, g[m], g.uretim_ton))


def moran(x, W, n_perm=999):
    z = x - x.mean()
    I = len(x) / W.sum() * (z @ W @ z) / (z @ z)
    perm = np.array([(lambda zz: len(x) / W.sum() * (zz @ W @ zz) / (zz @ zz))(RNG.permutation(z)) for _ in range(n_perm)])
    p = (1 + (perm >= I).sum()) / (n_perm + 1)
    return I, p, perm.mean()


def main():
    warnings.simplefilter("ignore", category=FutureWarning)
    OUT.mkdir(parents=True, exist_ok=True)
    t = pd.read_csv(ROOT / "data/model/dogrulama_tahminleri.csv.gz")
    d = mt.panel(True)
    y1 = d[["birim_id", "yil", "y"]].assign(yil=d.yil + 1).rename(columns={"y": "naive_t1"})
    y2 = d[["birim_id", "yil", "y"]].assign(yil=d.yil + 2).rename(columns={"y": "naive_t2"})

    # 1-2) skill score ve HLN-DM
    rows = []
    for k in sorted(t.kesim.unique()):
        v = t[(t.kesim == k) & t.y.notna() & t[M].notna() & t.ort3.notna()].drop(columns="naive")
        v = v.merge(y1, on=["birim_id", "yil"], how="left").merge(y2, on=["birim_id", "yil"], how="left")
        if mt.ufuk(k) == 2:
            v["naive_t1"] = np.nan  # Y-1 verimi bu kesimde bilinmez
        modeller = [M] + ([M + "+tuik"] if (M + "+tuik") in v and v[M + "+tuik"].notna().any() else [])
        for m in modeller:
            for ref in ("naive_t1", "naive_t2", "ort3"):
                w = v.dropna(subset=[m, ref])
                if w.empty:
                    continue
                ss = 1 - ((w.y - w[m]) ** 2).mean() / ((w.y - w[ref]) ** 2).mean()
                ym, yr = yillik(w, m), yillik(w, ref)
                hln, p = hln_dm(ym - yr)
                rows.append(dict(kesim=k, model=m, referans=ref, n_birim_yil=len(w), n_yil=len(ym),
                                 SS_mse=round(ss, 3), SS_wmape=round(1 - ym.mean() / yr.mean(), 3),
                                 wmape_model=round(ym.mean(), 4), wmape_ref=round(yr.mean(), 4),
                                 HLN_DM=round(hln, 2), p=round(p, 4), iyi_yil=int((ym < yr).sum())))
    R = pd.DataFrame(rows)
    R.to_csv(OUT / "istatistik_dm.csv", index=False)
    print(R.to_string(index=False))

    # 3) Moran's I
    nk = pd.read_csv(ROOT / "data/points/zeytin_il17_noktalar.csv")[["birim_id", "lat", "lon"]].drop_duplicates("birim_id")
    v = t[(t.kesim == 11) & t.y.notna() & t[M].notna()].merge(nk, on="birim_id", how="left")
    if v[["lat", "lon"]].isna().any().any():
        raise ValueError(f"koordinatsiz birim: {v[v.lat.isna()].birim_id.unique()}")
    mor = []
    for kol, ad in ((M, "model"), (M + "+tuik", "model+tuik")):
        for Y, g in v.dropna(subset=[kol]).groupby("yil"):
            r = np.log((g.y.to_numpy() + E) / (g[kol].to_numpy() + E))
            xy = np.c_[g.lat.to_numpy(), g.lon.to_numpy() * np.cos(np.radians(g.lat.to_numpy()))]
            dist = np.sqrt(((xy[:, None, :] - xy[None, :, :]) ** 2).sum(-1))
            np.fill_diagonal(dist, np.inf)
            W = np.zeros_like(dist)
            for i, j in enumerate(np.argsort(dist, axis=1)[:, :5]):
                W[i, j] = 1 / 5
            I, p, beklenen = moran(r, W)
            mor.append(dict(artik=ad, yil=Y, n=len(r), moran_I=round(I, 3), beklenen=round(beklenen, 3), p=round(p, 3)))
    Mo = pd.DataFrame(mor)
    Mo.to_csv(OUT / "istatistik_moran.csv", index=False)
    print(Mo.groupby("artik").agg(ort_I=("moran_I", "mean"), anlamli_yil=("p", lambda s: int((s < 0.05).sum())),
                                  yil=("p", "size")).to_string())

    # 4) ABI ilce ve il duzeyi
    p17 = d[d.il17 & d.yil.between(2004, 2025)].dropna(subset=["y"]).sort_values(["birim_id", "yil"])
    p17 = p17[p17.y > 0]

    def abi(s):
        a, b = s.to_numpy()[1:], s.to_numpy()[:-1]
        return float(np.mean(np.abs(a - b) / (a + b)))

    birim = p17.groupby("birim_id").y.apply(abi).rename("ABI").reset_index()
    birim = birim.merge(p17.drop_duplicates("birim_id")[["birim_id", "il"]], on="birim_id")
    ilv = p17.dropna(subset=["uretim_ton", "agac_veren"]).groupby(["il", "yil"])[["uretim_ton", "agac_veren"]].sum()
    ilv = (ilv.uretim_ton * 1000 / ilv.agac_veren).rename("y").reset_index().sort_values(["il", "yil"])
    il = ilv.groupby("il").y.apply(abi).rename("ABI_il")
    tr = p17.dropna(subset=["uretim_ton", "agac_veren"]).groupby("yil")[["uretim_ton", "agac_veren"]].sum()
    abi_tr = abi(tr.uretim_ton * 1000 / tr.agac_veren)
    karsi = birim.groupby("il").ABI.median().rename("ABI_ilce_medyan").to_frame().join(il)
    print(karsi.round(3).sort_values("ABI_il").to_string())
    print(f"ABI medyan: ilce {birim.ABI.median():.3f}, il {il.median():.3f}, 17 il toplami {abi_tr:.3f}; "
          f"ilce > il olan il sayisi {(karsi.ABI_ilce_medyan > karsi.ABI_il).sum()}/{len(karsi)}")
    w = t[(t.kesim == 6) & t.y.notna() & t[M].notna()].copy()
    w["mutlak_log"] = np.abs(np.log((w.y + E) / (w[M] + E)))
    h = w.groupby("birim_id").mutlak_log.mean().rename("ort_mutlak_log_hata").reset_index().merge(birim, on="birim_id")
    r = spearmanr(h.ABI, h.ort_mutlak_log_hata)
    print(f"birim ABI ~ ortalama mutlak log hata (1 Haziran): rho {r[0]:+.3f} (p {r[1]:.4f}, n {len(h)})")
    birim.merge(h[["birim_id", "ort_mutlak_log_hata"]], on="birim_id", how="left").to_csv(OUT / "istatistik_abi.csv", index=False)


if __name__ == "__main__":
    main()
