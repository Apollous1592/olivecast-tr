"""
Son test (2023-2025): dondurulmus modelin, secim ve gelistirmede hic kullanilmamis yillardaki basarisi.

Model secimi yalniz 2012-2022 dogrulamasiyla yapildi (model_arama.py). Bu betik secili modeli (secili_model.json,
L1 kaybi, genis egitim) degistirmeden, dogrulamadaki genisleyen pencereyle (egitim yil < Y) 2023, 2024 ve 2025'i
tahmin eder. Ilk calistirmada model data/model/donmus/<etiket>/ altina kopyalanir; sonraki surumler ayni testte
yeniden olculurse sonuc artik bagimsiz degildir (2023-2025'e bakilarak gelistirilmistir) ve raporda belirtilir.

  python src/deneyler/son_test.py --etiket v1
Ciktilar: data/model/son_test/<etiket>_birim.csv, <etiket>_ozet.csv, <etiket>_toplam.csv, docs/raporlar/Son Test.md
"""
import argparse
import datetime as dt
import json
import shutil
import subprocess
from pathlib import Path

import pandas as pd

import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # src/: operasyonel moduller

import model_tahmin as mt
import ozellik_uret as oz

ROOT = Path(__file__).resolve().parents[2]
TEST = range(2023, 2026)
KESIMLER = [-2, -1, 3, 6, 9, 10, 11]


def dondur(etiket):
    hedef = mt.OUT / "donmus" / etiket
    if hedef.exists():
        return json.loads((hedef / "bilgi.json").read_text(encoding="utf-8"))
    hedef.mkdir(parents=True)
    for f in ("secili_model.json", "dogrulama_ayar.json", "dogrulama.csv"):
        shutil.copy(mt.OUT / f, hedef / f)
    commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    bilgi = {"etiket": etiket, "commit": commit, "tarih": dt.date.today().isoformat(), "kayip": mt.KAYIP,
             "genis": mt.GENIS}
    (hedef / "bilgi.json").write_text(json.dumps(bilgi, indent=2), encoding="utf-8")
    return bilgi


def test(d, G):
    rows = []
    for k in KESIMLER:
        D = mt.veri(d, G, k, 2025)
        D = D[D.yil >= 2006]
        setler = mt.ozellik_setleri(D)
        te_all = D[D.yil.isin(TEST) & D.il17].copy()
        pr = {"arama|secili": [], "gecikme|ham": []}
        for Y in TEST:
            tr, te = D[D.yil < Y], D[(D.yil == Y) & D.il17]
            pr["arama|secili"].append(pd.Series(
                mt.fit_predict(tr, te, setler[mt.SECILI[k]["set"]], "secili", k), index=te.index))
            pr["gecikme|ham"].append(pd.Series(mt.fit_predict(tr, te, setler["gecikme"], "ham"), index=te.index))
        for m, p in pr.items():
            te_all[m] = pd.concat(p).clip(lower=0)
        rows.append(te_all[["birim_id", "il", "yil", "y", "uretim_ton", "naive", "ort3", "arama|secili",
                            "gecikme|ham"]].assign(kesim=k))
        print(f"kesim {k} tamam", flush=True)
    return pd.concat(rows, ignore_index=True)


MODELLER = {"arama|secili": "Seçili model (L1)", "gecikme|ham": "Yalnız gecikme GBM", "ort3": "Son 3 yıl ort.",
            "naive": "Bilinen son yıl (kesim ≤ 1 Mart: Y−2)"}


def ozetle(b, dog):
    ozet, toplam = [], []
    for k, bk in b.groupby("kesim"):
        for m in MODELLER:
            r = dict(kesim=k, model=m, test_wmape=round(mt.wmape(bk.y, bk[m], bk.uretim_ton), 4))
            for Y in TEST:
                v = bk[bk.yil == Y]
                r[f"wmape_{Y}"] = round(mt.wmape(v.y, v[m], v.uretim_ton), 4)
            dv = dog[(dog.kesim == k) & (dog.model == m)]
            r["dogrulama_wmape"] = round(float(dv.wmape.iloc[0]), 4) if len(dv) else None
            ozet.append(r)
        v = bk.dropna(subset=["y"])
        v = v[v.y > 0]
        for Y, g in v.groupby("yil"):
            gercek = g.uretim_ton.sum()
            r = dict(kesim=k, yil=Y, gercek_ton=round(gercek))
            for m in MODELLER:
                tah = (g.uretim_ton * g[m] / g.y).sum()
                r[f"{m}_ton"] = round(tah)
                r[f"{m}_hata_pct"] = round((tah / gercek - 1) * 100, 1)
            toplam.append(r)
    return pd.DataFrame(ozet), pd.DataFrame(toplam)


