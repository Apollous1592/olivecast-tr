"""
Egitilmis operasyonel modellerin diske kaydi ve yeniden yuklenmesi.

model_tahmin.py her hedef yil ve tahmin tarihi (kesim) icin secili modeli egitir ve buraya kaydeder:
  data/model/egitilmis/<yil>_kesim<k>/
    xgb_<i>.json        XGBoost (XGBRegressor.save_model, surumden bagimsiz JSON)
    hgb_<i>.joblib      scikit-learn HistGradientBoostingRegressor
    meta.json           ozellikler (sirali), hedef, kayip, egitim yillari, dogrulama skoru, TUIK kalibrasyonu, surumler
    girdi.csv           hedef yilin ozellik satirlari (birim_id + ozellikler; iklim senaryosu)
Topluluk modellerinde tahmin, uyelerin aritmetik ortalamasidir; sonuc TUIK kalibrasyon carpaniyla carpilir.

Yukleyip tahmin:
  python src/model_kaydet.py data/model/egitilmis/2026_kesim10              # girdi.csv ile
  python src/model_kaydet.py data/model/egitilmis/2026_kesim10 --girdi ozellikler.csv
"""
import argparse
import json
import platform
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import sklearn
import xgboost
from xgboost import XGBRegressor

ROOT = Path(__file__).resolve().parents[1]
DIZIN = ROOT / "data/model/egitilmis"


def uyeler(mdl):
    return list(getattr(mdl, "modeller", [mdl]))


def kaydet(mdl, feats, Y, k, tr, te, meta):
    d = DIZIN / f"{Y}_kesim{k}"
    d.mkdir(parents=True, exist_ok=True)
    for f in d.glob("*"):
        f.unlink()
    dosyalar = []
    for i, m in enumerate(uyeler(mdl)):
        if isinstance(m, XGBRegressor):
            ad = f"xgb_{i}.json"
            m.save_model(d / ad)
        else:
            ad = f"hgb_{i}.joblib"
            joblib.dump(m, d / ad, compress=3)
        dosyalar.append(ad)
    te[["birim_id"] + feats].to_csv(d / "girdi.csv", index=False)
    meta = {**meta, "hedef_yil": Y, "kesim": k, "ozellikler": feats, "model_dosyalari": dosyalar,
            "birlesim": "aritmetik ortalama", "egitim_yillari": [int(tr.yil.min()), int(tr.yil.max())],
            "egitim_satiri": int(len(tr)), "birim_sayisi_egitim": int(tr.birim_id.nunique()),
            "surumler": {"python": platform.python_version(), "scikit-learn": sklearn.__version__,
                         "xgboost": xgboost.__version__, "pandas": pd.__version__}}
    (d / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    return d


def yukle(d):
    d = Path(d)
    meta = json.loads((d / "meta.json").read_text(encoding="utf-8"))
    ms = []
    for ad in meta["model_dosyalari"]:
        if ad.endswith(".json"):
            m = XGBRegressor()
            m.load_model(d / ad)
        else:
            m = joblib.load(d / ad)
        ms.append(m)
    return ms, meta


def tahmin(d, X=None):
    ms, meta = yukle(d)
    if X is None:
        X = pd.read_csv(Path(d) / "girdi.csv")
    p = np.mean([m.predict(X[meta["ozellikler"]]) for m in ms], axis=0)
    p = np.clip(p, 0, None) * meta.get("tuik_kalibrasyon_carpani", 1.0)
    return pd.DataFrame({"birim_id": X.birim_id, "verim_tahmin_kg": p.round(3)})


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("dizin")
    ap.add_argument("--girdi")
    a = ap.parse_args()
    X = pd.read_csv(a.girdi) if a.girdi else None
    print(tahmin(a.dizin, X).to_string(index=False))


if __name__ == "__main__":
    main()
