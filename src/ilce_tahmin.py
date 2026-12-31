"""
Birim tahminlerinden (data/model/tahmin_<yil>.csv) ilce bazinda tahmin tablosu.

Tek ilceli birimlerde birim = ilce. Birlesik birimlerde (data/processed/ilce_eslesme.csv, grup_mu=1) verim tahmini
birimin tahminidir (uyeler arasinda ayri verim modellenmez); uretim, her uye ilcenin son bilinen meyve veren agac
sayisiyla dagitilir. Birimin son verili yilinda kaydi olmayan (kapanmis/bolunmus) eski ilce kodlari disarida birakilir.

  python src/ilce_tahmin.py            # model_tahmin.py sonunda da cagrilir
Ciktilar: data/model/tahmin_ilce_<yil>.csv, data/model/tahmin_ilce_ozet.md
"""
import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
M = ROOT / "data/model"


def ilce_verisi():
    """ilce kodu x yil: toplam (yaglik + sofralik) uretim ve meyve veren agac."""
    long = pd.read_csv(ROOT / "data/processed/olive_long.csv")
    long = long[long.gosterge.isin(["uretim_ton", "agac_veren"]) & long.tur.isin(["yaglik", "sofralik"])]
    w = long.pivot_table(index=["kod", "il", "ilce", "yil"], columns="gosterge", values="deger", aggfunc="sum").reset_index()
    return w


def uret(Y, w, eslesme):
    t = pd.read_csv(M / f"tahmin_{Y}.csv")
    e = eslesme[eslesme.birim_id.isin(t.birim_id)][["kod", "birim_id", "grup_mu"]]
    x = e.merge(w[w.yil < Y], on="kod", how="left")
    # her birimin uyeleri icin birimin son verili yilini kullan; o yil kaydi olmayan kod kapanmis sayilir
    son = x.dropna(subset=["agac_veren"]).groupby("birim_id").yil.max().rename("son_yil")
    x = x.merge(son, on="birim_id").query("yil == son_yil").drop(columns="son_yil")
    pay = x.groupby("birim_id").agac_veren.transform(lambda s: s / s.sum() if s.sum() > 0 else 1 / len(s))
    x = x.assign(agac_payi=pay)
    out = x.merge(t[["birim_id", "birim_adi", "kesim", "model", "verim_tahmin_kg", "verim_alt", "verim_ust",
                     "uretim_tahmin_ton", "uretim_hava_modeli_ton"]], on="birim_id")
    out = out.assign(
        yil_tahmin=Y, birlesik_birim=out.grup_mu.astype(bool),
        uretim_tahmin_ton=(out.uretim_tahmin_ton * out.agac_payi).round(1),
        uretim_alt_ton=(out.verim_alt * out.agac_veren / 1000).round(1),
        uretim_ust_ton=(out.verim_ust * out.agac_veren / 1000).round(1),
        son_uretim_ton=out.uretim_ton, son_veri_yili=out.yil.astype(int))
    out["degisim_pct"] = ((out.uretim_tahmin_ton / out.son_uretim_ton.where(out.son_uretim_ton > 0) - 1) * 100).round(1)
    cols = ["yil_tahmin", "il", "ilce", "kod", "birim_id", "birlesik_birim", "kesim", "model",
            "verim_tahmin_kg", "verim_alt", "verim_ust", "agac_veren", "agac_payi",
            "uretim_tahmin_ton", "uretim_alt_ton", "uretim_ust_ton", "son_uretim_ton", "son_veri_yili", "degisim_pct"]
    out = out[cols].rename(columns={"agac_veren": "agac_veren_son"}).round(
        {"verim_tahmin_kg": 2, "verim_alt": 2, "verim_ust": 2, "agac_payi": 4})
    return out.sort_values(["il", "uretim_tahmin_ton"], ascending=[True, False])


def md(df):
    cols = ["il", "ilce", "verim_tahmin_kg", "uretim_tahmin_ton", "uretim_alt_ton", "uretim_ust_ton",
            "son_uretim_ton", "son_veri_yili", "degisim_pct"]
    head = ["İl", "İlçe", "Verim (kg/ağaç)", "Üretim tahmini (t)", "Alt (t)", "Üst (t)", "Son üretim (t)", "Yıl", "Değişim %"]
    lines = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    for r in df[cols].itertuples(index=False):
        v = list(r)
        lines.append("| " + " | ".join([str(v[0]), str(v[1]), f"{v[2]:.1f}",
                                         f"{v[3]:,.0f}", f"{v[4]:,.0f}", f"{v[5]:,.0f}",
                                         "" if pd.isna(v[6]) else f"{v[6]:,.0f}", str(v[7]),
                                         "" if pd.isna(v[8]) else f"{v[8]:+.0f}"]) + " |")
    return "\n".join(lines)


def main():
    w = ilce_verisi()
    eslesme = pd.read_csv(ROOT / "data/processed/ilce_eslesme.csv")
    yillar = sorted(int(p.stem.split("_")[1]) for p in M.glob("tahmin_20*.csv"))
    ayar_f = M / "dogrulama_ayar.json"
    dog_yillar = json.loads(ayar_f.read_text(encoding="utf-8")).get("dogrulama") if ayar_f.exists() else None
    dog_aralik = f"{dog_yillar[0]}–{dog_yillar[1]}" if dog_yillar and len(dog_yillar) == 2 else "2012–2025"
    parts = ["# İlçe bazında zeytin üretim tahmini", "",
             "Verim tahmini birim düzeyindedir; birleşik birimlerde (`*`) üretim, üye ilçelere son bilinen meyve veren "
             "ağaç sayısıyla dağıtılmıştır. Aralık: birim verim aralığı (~%80) × ilçe ağaç sayısı. "
             f"Doğrulama yalnızca birim düzeyinde yapılmıştır ({dog_aralik}; bkz. `docs/Yontem.md`).", ""]
    for Y in yillar:
        o = uret(Y, w, eslesme)
        o.to_csv(M / f"tahmin_ilce_{Y}.csv", index=False)
        g = o.assign(ilce=o.ilce + o.birlesik_birim.map({True: " *", False: ""}))
        parts += [f"## {Y} hasadı (tahmin tarihi: {o.kesim.iloc[0]}; {len(o)} ilçe, toplam "
                  f"{o.uretim_tahmin_ton.sum():,.0f} t)", "", md(g), ""]
        print(f"{Y}: {len(o)} ilce, toplam {o.uretim_tahmin_ton.sum():,.0f} t")
    (M / "tahmin_ilce_ozet.md").write_text("\n".join(parts), encoding="utf-8")


if __name__ == "__main__":
    main()
