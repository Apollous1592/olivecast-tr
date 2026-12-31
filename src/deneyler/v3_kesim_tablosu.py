"""
TUIK kalibrasyonsuz secili modelin 1 Haziran / 1 Eylul / 1 Kasim kesimlerindeki dogrulama olcutleri (model egitmez).

Kayitli dogrulama tahminlerinden (data/model/dogrulama_tahminleri.csv.gz, 2012-2025, 123 birim) calisir. Uc kesim de
h = 1'dir (Y-1 verimi bilinir); kesimler arasindaki fark yalniz Haziran sonrasi hava bilgisinden gelir. Karsilastirma
icin ayni satirlarda ort3 ve TUIK kalibrasyonlu model de verilir.
  python src/deneyler/v3_kesim_tablosu.py
Cikti: data/model/v2/kesim_kalibrasyonsuz.csv
"""
import sys
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # src/
sys.path.insert(0, str(Path(__file__).resolve().parent))  # src/deneyler/

import model_tahmin as mt  # noqa: E402
from v3_hata_analizi import olcutler, panel  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "data/model/v2"
KESIMLER = (6, 9, 11)
YONTEMLER = ("ort3", "arama|secili", "arama|secili+tuik")


def main():
    warnings.simplefilter("ignore", category=FutureWarning)
    t = pd.read_csv(ROOT / "data/model/dogrulama_tahminleri.csv.gz")
    P = panel()[["birim_id", "yil", "agac_veren"]]
    t = t.merge(P, on=["birim_id", "yil"], how="left", validate="many_to_one")
    rows = []
    for k in KESIMLER:
        v = t[(t.kesim == k) & t.y.notna() & t.ort3.notna() & t["arama|secili"].notna()].copy()
        assert v.agac_veren.notna().all(), "panelde agac sayisi eksik"
        for m in YONTEMLER:
            r = dict(kesim=mt.KESIM_AD[k], yontem=m, **olcutler(v.y, v[m], v.uretim_ton, v.yil))
            x = v[v.yil != 2024]
            r["wMAPE_yil_ort_2024_haric"] = round(float(x.groupby("yil").apply(
                lambda g: mt.wmape(g.y, g[m], g.uretim_ton)).mean()), 4)
            g = v.assign(f_ton=v[m] * v.agac_veren / 1000).groupby("yil")[["uretim_ton", "f_ton"]].sum()
            e = g.f_ton / g.uretim_ton - 1
            r["toplam_hata_ort_pct"] = round(float(e.abs().mean() * 100), 1)
            r["toplam_hata_medyan_pct"] = round(float(e.abs().median() * 100), 1)
            r["toplam_hata_2024_pct"] = round(float(e.get(2024, np.nan) * 100), 1)
            rows.append(r)
    T = pd.DataFrame(rows)
    T.to_csv(OUT / "kesim_kalibrasyonsuz.csv", index=False)
    print(T.to_string(index=False))


if __name__ == "__main__":
    main()
