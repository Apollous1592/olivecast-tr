"""
Zaman serisi temel modelleri (sifir egitim): Chronos-2, TiRex, TabPFN v2 (tablo regresyonu).

Dogrulama 2012-2025, ayni ileriye donuk duzen: hedef yil Y icin yalniz Y-h ve oncesi yillar.
  h = 2: 1 Kasim (Y-1) [kayitli kesim -1 ile karsilastirilir], h = 1: 1 Haziran, TUIK'siz [kesim 6]
Modeller:
  chronos2_tek     : Chronos-2, her birim ayri (cross_learning=False), medyan
  chronos2_grup    : Chronos-2, butun birimler tek grup (cross_learning=True; grup dikkati seriler arasi bilgi paylasir)
  chronos2_grup_hava: chronos2_grup + 7 hava anomalisi (gecmis ve gelecekte bilinen kovaryat; HAVA)
  tirex            : TiRex (tek degiskenli), ortalama
  tabpfn_gecikme   : TabPFN v2 regresoru, secili modelin gecikme ozellikleriyle (lag1-3, ort3, agac_log, yil, il_kod),
                     egitim mt.egitim_penceresi ile (yil <= Y - h), 352 birim
  ortalama_*       : secili model ile her temel modelin esit agirlikli ortalamasi
Seriler: 2004'ten itibaren eksik yili olmayan birimler (degerlendirilen 123 birimin hepsi tam).
Olcutler: yil ortalamasi wMAPE (mevcut olcut, agirlik gercek uretim) ve ton wMAPE (agirlik meyve veren agac);
secili modele gore eslestirilmis yil farki, SE ve HLN duzeltmeli Diebold-Mariano p.
  python src/deneyler/v3_tsfm.py [--modeller chronos2_tek,chronos2_grup,chronos2_grup_hava,tirex,tabpfn_gecikme]
  (torch, chronos-forecasting, tirex-ts, tabpfn gerekir)
Cikti: data/model/v2/tsfm.csv, tsfm_tahmin.csv.gz
"""
import argparse
import sys
import time
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
import torch
from scipy.stats import t as t_dag

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # src/: operasyonel moduller

import model_tahmin as mt  # noqa: E402
import ozellik_uret as oz  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "data/model/v2"
YILLAR = range(2012, 2026)
KESIM = {2: -1, 1: 6}
M = "arama|secili"
# fenolojik donemleri kapsayan hava anomalileri (secili ozellik setinden): onceki yaz sicagi, kis soguklamasi,
# Mart donu, ciceklenme sicakligi ve yagisi, yaz sicagi, su yili yagisi
HAVA = ["oyaz_sicak35_an", "kis_soguksaat_an", "mart_don_an", "cicek_tmax_an", "cicek_yagis_an", "yaz_sicak35_an",
        "hidro_yagis_an"]


def hln(d):
    d = np.asarray(d, float)
    T = len(d)
    s = d.mean() / np.sqrt(d.var(ddof=1) / T) * np.sqrt((T - 1) / T)
    return 2 * t_dag.sf(abs(s), T - 1)


def seriler(d):
    v = d.dropna(subset=["y"])
    c = v.groupby("birim_id").yil.agg(["min", "max", "count"])
    tam = c[(c["max"] - c["min"] + 1 == c["count"]) & (c["max"] == 2025)].index
    s = v[v.birim_id.isin(tam)][["birim_id", "yil", "y"]].sort_values(["birim_id", "yil"])
    print(f"seriler: {len(tam)} tam birim (eksik yilli {c.shape[0] - len(tam)} birim disarida)")
    return s


def chronos_tahmin(p, S, Y, h, grup):
    ctx = S[S.yil <= Y - h]
    ctx = ctx[ctx.groupby("birim_id").yil.transform("size") >= 3]
    df = pd.DataFrame({"id": ctx.birim_id, "timestamp": pd.to_datetime(ctx.yil.astype(str) + "-01-01"), "target": ctx.y})
    out = p.predict_df(df, prediction_length=h, id_column="id", timestamp_column="timestamp", target="target",
                       cross_learning=grup, batch_size=1024, freq="YS")
    out = out[out.timestamp.dt.year == Y]
    return pd.Series(out["predictions"].to_numpy(), index=out["id"].to_numpy())


