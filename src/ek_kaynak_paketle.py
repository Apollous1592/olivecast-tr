"""Hazir pakete (data/hazir/olivecast_hazir.sqlite) GitHub Actions ile guncellenen ek kaynaklari ayri tablolar
olarak ekler. Mevcut tablolara ve v_ana_ozellikler gorunumune dokunmaz; eklenen ozellikler ana_model=0 (karantina).

  python src/ek_kaynak_paketle.py            # veri_hazirla.py + veri_hazirlama_kontrol.py sonrasinda
  python src/ek_kaynak_paketle.py --zip      # ayrica olivecast_hazir.sqlite.zip ve github_paket_ozeti.json yenilenir

Eklenen tablolar (hepsi ek_ onekli):
  ek_ndvi_modis_aylik        MODIS MOD13Q1 NDVI, ilce merkezi +-2 km, "zeytin benzeri" piksel maskesi (QA bitleri yok)
  ek_iklim_indeksleri_aylik  NAO, EA, EA/WR, SCA, POL (NOAA CPC), Nino 3.4 (NOAA PSL)
  ek_nasa_turetilmis_aylik   ET0 (Hargreaves), su acigi, GDD10, Tort <= 7.2 / 12.5 C gun, Tmax >= 30 C gun (aday esikler)
  ek_ecmwf_anomali           ECMWF SEAS5 aylik anomaliler (6 ay, hindcast iklimine gore)
  ek_ecmwf_uye_aylik         ECMWF SEAS5 51 uye, aylik toplam/ortalama (~7 ay)
  ek_terraclimate_aylik      TerraClimate 4 km su dengesi + SPEI (352 birim)
  ek_nasa_ek_aylik           NASA POWER ozgul nem, VPD, uzun dalga, profil toprak islakligi, ET (352 birim)
  ek_modis_ek_aylik          MODIS LST gunduz/gece, NIR-SWIR2 nem indeksi
  ek_modis_npp_yillik        MODIS yillik NPP
  ek_noktalar_tum            352 birim koordinati
  ek_ozellik_panel           birim x yil x senaryo; ozellik_uret.py ozellikleri, paketin uc senaryo kesimiyle
  ek_model_tahmin            model_tahmin.py birim tahminleri (2026, 2027)
  ek_kaynak_kaydi            girdi dosyalari, SHA-256, uretim zamani
"""
import argparse
import datetime as dt
import hashlib
import json
import sqlite3
import zipfile
from pathlib import Path

import pandas as pd

import ozellik_uret as oz

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "data/hazir/olivecast_hazir.sqlite"
ZIP = ROOT / "data/hazir/olivecast_hazir.sqlite.zip"
GIRDI = {
    "ek_ndvi_modis_aylik": "data/ndvi/modis_ndvi_aylik.csv",
    "ek_iklim_indeksleri_aylik": "data/indices/iklim_indeksleri_aylik.csv",
    "ek_nasa_turetilmis_aylik": "data/weather/nasa_power_aylik.csv",
    "ek_ecmwf_anomali": "data/weather/openmeteo/hava_mevsimsel_anomali.csv.gz",
    "ek_ecmwf_uye_aylik": "data/weather/openmeteo/hava_mevsimsel_uye_aylik.csv.gz",
    "ek_terraclimate_aylik": "data/terraclimate/terraclimate_aylik.csv",
    "ek_nasa_ek_aylik": "data/weather/nasa_power_ek_aylik.csv",
    "ek_modis_ek_aylik": "data/modis/modis_ek_aylik.csv",
    "ek_modis_npp_yillik": "data/modis/modis_npp_yillik.csv",
    "ek_noktalar_tum": "data/points/zeytin_tum_noktalar.csv",
}
TURETILMIS = ["gun_sayisi", "et0_hs_mm", "su_acigi_mm", "gdd10", "gun_t_alti_7", "gun_t_alti_12", "sicak_gun_30"]
TABLO_ACIKLAMA = {
    "ek_ndvi_modis_aylik": "MODIS MOD13Q1 NDVI aylik; ilce merkezi +-2 km pencere, zeytin benzeri piksel maskesi. "
                           "Piksel guvenilirlik/QA bitleri uygulanmadi; mekansal temsil dogrulanmadi.",
    "ek_iklim_indeksleri_aylik": "NOAA CPC telekonneksiyon indeksleri ve NOAA PSL Nino 3.4; birimden bagimsiz.",
    "ek_nasa_turetilmis_aylik": "NASA POWER gunlukten turetilmis aylik aday gostergeler; esikler literaturle dogrulanmadi.",
    "ek_ecmwf_anomali": "ECMWF SEAS5 aylik anomali (Open-Meteo); yalnizca guncel tahmin ayi, tarihsel arsiv yok.",
    "ek_ecmwf_uye_aylik": "ECMWF SEAS5 51 uye aylik ozet (Open-Meteo); yalnizca guncel tahmin ayi.",
    "ek_ozellik_panel": "ozellik_uret.py ozellikleri; kesim = senaryonun veri_son_tarih'inden onceki son tam ay. "
                        "Kesimden sonraki aylar yalnizca onceki yillarin ayni ay ortalamasiyla doldurulur (sizinti yok).",
    "ek_model_tahmin": "model_tahmin.py operasyonel birim tahmini; dogrulama 2012-2022, tuik gecikmesi model_tahmin kurali.",
    "ek_terraclimate_aylik": "TerraClimate ~4 km aylik su dengesi (def, soil, PDSI, VPD, AET...) ve SPEI-1/3/6/12 (1981-2010 referansi, "
                             "PWM log-lojistik, +-3 sinirli); 352 birim.",
    "ek_nasa_ek_aylik": "NASA POWER ozgul nem, VPD (Tetens), uzun dalga, profil toprak islakligi, ET (EVPTRNS/2.45); 352 birim.",
    "ek_modis_ek_aylik": "MODIS MOD11A2 LST gunduz/gece ve MOD13Q1 NIR-SWIR2 nem indeksi (zeytin maskesi); QA bitleri yok.",
    "ek_modis_npp_yillik": "MODIS MOD17A3HGF yillik NPP (kgC/m2), +-2 km pencere ortalamasi.",
    "ek_noktalar_tum": "352 birim koordinati; il17 = mevcut 123 nokta aynen, genis = GeoNames esleme (nokta_genislet.py).",
    "ek_kaynak_kaydi": "Ek tablolarin girdi dosyalari ve SHA-256 ozetleri.",
}


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def kesim(senaryo_tarih, Y):
    """veri_son_tarih -> ozellik_uret kesimi (ilk gozlenmeyen ayin m indeksi)."""
    d = pd.Timestamp(senaryo_tarih)
    son_tam = d if d.is_month_end else d - pd.offsets.MonthEnd(1)
    return (son_tam.year - Y) * 12 + son_tam.month + 1