def rapor(bilgi, ozet, toplam):
    L = [f"# Son test (2023–2025): model {bilgi['etiket']}", "",
         f"Model {bilgi['tarih']} tarihinde donduruldu (commit `{bilgi['commit'][:7]}`, kayıp {bilgi['kayip']}, "
         f"geniş eğitim {bilgi['genis']}). Seçim ve geliştirme yalnız 2012–2022 ile yapıldı; 2023–2025 bu test "
         "öncesinde hiçbir kararda kullanılmadı. Eğitim her test yılı Y için yıl < Y (genişleyen pencere), değerlendirme "
         "17 il / 123 birim. Bilinmeyen aylar doğrulamadaki gibi klimatolojiyle doldurulur.", "",
         "Bundan sonra 2023–2025'e bakılarak yapılan her değişikliğin bu yıllardaki skoru iyimserdir; "
         "bağımsız ölçüt artık 2026 hasadıdır (TÜİK 2027 ilkbaharı).", "",
         "## Birim düzeyi wMAPE (üretim ağırlıklı)", "",
         "| Tahmin tarihi | Model | Doğrulama 2012–22 | Test 2023–25 | 2023 | 2024 | 2025 |", "|---|---|---|---|---|---|---|"]
    for r in ozet.itertuples():
        dv = "" if pd.isna(r.dogrulama_wmape) else f"{r.dogrulama_wmape:.3f}"
        L.append(f"| {mt.KESIM_AD.get(r.kesim, r.kesim)} | {MODELLER[r.model]} | {dv} | **{r.test_wmape:.3f}** | "
                 f"{r.wmape_2023:.3f} | {r.wmape_2024:.3f} | {r.wmape_2025:.3f} |")
    L += ["", "## 17 il toplam üretim (ton) ve hata", "",
          "| Tahmin tarihi | Yıl | Gerçek | Seçili model | Hata % | Son 3 yıl ort. | Hata % |", "|---|---|---|---|---|---|---|"]
    for _, r in toplam.iterrows():
        L.append(f"| {mt.KESIM_AD.get(r.kesim, r.kesim)} | {int(r.yil)} | {int(r.gercek_ton):,} | {int(r['arama|secili_ton']):,} | "
                 f"{r['arama|secili_hata_pct']:+.1f} | {int(r['ort3_ton']):,} | {r['ort3_hata_pct']:+.1f} |")
    (ROOT / "docs/raporlar/Son Test.md").write_text("\n".join(L) + "\n", encoding="utf-8")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--etiket", default="v1")
    a = ap.parse_args()
    ayar = json.loads((mt.OUT / "dogrulama_ayar.json").read_text(encoding="utf-8"))
    mt.GENIS, mt.KAYIP = ayar["genis"], ayar["kayip"]
    mt.SECILI = mt.secili_yukle(mt.GENIS)
    bilgi = dondur(a.etiket)
    d = mt.panel(mt.GENIS)
    G = oz.izgara(oz.aylik_tablo(), 2026)
    b = test(d, G)
    out = mt.OUT / "son_test"
    out.mkdir(exist_ok=True)
    b.to_csv(out / f"{a.etiket}_birim.csv", index=False)
    ozet, toplam = ozetle(b, pd.read_csv(mt.OUT / "dogrulama.csv"))
    ozet.to_csv(out / f"{a.etiket}_ozet.csv", index=False)
    toplam.to_csv(out / f"{a.etiket}_toplam.csv", index=False)
    rapor(bilgi, ozet, toplam)
    print(ozet.to_string(index=False))
    print(toplam.to_string(index=False))


if __name__ == "__main__":
    main()