def chronos_hava_tahmin(p, S, H, Y, h):
    """Chronos-2 grup + hava kovaryatlari. H: her (birim, yil) icin tahmin tarihinde bilinen hava ozellikleri
    (mt.veri; gozlenmemis aylar ECMWF / klimatoloji). Gecmis yillar gecmis kovaryat, Y-h+1..Y yillari
    future_df ile gelecekte bilinen kovaryat olarak verilir. 2004-2005 anomalileri NaN (Chronos-2 eksik kabul eder)."""
    ctx = S[S.yil <= Y - h]
    ctx = ctx[ctx.groupby("birim_id").yil.transform("size") >= 3]
    ctx = ctx.merge(H, on=["birim_id", "yil"], how="left")
    gel = pd.DataFrame([(b, y) for b in ctx.birim_id.unique() for y in range(Y - h + 1, Y + 1)], columns=["birim_id", "yil"])
    gel = gel.merge(H, on=["birim_id", "yil"], how="left")
    if gel[HAVA].isna().any().any():
        raise ValueError(f"{Y}: gelecek kovaryatta NaN: {gel[HAVA].isna().sum()[lambda x: x > 0].to_dict()}")
    zaman = lambda y: pd.to_datetime(y.astype(str) + "-01-01")  # noqa: E731
    df = ctx.assign(id=ctx.birim_id, timestamp=zaman(ctx.yil), target=ctx.y)[["id", "timestamp", "target"] + HAVA]
    fu = gel.assign(id=gel.birim_id, timestamp=zaman(gel.yil))[["id", "timestamp"] + HAVA]
    out = p.predict_df(df, future_df=fu, prediction_length=h, id_column="id", timestamp_column="timestamp",
                       target="target", cross_learning=True, batch_size=1024, freq="YS")
    out = out[out.timestamp.dt.year == Y]
    return pd.Series(out["predictions"].to_numpy(), index=out["id"].to_numpy())


def tirex_tahmin(m, S, Y, h):
    ctx = S[S.yil <= Y - h]
    ids, diz = [], []
    for b, g in ctx.groupby("birim_id"):
        if len(g) >= 3:
            ids.append(b)
            diz.append(torch.tensor(g.y.to_numpy(), dtype=torch.float32))
    L = max(len(x) for x in diz)
    X = torch.full((len(diz), L), float("nan"))
    for i, x in enumerate(diz):
        X[i, L - len(x):] = x  # sola NaN dolgu: kisa seriler
    _, mean = m.forecast(context=X, prediction_length=h)
    mean = mean.reshape(len(ids), -1)  # tek adimda TiRex 1 boyutlu dondurur
    return pd.Series(mean[:, h - 1].numpy(), index=ids)


def tabpfn_tahmin(D, Y, h, feats):
    from tabpfn import TabPFNRegressor
    from tabpfn.constants import ModelVersion
    tr = mt.egitim_penceresi(D, Y, KESIM[h])
    tr = tr[tr.y.notna() & tr.ort3.notna()]
    te = D[(D.yil == Y) & D.il17]
    # secili GBM ile ayni girdi: eksik gecikmeler doldurulmaz, TabPFN de XGBoost gibi NaN'i kendisi isler
    n_tr, n_te = int(tr[feats].isna().any(axis=1).sum()), int(te[feats].isna().any(axis=1).sum())
    if n_tr or n_te:
        print(f"   TabPFN {Y} h={h}: eksik ozellikli satir egitim {n_tr}/{len(tr)}, test {n_te}/{len(te)}", flush=True)
    r = TabPFNRegressor.create_default_for_version(ModelVersion.V2, device="cpu", random_state=42,
                                                 ignore_pretraining_limits=True)  # CPU, ~5.700 satir: alt orneklem yok
    r.fit(tr[feats].to_numpy(), tr.y.to_numpy())
    return pd.Series(np.clip(r.predict(te[feats].to_numpy()), 0, None), index=te.birim_id.to_numpy())


