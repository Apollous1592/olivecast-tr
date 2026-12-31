"""
TUIK MEDAS zeytin disa aktarimlarini (| ayracli, genis bicim) duzenler.

Kullanim (bu dosyanin yanina ya da baska klasore):
  py tuik_medas_duzenle.py "C:\\...\\Bitirme Projesi"      # klasordeki tum MEDAS CSV'lerini okur
  py tuik_medas_duzenle.py                                  # bu dosyanin klasorune bakar

Beklenen girdi: MEDAS "Meyveler" raporlari; satirlarda yil, sutunlarda "Il(Ilce)-kod".
Tur (yaglik/sofralik) dosya adindan degil, icindeki gosterge basligindan okunur.
Ciktilar (cikti klasoru: ./tuik_zeytin_cikti):
  olive_long.csv      il, ilce, kod, yil, gosterge, deger  (uzun bicim)
  olive_panel.csv     tur x ilce x yil, her gosterge ayri sutun (model tablosu)
  ilce_omur.csv       her ilce kodunun ilk/son yili, uretimi (sinir degisikligi icin)
  olive_medas.sqlite  ayni tablolar SQLite'ta (olive_long, olive_panel, ilce_omur)
  kalite_raporu.txt   otomatik denetim ozeti
"""
import csv, re, sqlite3, sys
from pathlib import Path
import numpy as np
import pandas as pd

GOS = {"Meyve Veren": "agac_veren", "Meyve Vermeyen": "agac_vermeyen",
       "Verim": "verim_kg", "Üretim": "uretim_ton"}


def tur_of(label):
    if "Yağlık" in label: return "yaglik"
    if "Sofralık" in label: return "sofralik"
    return "bilinmiyor"


def oku(path):
    rows = list(csv.reader(open(path, encoding="utf-8-sig"), delimiter="|"))
    hdr = next(i for i, r in enumerate(rows) if r and r[0].strip() == "Satırlar")
    cols = []
    for h in rows[hdr][3:]:
        m = re.match(r"^(.*)\((.*)\)-(\d+)$", h.strip())
        cols.append((m.group(1), m.group(2), int(m.group(3))) if m else None)
    out, g, tur = [], None, None
    for r in rows[hdr + 1:]:
        if not any(c.strip() for c in r): continue
        if len(r) > 1 and r[1].strip():
            g = next(v for k, v in GOS.items() if r[1].startswith(k))
            tur = tur_of(r[1])
        yil = int(r[2]); vals = r[3:]
        assert len(vals) == len(cols), f"{path.name}: sutun sayisi uyusmuyor"
        for c, v in zip(cols, vals):
            if c is None or v.strip() == "": continue
            out.append((tur, c[0], c[1], c[2], yil, g, float(v.replace(",", ".")), path.name))
    return out


def main():
    klasor = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent
    cikti = Path(__file__).resolve().parent / "tuik_zeytin_cikti"
    cikti.mkdir(exist_ok=True)
    rows = []
    for p in sorted(klasor.glob("*.csv")):
        try:
            head = p.read_text(encoding="utf-8-sig", errors="ignore")[:200]
        except OSError:
            continue
        if "Satırlar" not in head and "Sütunlar" not in head:
            continue
        rows += oku(p)
        print("okundu:", p.name)
    df = pd.DataFrame(rows, columns=["tur", "il", "ilce", "kod", "yil", "gosterge", "deger", "kaynak"])
    dup = df.duplicated(["tur", "kod", "yil", "gosterge"], keep=False)
    if dup.any():
        print(f"UYARI: {int(dup.sum())} satir cakisiyor (ayni dosya iki kez mi?), ilki tutuluyor")
        df = df.drop_duplicates(["tur", "kod", "yil", "gosterge"])
    df.drop(columns="kaynak").to_csv(cikti / "olive_long.csv", index=False, encoding="utf-8")

    w = (df.pivot_table(index=["tur", "il", "ilce", "kod", "yil"], columns="gosterge", values="deger")
           .reset_index().sort_values(["tur", "kod", "yil"]))
    w.columns.name = None
    w = w.rename(columns={"verim_kg": "verim_kg_tuik"})
    w["verim_kg_hesap"] = (w.uretim_ton * 1000 / w.agac_veren.replace(0, np.nan)).round(2)
    w["bayrak_uretim_var_agac_sifir"] = ((w.agac_veren == 0) & (w.uretim_ton > 0)).astype(int)
    w["bayrak_agac_var_uretim_sifir"] = ((w.uretim_ton == 0) & (w.agac_veren > 0)).astype(int)
    w["bayrak_verim_onceki_yilla_ayni"] = (w.groupby(["tur", "kod"]).verim_kg_tuik.diff() == 0).astype(int)
    w.to_csv(cikti / "olive_panel.csv", index=False, encoding="utf-8")

    omur = (w.groupby("kod").agg(il=("il", "first"), ilce=("ilce", "first"), ilk_yil=("yil", "min"),
                                 son_yil=("yil", "max"), yil_sayisi=("yil", "nunique"),
                                 toplam_uretim_ton=("uretim_ton", "sum")).reset_index())
    omur.to_csv(cikti / "ilce_omur.csv", index=False, encoding="utf-8")

    db = cikti / "olive_medas.sqlite"
    if db.exists(): db.unlink()
    con = sqlite3.connect(db)
    df.drop(columns="kaynak").to_sql("olive_long", con, index=False)
    w.to_sql("olive_panel", con, index=False)
    omur.to_sql("ilce_omur", con, index=False)
    con.execute("CREATE INDEX ix_panel ON olive_panel(tur, kod, yil)")
    con.execute("CREATE INDEX ix_long ON olive_long(tur, kod, yil, gosterge)")
    con.commit(); con.close()

    L = ["TUIK MEDAS ZEYTIN VERI DENETIMI", "=" * 40,
         f"satir (uzun): {len(df)}   panel satiri: {len(w)}   ilce kodu: {w.kod.nunique()}"]
    for t, x in w.groupby("tur"):
        L.append(f"{t}: yil {x.yil.min()}-{x.yil.max()}, ilce kodu {x.kod.nunique()}")
        L.append(x.groupby("yil").agg(ilce=("kod", "nunique"), uretim_ton=("uretim_ton", "sum"))
                  .astype(int).to_string())
    ok = w.dropna(subset=["verim_kg_hesap", "verim_kg_tuik"])
    L.append(f"\nTUIK verimi ile uretim/agac hesabi arasinda |fark|<=1 kg olan pay: "
             f"{((ok.verim_kg_hesap - ok.verim_kg_tuik).abs() <= 1).mean():.3f}")
    L.append(f"uretim>0 ama meyve veren agac=0: {int(w.bayrak_uretim_var_agac_sifir.sum())}")
    L.append(f"agac>0 ama uretim=0: {int(w.bayrak_agac_var_uretim_sifir.sum())}")
    L.append(f"2025'ten once biten ilce kodu: {(omur.son_yil < w.yil.max()).sum()}, "
             f"sonradan baslayan: {(omur.ilk_yil > w.yil.min()).sum()}")
    (cikti / "kalite_raporu.txt").write_text("\n".join(L), encoding="utf-8")
    print("\n".join(L)); print("\nCikti klasoru:", cikti)


if __name__ == "__main__":
    main()
