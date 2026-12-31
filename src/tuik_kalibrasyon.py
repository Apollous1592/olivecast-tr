"""
TUIK resmi ulusal tahminine gore birim tahminlerinin kalibrasyonu (model v2).

Tahmin tarihinden once yayimlanmis en guncel TUIK tahmini (Bitkisel Uretim 2. Tahmini, Ekim sonu; yoksa 1. Tahmini,
Mayis sonu) ile ulusal degisim orani r_tuik = tahmin_Y / kesin_{Y-1} hesaplanir. Modelin birim tahminlerinin ima
ettigi degisim r_model = sum(agac x tahmin) / sum(agac x verim_{Y-1}) olmak uzere tum birim tahminleri
s = r_tuik / r_model ile carpilir (alfa = 1). Boylece ulusal duzey TUIK'ten, birimler arasi dagilim modelden gelir.
Yalnizca birimlerin Y-1 verimi biliniyorsa (ufuk 1, kesim >= 5) uygulanir.

Dogrulama (rolling-origin 2012-2025, src/deneyler/v2_tuik.py): birim wMAPE 1 Haziran 0.351 -> 0.330 (TUIK 1. tahmin),
1 Kasim 0.350 -> 0.306 (TUIK 2. tahmin). Veri: data/raw/tuik_tahmin/zeytin_tahminleri.csv (src/tuik_bulten_kontrol.py her gun gunceller).
"""
import datetime as dt
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DOSYA = ROOT / "data/raw/tuik_tahmin/zeytin_tahminleri.csv"


def tuik_serisi():
    t = pd.read_csv(DOSYA)
    t = t[(t.kaynak == "TÜİK") & (t.tur == "toplam")]
    out = {}
    for tur in ("1_tahmin", "2_tahmin", "kesin"):
        s = t[t.tahmin_turu == tur].set_index("yil")
        out[tur] = s.zeytin_ton.astype(float)
        out[tur + "_tarih"] = pd.to_datetime(s.yayin_tarihi)
    return out


def kesim_tarihi(Y, k):
    return pd.Timestamp(dt.date(Y, k, 1) if k >= 1 else dt.date(Y - 1, 12 + k, 1))


def oran(Y, tarih, turler=("2_tahmin", "1_tahmin")):
    """(r_tuik, kaynak) ya da (nan, None): tarihten once yayimlanmis en guncel TUIK tahmini / kesin Y-1."""
    if not DOSYA.exists():
        return np.nan, None
    s = tuik_serisi()
    tarih = pd.Timestamp(tarih)
    onceki = s["kesin"].get(Y - 1, np.nan)
    if not (onceki > 0) or s["kesin_tarih"].get(Y - 1, tarih) >= tarih:
        return np.nan, None
    for tur in turler:
        if Y in s[tur].index and s[tur + "_tarih"][Y] < tarih:
            return float(s[tur][Y] / onceki), f"TÜİK {tur.replace('_', '. ')} {s[tur + '_tarih'][Y].date()}"
    return np.nan, None


def carpan(tahmin, onceki_verim, agac, r_tuik):
    """Butun birimlere uygulanacak tek carpan s = r_tuik / r_model."""
    a, t, o = (pd.Series(np.asarray(x, dtype=float)) for x in (agac, tahmin, onceki_verim))
    m = a.notna() & t.notna() & o.notna()
    r_model = float((a[m] * t[m]).sum() / (a[m] * o[m]).sum()) if m.any() else np.nan
    return r_tuik / r_model if np.isfinite(r_tuik) and np.isfinite(r_model) and r_model > 0 else 1.0
