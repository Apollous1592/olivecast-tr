"""
OliveCast-TR — Tek komutla canli model calistirma demosu.

Egitilmis modelleri (data/model/egitilmis/) diskten yukler, 123 harmonize ilce birimi
icin canli verim (kg/agac) ve uretim (ton) tahmini uretir, il/ilce ozetini ve SHAP
aciklamalarini gosterir. API anahtari veya ek indirme gerektirmez.

Kullanim:
  python run_demo.py                      # 2026 canli tahmin ozeti + 17 il tablosu
  python run_demo.py --yil 2027           # 2027 erken ufuk (Y-1) canli tahmini
  python run_demo.py --il Izmir           # secili ildeki tum birimlerin detayli tahmini
  python run_demo.py --ilce Edremit       # tek ilce/birim karti + SHAP etkenleri
  python run_demo.py --test               # 27 otomatik sizinti ve tutarlilik testini calistir
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import warnings
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from xgboost import XGBRegressor

ROOT = Path(__file__).resolve().parent
MODEL_DIR = ROOT / "data" / "model"

TR_MAP = str.maketrans("çğıöşüÇĞİÖŞÜ", "cgiosuCGIOSU")


def norm(text: str) -> str:
    return str(text).translate(TR_MAP).casefold().strip()


def find_model_dir(year: int) -> Path:
    eg_dir = MODEL_DIR / "egitilmis"
    durum_path = MODEL_DIR / "tahmin_durumu.json"
    if durum_path.exists():
        durum = json.loads(durum_path.read_text(encoding="utf-8"))
        for item in durum.get("ozet", []):
            if int(item.get("yil", -1)) == year and "kesim_no" in item:
                cand = eg_dir / f"{year}_kesim{item['kesim_no']}"
                if cand.exists():
                    return cand
    cands = sorted(eg_dir.glob(f"{year}_kesim*"))
    if not cands:
        raise FileNotFoundError(f"{year} yili icin egitilmis model klasoru bulunamadi: {eg_dir}")
    return cands[-1]


def run_live_inference(year: int) -> tuple[pd.DataFrame, dict, list[str]]:
    mdir = find_model_dir(year)
    meta = json.loads((mdir / "meta.json").read_text(encoding="utf-8"))
    X = pd.read_csv(mdir / "girdi.csv")
    feats = meta["ozellikler"]

    preds = []
    notes: list[str] = []
    for fname in meta["model_dosyalari"]:
        fpath = mdir / fname
        if fname.endswith(".json"):
            m = XGBRegressor()
            m.load_model(fpath)
            preds.append(m.predict(X[feats]))
        else:
            try:
                with warnings.catch_warnings():
                    warnings.simplefilter("ignore")
                    m = joblib.load(fpath)
                preds.append(m.predict(X[feats]))
            except Exception as exc:
                notes.append(
                    f"Uyari: {fname} bu scikit-learn surumunde yuklenemedi ({type(exc).__name__}); "
                    "birebir yeniden uretim icin requirements.txt surumlerini kullanin. "
                    "Diger topluluk uyeleriyle devam ediliyor."
                )

    if not preds:
        raise RuntimeError("Hicbir model uyesi yuklenemedi. Lutfen requirements.txt paketlerini kurun.")

    raw_yield = np.clip(np.mean(preds, axis=0).astype(np.float64), 0.0, None)
    mult = float(meta.get("tuik_kalibrasyon_carpani", 1.0))
    cal_yield = np.round(raw_yield * mult, 2)

    live_df = pd.DataFrame({
        "birim_id": X["birim_id"],
        "canli_verim_kg": cal_yield,
        "ham_verim_kg": np.round(raw_yield, 2),
    })

    ref_path = MODEL_DIR / f"tahmin_{year}.csv"
    if ref_path.exists():
        ref = pd.read_csv(ref_path)
        cols = [
            "birim_id", "il", "birim_adi", "verim_alt", "verim_ust",
            "agac_veren_son", "ort3", "son_bilinen_verim",
        ]
        cols = [c for c in cols if c in ref.columns]
        df = live_df.merge(ref[cols], on="birim_id", how="left")
    else:
        df = live_df
        df["il"] = "-"
        df["birim_adi"] = df["birim_id"]
        df["agac_veren_son"] = np.nan

    df["canli_uretim_ton"] = (df["canli_verim_kg"] * df["agac_veren_son"] / 1000.0).round(1)
    if "verim_alt" in df.columns and "verim_ust" in df.columns:
        df["uretim_alt_ton"] = (df["verim_alt"] * df["agac_veren_son"] / 1000.0).round(1)
        df["uretim_ust_ton"] = (df["verim_ust"] * df["agac_veren_son"] / 1000.0).round(1)

    exp_path = MODEL_DIR / f"aciklama_{year}.csv"
    if exp_path.exists():
        exp = pd.read_csv(exp_path)
        keep = [c for c in ("birim_id", "artiran", "azaltan") if c in exp.columns]
        df = df.merge(exp[keep], on="birim_id", how="left")

    return df, meta, notes


def print_summary(df: pd.DataFrame, meta: dict, year: int, notes: list[str]) -> None:
    total_mt = df["canli_uretim_ton"].sum() / 1e6
    tuik_src = meta.get("tuik_kaynak") or "yok (yalniz model)"
    agg_low_mt = agg_high_mt = None
    durum_path = MODEL_DIR / "tahmin_durumu.json"
    if durum_path.exists():
        durum = json.loads(durum_path.read_text(encoding="utf-8"))
        for item in durum.get("ozet", []):
            if int(item.get("yil", -1)) == year:
                if item.get("uretim_alt_ton") and item.get("uretim_ust_ton"):
                    agg_low_mt = float(item["uretim_alt_ton"]) / 1e6
                    agg_high_mt = float(item["uretim_ust_ton"]) / 1e6
    print("=" * 76)
    print(f"OliveCast-TR | Canli Model Tahmini — {year} Hasat Yili")
    print("=" * 76)
    print(f"Model klasoru : data/model/egitilmis/{year}_kesim{meta['kesim']}")
    print(f"Model uyeleri : {', '.join(meta['model_dosyalari'])}  ({len(meta['ozellikler'])} ozellik)")
    print(f"Egitim araligi: {meta['egitim_yillari'][0]}–{meta['egitim_yillari'][1]} ({meta['egitim_satiri']} satir, {meta['birim_sayisi_egitim']} birim)")
    print(f"TUIK kalibr.  : x{meta.get('tuik_kalibrasyon_carpani', 1.0):.3f} ({tuik_src})")
    print(f"123 birim top.: {total_mt:.2f} milyon ton ({df['canli_uretim_ton'].sum():,.0f} ton)")
    if agg_low_mt is not None and agg_high_mt is not None:
        print(f"P5–P95 araligi: {agg_low_mt:.2f}–{agg_high_mt:.2f} milyon ton (toplam aralik)")
    for note in notes:
        print(f"\n[!] {note}")
    print("-" * 76)

    prov = (
        df.groupby("il", as_index=False)
        .agg(
            birim=("birim_id", "count"),
            ort_verim_kg=("canli_verim_kg", "mean"),
            uretim_ton=("canli_uretim_ton", "sum"),
        )
        .sort_values("uretim_ton", ascending=False)
    )
    prov["ort_verim_kg"] = prov["ort_verim_kg"].round(1)
    prov["uretim_bin_ton"] = (prov["uretim_ton"] / 1000.0).round(1)
    show = prov[["il", "birim", "ort_verim_kg", "uretim_bin_ton"]].rename(
        columns={
            "il": "Il",
            "birim": "Birim",
            "ort_verim_kg": "Ort. Verim (kg/agac)",
            "uretim_bin_ton": "Tahmin (bin ton)",
        }
    )
    print(show.to_string(index=False))
    print("-" * 76)
    print("Ipucu: Il veya ilce detayi icin -> python run_demo.py --il Izmir  |  --ilce Edremit")


def print_filtered(df: pd.DataFrame, year: int, il: str | None, ilce: str | None, top: int) -> None:
    sub = df.copy()
    if il:
        q = norm(il)
        sub = sub[sub["il"].map(norm).str.contains(q, na=False)]
    if ilce:
        q = norm(ilce)
        mask = sub["birim_adi"].map(norm).str.contains(q, na=False) | sub["birim_id"].map(norm).str.contains(q, na=False)
        sub = sub[mask]

    if sub.empty:
        print("Eslesen il/ilce bulunamadi. Mevcut iller:", ", ".join(sorted(df["il"].dropna().unique())))
        sys.exit(1)

    sub = sub.sort_values("canli_uretim_ton", ascending=False)
    if top > 0:
        sub = sub.head(top)

    print(f"\nOliveCast-TR | {year} Canli Tahmin Sonuclari ({len(sub)} birim)")
    print("=" * 76)
    cols = ["il", "birim_adi", "canli_verim_kg", "canli_uretim_ton"]
    rename = {
        "il": "Il",
        "birim_adi": "Birim / Ilce",
        "canli_verim_kg": "Verim (kg/agac)",
        "canli_uretim_ton": "Uretim (ton)",
    }
    if "verim_alt" in sub.columns and "verim_ust" in sub.columns:
        sub = sub.copy()
        sub["aralik_kg"] = sub.apply(lambda r: f"{r['verim_alt']:.1f}–{r['verim_ust']:.1f}", axis=1)
        cols.insert(3, "aralik_kg")
        rename["aralik_kg"] = "P5–P95 (kg)"
    print(sub[cols].rename(columns=rename).to_string(index=False))

    if "artiran" in sub.columns and len(sub) <= 10:
        print("\nEn guclu model etkenleri (SHAP):")
        for _, r in sub.iterrows():
            print(f"  * {r['birim_adi']} ({r['il']}): {r['canli_verim_kg']:.1f} kg/agac | {r['canli_uretim_ton']:,.0f} ton")
            if pd.notna(r.get("artiran")):
                print(f"      + Artiran : {r['artiran']}")
            if pd.notna(r.get("azaltan")):
                print(f"      - Azaltan : {r['azaltan']}")


def main() -> None:
    ap = argparse.ArgumentParser(description="OliveCast-TR canli model demosu")
    ap.add_argument("--yil", type=int, default=2026, choices=[2026, 2027], help="Tahmin yili (varsayilan: 2026)")
    ap.add_argument("--il", type=str, default=None, help="Il adiyla filtrele (or. Izmir, Aydin, Manisa)")
    ap.add_argument("--ilce", type=str, default=None, help="Ilce/birim adiyla filtrele (or. Edremit, Akhisar)")
    ap.add_argument("--top", type=int, default=0, help="En yuksek N birimi goster")
    ap.add_argument("--test", action="store_true", help="27 otomatik testi de calistir")
    args = ap.parse_args()

    df, meta, notes = run_live_inference(args.yil)
    if args.il or args.ilce or args.top > 0:
        print_filtered(df, args.yil, args.il, args.ilce, args.top)
    else:
        print_summary(df, meta, args.yil, notes)

    if args.test:
        print("\n" + "=" * 76)
        print("27 otomatik sizinti ve tutarlilik testi calistiriliyor...")
        print("=" * 76)
        rc = subprocess.call([sys.executable, "-m", "pytest", "tests/", "-q"], cwd=str(ROOT))
        sys.exit(rc)


if __name__ == "__main__":
    main()
