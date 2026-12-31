"""
Rapor, cikti tutarliligi ve yardimci modul regresyon testleri.
"""
import datetime as dt
import json
import math
import re
import shutil
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import aciklama  # noqa: E402
import dogrulama_ozeti  # noqa: E402
import model_tahmin as mt  # noqa: E402


def test_rapor_toplam_hata_dolu(tmp_path, monkeypatch):
    monkeypatch.setattr(mt, "OUT", tmp_path)
    monkeypatch.setattr(mt, "DOGRULAMA", range(2012, 2014))

    dog = pd.DataFrame([
        dict(kesim=-1, ufuk=2, model="naive", wmape=0.41),
        dict(kesim=-1, ufuk=2, model="ort3", wmape=0.40),
        dict(kesim=-1, ufuk=2, model="gecikme|ham", wmape=0.39),
        dict(kesim=-1, ufuk=2, model="arama|secili", wmape=0.41),
        dict(kesim=11, ufuk=1, model="ort3", wmape=0.39),
        dict(kesim=11, ufuk=1, model="arama|secili", wmape=0.38),
        dict(kesim=11, ufuk=1, model="arama|secili+tuik", wmape=0.30),
    ])
    dogtah = pd.DataFrame([
        {"birim_id": "B1", "il": "Izmir", "yil": 2012, "y": 20.0, "uretim_ton": 2000.0,
         "naive": 18.0, "ort3": 19.0, "gecikme|ham": 19.5, "arama|secili": 21.0, "arama|secili+tuik": 20.5, "kesim": -1},
        {"birim_id": "B1", "il": "Izmir", "yil": 2013, "y": 10.0, "uretim_ton": 1000.0,
         "naive": 12.0, "ort3": 15.0, "gecikme|ham": 14.0, "arama|secili": 13.0, "arama|secili+tuik": 11.0, "kesim": -1},
        {"birim_id": "B1", "il": "Izmir", "yil": 2012, "y": 20.0, "uretim_ton": 2000.0,
         "naive": 18.0, "ort3": 19.0, "gecikme|ham": 19.5, "arama|secili": 21.0, "arama|secili+tuik": 20.2, "kesim": 11},
        {"birim_id": "B1", "il": "Izmir", "yil": 2013, "y": 10.0, "uretim_ton": 1000.0,
         "naive": 12.0, "ort3": 15.0, "gecikme|ham": 14.0, "arama|secili": 13.0, "arama|secili+tuik": 10.5, "kesim": 11},
    ])
    ozet = [
        dict(yil=2026, kesim="1 Aralik", kesim_no=12, model="arama|secili", wmape_dogrulama=0.30,
             ort3_wmape=0.39, wmape_tuik_kalibre=0.29, uretim_ton=4000000, uretim_alt_ton=3200000,
             uretim_ust_ton=4300000, hava_modeli="arama|secili", hava_modeli_wmape=0.30,
             hava_modeli_uretim_ton=4000000, tuik_kalibrasyon="yok",
             senaryo="gozlem + ECMWF SEAS5 2026-12 (51 uye) + klimatoloji"),
        dict(yil=2027, kesim="1 Aralik (Y-1)", kesim_no=0, model="arama|secili", wmape_dogrulama=0.41,
             ort3_wmape=0.40, wmape_tuik_kalibre=None, uretim_ton=2300000, uretim_alt_ton=1900000,
             uretim_ust_ton=4600000, hava_modeli=None, hava_modeli_wmape=None,
             hava_modeli_uretim_ton=None, tuik_kalibrasyon="yok",
             senaryo="hava ozelligi yok (gecikme+senkron)"),
    ]
    il = pd.DataFrame([
        dict(yil=2026, il="Izmir", uretim_tahmin_ton=500000, uretim_alt_ton=300000, uretim_ust_ton=700000),
    ]).set_index(["yil", "il"])

    mt.rapor(dog, ozet, il, dt.date(2026, 12, 4), dogtah)
    icerik = (tmp_path / "tahmin_ozet.md").read_text(encoding="utf-8")
    bolum = icerik.split("## 17 il toplam uretiminde hata")[1]
    assert "|  |" not in bolum
    assert "arama / secili" in bolum
    assert "arama / secili+tuik" in bolum
    assert "bu kesimde dogrulanmis hava modeli yok" in icerik