def ozellik_panel(c):
    s = pd.read_sql_query("SELECT DISTINCT yil, senaryo, veri_son_tarih FROM ozellik_panel", c)
    G = oz.izgara(oz.aylik_tablo(), int(s.yil.max()))
    s["kesim"] = [kesim(r.veri_son_tarih, r.yil) for r in s.itertuples()]
    out = []
    for (sen, k), g in s.groupby(["senaryo", "kesim"]):
        F = oz.ozellikler(G, sorted(g.yil.unique()), k)
        out.append(F.assign(senaryo=sen, kesim=k))
    F = pd.concat(out, ignore_index=True)
    birimler = set(pd.read_sql_query("SELECT birim_id FROM birimler", c).birim_id)
    cols = ["birim_id", "yil", "senaryo", "kesim"] + [x for x in oz.ozellik_adlari(ndvi=True, ek=True) if x in F]
    return F[F.birim_id.isin(birimler)][cols].sort_values(["birim_id", "yil", "senaryo"])


def sozluk(ozellikler):
    kaynak = {}
    for ad, donem, col, _ in oz.OZELLIK:
        tc = set(oz.EK["data/terraclimate/terraclimate_aylik.csv"].values())
        ne = set(oz.EK["data/weather/nasa_power_ek_aylik.csv"].values())
        grup = ("ndvi" if col in oz.NDVI else "iklim_indeksi" if col in oz.INDEKS else "terraclimate" if col in tc
                else "nasa_ek" if col in ne else "modis_ek" if col in oz.EK_VARS else "nasa_turetilmis")
        k = {"ndvi": "MODIS MOD13Q1", "iklim_indeksi": "NOAA CPC/PSL", "nasa_turetilmis": "NASA POWER",
             "terraclimate": "TerraClimate", "nasa_ek": "NASA POWER", "modis_ek": "MODIS MOD11A2/MOD13Q1/MOD17A3HGF"}[grup]
        kaynak[ad] = (k, grup, f"{donem} donemi {col}")
        kaynak[ad + "_an"] = (k, grup, f"{donem} donemi {col}, birimin onceki yillar klimatolojisinden farki")
    rows = [dict(ozellik=f"ek__{a}", kaynak=kaynak[a][0], grup="ek_" + kaynak[a][1], ana_model=0,
                 aciklama=kaynak[a][2] + "; ek_ozellik_panel, karantina") for a in ozellikler]
    return pd.DataFrame(rows)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--zip", action="store_true")
    a = ap.parse_args()
    if not DB.exists():
        with zipfile.ZipFile(ZIP) as z:
            z.extract(DB.name, DB.parent)
    c = sqlite3.connect(DB)
    for t in [r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table' AND name LIKE 'ek\\_%' ESCAPE '\\'")]:
        c.execute(f'DROP TABLE "{t}"')
    kayit = []

    def yaz(ad, df, anahtar):
        if anahtar and df.duplicated(anahtar).any():
            raise ValueError(f"{ad}: tekrar eden anahtar {anahtar}")
        df.to_sql(ad, c, index=False, chunksize=2000)
        if anahtar:
            c.execute(f'CREATE UNIQUE INDEX "pk_{ad}" ON "{ad}" (' + ",".join(f'"{k}"' for k in anahtar) + ")")
        print(f"{ad}: {len(df)} satir")

    for ad, rel in GIRDI.items():
        p = ROOT / rel
        if not p.exists():
            print(f"{ad}: {rel} yok, atlandi")
            continue
        df = pd.read_csv(p)
        if ad == "ek_nasa_turetilmis_aylik":
            df = df[["birim_id", "yil", "ay"] + TURETILMIS]
            anahtar = ["birim_id", "yil", "ay"]
        elif ad == "ek_iklim_indeksleri_aylik":
            anahtar = ["yil", "ay"]
        elif ad == "ek_noktalar_tum":
            anahtar = ["birim_id"]
        elif ad == "ek_modis_npp_yillik":
            anahtar = ["birim_id", "yil"]
        elif ad == "ek_ecmwf_uye_aylik":
            df["uye"] = df["uye"].astype(str).str.zfill(2)
            anahtar = ["birim_id", "ay", "uye"]
        else:
            anahtar = ["birim_id", "yil", "ay"] if "yil" in df else ["birim_id", "ay"]
        yaz(ad, df, anahtar)
        kayit.append(dict(tablo=ad, dosya=rel, sha256=sha(p), satir=len(df)))

    F = ozellik_panel(c)
    feats = [x for x in F.columns if x not in ("birim_id", "yil", "senaryo", "kesim")]
    F = F.rename(columns={x: f"ek__{x}" for x in feats})
    yaz("ek_ozellik_panel", F, ["birim_id", "yil", "senaryo"])
    kayit.append(dict(tablo="ek_ozellik_panel", dosya="src/ozellik_uret.py", sha256=sha(ROOT / "src/ozellik_uret.py"), satir=len(F)))

    tah = [pd.read_csv(p) for p in sorted((ROOT / "data/model").glob("tahmin_20*.csv"))]
    if tah:
        T = pd.concat(tah, ignore_index=True)
        yaz("ek_model_tahmin", T, ["birim_id", "yil"])
        kayit.append(dict(tablo="ek_model_tahmin", dosya="data/model/tahmin_<yil>.csv", sha256="", satir=len(T)))

    zaman = dt.datetime.now(dt.timezone.utc).isoformat()
    yaz("ek_kaynak_kaydi", pd.DataFrame(kayit).assign(uretildi_utc=zaman), ["tablo"])

    c.execute("DELETE FROM ozellik_sozlugu WHERE ozellik LIKE 'ek\\_\\_%' ESCAPE '\\'")
    sozluk([x for x in feats]).to_sql("ozellik_sozlugu", c, index=False, if_exists="append")
    c.execute("DELETE FROM tablo_sozlugu WHERE tablo LIKE 'ek\\_%' ESCAPE '\\'")
    pd.DataFrame([dict(tablo=t, aciklama=TABLO_ACIKLAMA[t], anahtar="") for t in TABLO_ACIKLAMA
                  if c.execute("SELECT 1 FROM sqlite_master WHERE name=?", (t,)).fetchone()]
                 ).to_sql("tablo_sozlugu", c, index=False, if_exists="append")
    c.execute("DELETE FROM hazirlama_kaydi WHERE anahtar='ek_kaynaklar_utc'")
    c.execute("INSERT INTO hazirlama_kaydi (anahtar, deger) VALUES (?, ?)", ("ek_kaynaklar_utc", json.dumps(zaman)))
    c.commit()
    assert c.execute("PRAGMA quick_check").fetchone()[0] == "ok"
    c.execute("VACUUM")
    tablolar = {r[0]: c.execute(f'SELECT COUNT(*) FROM "{r[0]}"').fetchone()[0]
                for r in c.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name").fetchall()}
    c.close()

    if a.zip:
        tmp = ZIP.with_suffix(".yeni.zip")
        with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
            z.write(DB, DB.name)
        tmp.replace(ZIP)
        oz_path = ROOT / "data/hazir/github_paket_ozeti.json"
        o = json.loads(oz_path.read_text(encoding="utf-8"))
        o.update(arsiv_boyut=ZIP.stat().st_size, arsiv_sha256=sha(ZIP), sqlite_boyut=DB.stat().st_size,
                 sqlite_sha256=sha(DB), sqlite_tablolar=tablolar, ek_kaynaklar_utc=zaman)
        oz_path.write_text(json.dumps(o, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"zip: {ZIP.stat().st_size / 1e6:.1f} MB")
    print(f"{len(tablolar)} tablo, ek tablolar: {sorted(t for t in tablolar if t.startswith('ek_'))}")


if __name__ == "__main__":
    main()
