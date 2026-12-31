"""
Sizinti (data leakage) testleri: tahmin tarihindeki (kesim) bilgiyle tahmin iddiasini kod duzeyinde dogrular.

1) Kesimden sonraki aylarin gozlemleri degistirilirse hedef yilin ozellikleri degismez
   (bilinmeyen aylar yalniz onceki yillardan hesaplanan klimatolojiyle doldurulur).
2) Gecikme ozellikleri, ufkun (h) icindeki yillarin verimine/agac sayisina bagli degildir.
3) TUIK tahmini yalniz yayin tarihinden sonra kullanilir; Y-1 kesin verisi yayimlanmadan kalibrasyon yapilmaz.

  python -m pytest tests/ -q
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import model_tahmin as mt  # noqa: E402
import ozellik_uret as oz  # noqa: E402
import tuik_kalibrasyon as tk  # noqa: E402

Y = 2020
KESIMLER = [-2, -1, 3, 6, 10]
DEGISKENLER = oz.HAVA + oz.NDVI + oz.INDEKS + oz.EK_VARS


@pytest.fixture(scope="module")
def aylik():
    M = oz.aylik_tablo()
    birimler = sorted(M.birim_id.unique())[:4]
    return M[M.birim_id.isin(birimler)].reset_index(drop=True)


def bozuk(df, maske):
    """Secili satirlardaki tum sayisal gozlemleri anlamsiz degerlere cevirir."""
    df = df.copy()
    for c in [c for c in DEGISKENLER if c in df]:
        df.loc[maske, c] = df.loc[maske, c] * 7.0 + 1000.0
    return df


def ay_indeksi(df):
    return (df.yil - Y) * 12 + df.ay


@pytest.mark.parametrize("kesim", KESIMLER)
def test_kesim_sonrasi_gozlem_ozellige_girmez(aylik, kesim):
    temiz = oz.ozellikler(oz.izgara(aylik, Y + 1), [Y], kesim)
    # kesimden sonraki tum aylar (hedef yilin kalani ve sonraki yillar) bozulur, klimatoloji yeniden hesaplanir
    M2 = bozuk(aylik, ay_indeksi(aylik) >= kesim)
    G2 = oz.izgara(M2, Y + 1)
    # izgara() iklim indekslerini diskten okur: onlari da izgarada bozup klimatolojiye dokunmadan dene
    G2 = bozuk(G2, ay_indeksi(G2) >= kesim)
    kirli = oz.ozellikler(G2, [Y], kesim)
    pd.testing.assert_frame_equal(temiz.sort_index(axis=1), kirli.sort_index(axis=1))


@pytest.mark.parametrize("kesim", KESIMLER)
def test_kesim_oncesi_gozlem_ozellige_girer(aylik, kesim):
    """Kontrol: test gercekten bir sey olcuyor mu? Kesimden onceki aylari bozmak ozellikleri degistirmeli."""
    temiz = oz.ozellikler(oz.izgara(aylik, Y + 1), [Y], kesim)
    m = ay_indeksi(aylik)
    kirli = oz.ozellikler(oz.izgara(bozuk(aylik, (m < kesim) & (m >= -6)), Y + 1), [Y], kesim)
    assert not temiz.equals(kirli)


@pytest.mark.parametrize("h", [1, 2])
def test_gecikmeler_ufuk_icini_kullanmaz(h):
    d = mt.panel(False)
    temiz = mt.gecikmeler(d, h, Y)
    d2 = d.copy()
    ic = d2.yil > Y - h  # tahmin aninda bilinmeyen yillar
    d2.loc[ic, ["y", "uretim_ton", "agac_veren"]] = d2.loc[ic, ["y", "uretim_ton", "agac_veren"]] * 3 + 50
    kirli = mt.gecikmeler(d2, h, Y)
    cols = ["lag1", "lag2", "lag3", "ort3", "naive", "agac_log", "agac_son", "il_lag1", "tr_lag1", "lag1_ort3"]
    a = temiz[temiz.yil == Y].set_index("birim_id")[cols]
    b = kirli[kirli.yil == Y].set_index("birim_id")[cols]
    pd.testing.assert_frame_equal(a, b)


@pytest.mark.parametrize("kesim", [-2, -1, 3, 6, 11])
def test_egitim_penceresi_yayimlanmamis_hedefi_almaz(kesim):
    """Dogrulamada egitim satirlarinin hedefi tahmin tarihinde yayimlanmis olmali: yil <= Y - h.
    (Eski kural yil < Y, h = 2 kesimlerinde Y-1 hedefini egitime katiyordu.)"""
    D = pd.DataFrame({"yil": range(2006, Y + 1)})
    tr = mt.egitim_penceresi(D, Y, kesim)
    assert tr.yil.max() == Y - mt.ufuk(kesim)
    assert set(mt.egitim_penceresi(D, Y, kesim).yil) == set(range(2006, Y - mt.ufuk(kesim) + 1))


def test_ufuk_kesime_gore():
    # kesim <= 4 (1 Nisan oncesi): Y-1 TUIK verisi yayimlanmamis sayilir -> gecikmeler 2 yildan baslar
    assert [mt.ufuk(k) for k in (-2, -1, 3, 4, 5, 6, 10, 11)] == [2, 2, 2, 2, 1, 1, 1, 1]


def test_tuik_yayin_tarihinden_once_kullanilmaz():
    s = tk.tuik_serisi()
    for yil in (2018, 2022, 2024, 2025):
        t1, t2 = s["1_tahmin_tarih"][yil], s["2_tahmin_tarih"][yil]
        assert np.isnan(tk.oran(yil, t1)[0]), f"{yil}: 1. tahmin yayin gunu kullanilmamali"
        r, kaynak = tk.oran(yil, t1 + pd.Timedelta(days=1))
        assert kaynak.startswith("TÜİK 1.") and np.isclose(r, s["1_tahmin"][yil] / s["kesin"][yil - 1])
        r, kaynak = tk.oran(yil, t2 + pd.Timedelta(days=1))
        assert kaynak.startswith("TÜİK 2.") and np.isclose(r, s["2_tahmin"][yil] / s["kesin"][yil - 1])


def test_onceki_yil_kesin_verisi_olmadan_kalibrasyon_yok():
    s = tk.tuik_serisi()
    yil = 2024
    k_onceki = s["kesin_tarih"][yil - 1]
    assert np.isnan(tk.oran(yil, k_onceki)[0])


def test_carpan_tuik_yoksa_bir():
    assert tk.carpan([10, 20], [12, 18], [100, 200], np.nan) == 1.0


def test_secili_model_tum_kesimleri_kapsar():
    """Aramada olmayan kesimler (Aralik: 0, 12) ayni ufuktaki bir kesimin secimini alir; operasyonel tahmin her ay calisir."""
    s = mt.secili_yukle(True)
    if not s:
        pytest.skip("secili_model.json yok")
    assert set(range(-2, 13)) <= set(s)


def test_senaryo_tahminleri_egitim_penceresi_kullanir():
    d = mt.panel(False)
    birimler = sorted(d.birim_id.unique())[:4]
    d = d[d.birim_id.isin(birimler)].copy()
    M = oz.aylik_tablo()
    M = M[M.birim_id.isin(birimler)].copy()
    G = oz.izgara(M, 2021)
    D = mt.veri(d, G, -1, 2020)
    D = D[D.yil >= 2006]
    assert (D.yil == 2019).any() and D[D.yil == 2019].y.notna().any()
    _, _, _, egitim = mt.senaryo_tahminleri(d, G, D, -1, 2020, {}, "gecikme|ham")
    assert egitim["tr"].yil.max() == 2018