def test_aciklama_aktif_modeller_tek_klasor_ve_sayisal_sira(tmp_path):
    eg = tmp_path / "egitilmis"
    for y in (2026, 2027):
        (tmp_path / f"tahmin_{y}.csv").write_text("birim_id\n", encoding="utf-8")

    # Sayisal sira tuzaklari: kesim10 vs kesim2, kesim-2 / kesim-1 / kesim0
    sahte = [
        ("2026_kesim2", "2026-02-01"),
        ("2026_kesim10", "2026-10-15"),
        ("2027_kesim-2", "2026-10-15"),
        ("2027_kesim-1", "2026-11-15"),
        ("2027_kesim0", "2026-12-04"),
    ]
    for ad, tarih in sahte:
        d = eg / ad
        d.mkdir(parents=True)
        (d / "meta.json").write_text(json.dumps({"tahmin_tarihi": tarih}), encoding="utf-8")

    # tahmin_durumu.json yokken yedek secim: yil basina tek klasor, en guncel tarih
    assert aciklama.aktif_modeller(tmp_path) == [
        (2026, eg / "2026_kesim10"),
        (2027, eg / "2027_kesim0"),
    ]

    # Ayni tarihte sayisal kesim siralama tuzagi
    for ad, _ in sahte:
        (eg / ad / "meta.json").write_text(json.dumps({"tahmin_tarihi": "2026-12-04"}), encoding="utf-8")
    assert aciklama.aktif_modeller(tmp_path) == [
        (2026, eg / "2026_kesim10"),
        (2027, eg / "2027_kesim0"),
    ]

    # tahmin_durumu.json kesim_no ile dogrudan eslesir
    (tmp_path / "tahmin_durumu.json").write_text(
        json.dumps({"ozet": [{"yil": 2026, "kesim_no": 2}, {"yil": 2027, "kesim_no": -1}]}),
        encoding="utf-8",
    )
    assert aciklama.aktif_modeller(tmp_path) == [
        (2026, eg / "2026_kesim2"),
        (2027, eg / "2027_kesim-1"),
    ]


def test_dogrulama_ozeti_operasyonel_ve_ton_wmape(tmp_path, monkeypatch):
    kaynak = ROOT / "data/model"
    shutil.copy(kaynak / "dogrulama.csv", tmp_path / "dogrulama.csv")
    shutil.copy(kaynak / "dogrulama_tahminleri.csv.gz", tmp_path / "dogrulama_tahminleri.csv.gz")
    monkeypatch.setattr(dogrulama_ozeti, "M", tmp_path)

    dogrulama_ozeti.main()
    kayitlar = json.loads((tmp_path / "dogrulama_ozeti.json").read_text(encoding="utf-8"))
    assert len(kayitlar) > 0

    by_kesim = {}
    for r in kayitlar:
        by_kesim.setdefault(r["kesim"], []).append(r)
        assert isinstance(r["wmape_ton_toplu"], float) and math.isfinite(r["wmape_ton_toplu"])
        assert 0.0 < r["wmape_ton_toplu"] < 1.0
        assert isinstance(r["yil_ort_ton_tum"], float) and math.isfinite(r["yil_ort_ton_tum"])
        assert 0.0 < r["yil_ort_ton_tum"] < 1.0

    assert [r["model"] for r in by_kesim[-1]] == ["arama|secili", "ort3"]
    assert [r["model"] for r in by_kesim[11]] == ["arama|secili+tuik", "ort3"]


def test_harita_guncel_kesim_etiketi():
    durum = json.loads((ROOT / "data/model/tahmin_durumu.json").read_text(encoding="utf-8"))
    html = (ROOT / "docs/harita/index.html").read_text(encoding="utf-8")
    m = re.search(r"const VERI = (\{.*?\});\nconst SINIR", html, re.S)
    assert m is not None
    veri = json.loads(m.group(1))
    assert veri["tarih"] == durum["tarih"]
    assert len(veri["yillar"]) == len(durum["ozet"])
    for y, o in zip(veri["yillar"], durum["ozet"]):
        assert isinstance(y["kesim"], str)
        assert y["kesim"] == o["kesim"]
        assert y["toplam"] == o["uretim_ton"]
