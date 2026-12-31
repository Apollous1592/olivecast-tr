"""
Dogrulama tahminlerinden (data/model/dogrulama_tahminleri.csv.gz) rapor metrikleri. Model egitmez.

1) Yil bazli wMAPE: tum dogrulama yillari (v2: 2012-2025) ve yol haritasindaki 2016-2022 bolmesi (config/veri_hazirlama.json)
2) 17 il toplam uretim hatasi (yil bazinda)
3) Aralik kapsamasi: toplam uretimde P5-P95 (model_tahmin.ARALIK), bir-yil-disarida (her yil, diger yillarin gercek/tahmin
   oranlarindan kurulan aralikla) -> gercek deger araliga kac yilda dustu (hedef ~%80)

  python src/dogrulama_ozeti.py
Cikti: data/model/dogrulama_ozeti.json ve ekrana tablo
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
M = ROOT / "data/model"


def wmape(y, f, w):
    m = y.notna() & f.notna() & w.notna()
    return float((w[m] * (y[m] - f[m]).abs()).sum() / (w[m] * y[m].abs()).sum())


def operasyonel_model(dk):
    modeller = set(dk.model)
    for m in ("arama|secili+tuik", "arama|secili"):
        if m in modeller:
            return m
    return dk[dk.model.str.contains(r"\|")].sort_values("wmape").iloc[0].model


def main():
    dog = pd.read_csv(M / "dogrulama.csv")
    t = pd.read_csv(M / "dogrulama_tahminleri.csv.gz")
    pan = pd.read_csv(ROOT / "data/il17/olive_birim_panel_il17.csv")
    agac = pan[pan.tur == "toplam"][["birim_id", "yil", "agac_veren"]]
    t = t.merge(agac, on=["birim_id", "yil"], how="left", validate="many_to_one")
    cfg = json.loads((ROOT / "config/veri_hazirlama.json").read_text(encoding="utf-8"))
    yh = set(cfg.get("dogrulama_yillari", range(2016, 2023)))
    out = []
    for k, dk in dog.groupby("kesim"):
        tk = t[t.kesim == k]
        best = operasyonel_model(dk)
        for m in [best, "ort3"]:
            v_all = tk.dropna(subset=["y", m])
            yil = pd.Series({y: wmape(g.y, g[m], g.uretim_ton) for y, g in v_all.groupby("yil")})
            yil_ton = pd.Series({y: wmape(g.y, g[m], g.agac_veren) for y, g in v_all.groupby("yil")})
            v = v_all[v_all.y > 0].assign(tah=lambda x: x.uretim_ton * x[m] / x.y)
            g = v.groupby("yil")[["uretim_ton", "tah"]].sum()
            oran = g.uretim_ton / g.tah
            # bir-yil-disarida aralik kapsamasi (yalnizca model icin anlamli)
            kap = []
            for y in g.index:
                r = oran.drop(y)
                lo, hi = g.tah[y] * np.percentile(r, 5), g.tah[y] * np.percentile(r, 95)
                kap.append(lo <= g.uretim_ton[y] <= hi)
            out.append(dict(kesim=int(k), model=m,
                            wmape_toplu=round(wmape(v_all.y, v_all[m], v_all.uretim_ton), 4),
                            yil_ort_tum=round(float(yil.mean()), 4),
                            yil_ort_2016_2022=round(float(yil[yil.index.isin(yh)].mean()), 4),
                            wmape_ton_toplu=round(wmape(v_all.y, v_all[m], v_all.agac_veren), 4),
                            yil_ort_ton_tum=round(float(yil_ton.mean()), 4),
                            toplam_ort_hata_pct=round(float((1 / oran - 1).abs().mean() * 100), 1),
                            toplam_medyan_hata_pct=round(float((1 / oran - 1).abs().median() * 100), 1),
                            en_kotu_yil=int((1 / oran - 1).abs().idxmax()),
                            aralik_kapsama=f"{sum(kap)}/{len(kap)}"))
    o = pd.DataFrame(out)
    print(o.to_string(index=False))
    (M / "dogrulama_ozeti.json").write_text(o.to_json(orient="records", force_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