def main():
    warnings.simplefilter("ignore")
    ap = argparse.ArgumentParser()
    ap.add_argument("--sadece-degerlendir", action="store_true", help="kayitli tsfm_tahmin.csv.gz'den yalniz olcutler")
    ap.add_argument("--modeller", default="chronos2_tek,chronos2_grup,tirex",
                    help="virgulle; tabpfn_gecikme CPU'da yavas (yil basina dakikalar), ayri calistirilabilir")
    a = ap.parse_args()
    istenen = a.modeller.split(",")
    torch.set_num_threads(4)
    OUT.mkdir(parents=True, exist_ok=True)
    mt.GENIS = True
    mt.SECILI = mt.secili_yukle(True)
    d = mt.panel(True)
    S = seriler(d)
    chronos = tirex = None
    if not a.sadece_degerlendir and any(m.startswith("chronos") for m in istenen):
        from chronos import BaseChronosPipeline
        chronos = BaseChronosPipeline.from_pretrained("amazon/chronos-2", device_map="cpu")
    if not a.sadece_degerlendir and "tirex" in istenen:
        from tirex import load_model
        tirex = load_model("NX-AI/TiRex", device="cpu")
    G = oz.izgara(oz.aylik_tablo(), 2026)
    kayit = pd.read_csv(ROOT / "data/model/dogrulama_tahminleri.csv.gz")
    A = d[["birim_id", "yil", "agac_veren"]]
    P = []
    for h, k in (KESIM.items() if not a.sadece_degerlendir else []):
        D = mt.veri(d, G, k, 2025)
        H = D[D.yil >= 2004][["birim_id", "yil"] + HAVA]
        D = D[D.yil >= 2006]
        feats = mt.ozellik_setleri(D)["gecikme"]
        for Y in YILLAR:
            t0 = time.time()
            yap = {"chronos2_tek": lambda: chronos_tahmin(chronos, S, Y, h, False),
                   "chronos2_grup": lambda: chronos_tahmin(chronos, S, Y, h, True),
                   "chronos2_grup_hava": lambda: chronos_hava_tahmin(chronos, S, H, Y, h),
                   "tirex": lambda: tirex_tahmin(tirex, S, Y, h),
                   "tabpfn_gecikme": lambda: tabpfn_tahmin(D, Y, h, feats)}
            f = pd.DataFrame({m: yap[m]() for m in istenen}).clip(lower=0)
            f.index.name = "birim_id"
            P.append(f.reset_index().assign(yil=Y, kesim=k))
            print(f"h={h} {Y} {time.time() - t0:.0f}s", flush=True)
    dosya = OUT / "tsfm_tahmin.csv.gz"
    if a.sadece_degerlendir:
        P = pd.read_csv(dosya)
    else:
        P = pd.concat(P)
    if not a.sadece_degerlendir and dosya.exists():  # baska modellerin onceki tahminleri korunur, ayni model yeniden yazilir
        eski = pd.read_csv(dosya)
        eski = eski.drop(columns=[c for c in istenen if c in eski])
        P = eski.merge(P, on=["birim_id", "yil", "kesim"], how="outer") if len(eski.columns) > 3 else P
    if not a.sadece_degerlendir:
        P.to_csv(dosya, index=False)

    modeller = [m for m in ("chronos2_tek", "chronos2_grup", "chronos2_grup_hava", "tirex", "tabpfn_gecikme") if m in P]
    rows = []
    for h, k in KESIM.items():
        v = kayit[(kayit.kesim == k) & kayit.y.notna() & kayit[M].notna()][["birim_id", "yil", "y", "uretim_ton", "ort3", M]]
        v = v.merge(P[P.kesim == k], on=["birim_id", "yil"], how="left").merge(A, on=["birim_id", "yil"], how="left")
        if v.agac_veren.isna().any():
            raise ValueError(f"kesim {k}: agac sayisi eksik {int(v.agac_veren.isna().sum())} satir")
        bos = v[v[modeller].isna().any(axis=1)]
        if len(bos) > 10:
            raise ValueError(f"kesim {k}: {len(bos)} satirda temel model tahmini yok")
        if len(bos):  # seri basinda < 3 yillik gecmis: butun yontemlerden cikarilir (adil karsilastirma)
            print(f"UYARI kesim {k}: {len(bos)} birim-yil butun yontemlerden cikarildi: "
                  f"{bos.groupby('birim_id').yil.apply(list).to_dict()}")
            v = v.drop(bos.index)
        for m in modeller:
            v[f"ortalama_{m}"] = (v[M] + v[m]) / 2
        aday = ["ort3", M] + modeller + [f"ortalama_{m}" for m in modeller]
        yil = {o: {m: v.groupby("yil").apply(lambda g: mt.wmape(g.y, g[m], g[w])) for m in aday}
               for o, w in (("mevcut", "uretim_ton"), ("ton", "agac_veren"))}
        for m in aday:
            r = dict(kesim=k, ufuk=h, model=m)
            for o in ("mevcut", "ton"):
                a = yil[o][m]
                dd = a - yil[o][M]
                r[f"{o}_yil_ort"] = round(a.mean(), 4)
                r[f"{o}_fark"] = round(dd.mean(), 4)
                r[f"{o}_se"] = round(dd.std(ddof=1) / np.sqrt(len(dd)), 4) if m != M else np.nan
                r[f"{o}_p"] = round(hln(dd), 4) if m != M else np.nan
                r[f"{o}_iyi_yil"] = int((dd < 0).sum())
            r["fark_2024_haric_mevcut"] = round((yil["mevcut"][m] - yil["mevcut"][M]).drop(2024).mean(), 4)
            rows.append(r)
    R = pd.DataFrame(rows)
    R.to_csv(OUT / "tsfm.csv", index=False)
    print(R.to_string(index=False))


if __name__ == "__main__":
    main()
