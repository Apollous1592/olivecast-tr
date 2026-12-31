"""
Zeytin uretimi en buyuk 17 il, il icinde uretimi dusuk ilceler elenmis (123 nokta; --bolge Ege ile yalnizca Ege)

Kaynak: Open-Meteo (https://open-meteo.com). Ucretsiz API, ticari olmayan kullanim, atif gerekir.
  Gecmis   : archive-api.open-meteo.com, 2003'ten bugune; varsayilan baslangic 2003-10-01 (son ~5 gun eksik olabilir)
             - sicaklik (Tmax, Tmin, Tort)           : models=era5_land (~9 km)
             - yagis, ET0, radyasyon, ruzgar          : models=era5 (~25 km)
             era5_land bu degiskenleri Open-Meteo'da null dondurur (30.11.2026'da sinandi), bu yuzden ayri istenir.
             Her satirda model_sicaklik / model_yagis_et0_rad_ruzgar sutunlari hangi modelin kullanildigini yazar.
  Tahmin   : api.open-meteo.com           16 gun
  Mevsimsel: seasonal-api.open-meteo.com  ECMWF SEAS5, 51 uyeli topluluk
             - gunluk: 217 gun (~7 ay) ileri, Tmax/Tmin/yagis/ET0/radyasyon, uye bazinda
             - aylik : 6 ay ileri, ECMWF'nin kendi hindcast iklimine gore ANOMALILER (sicaklik, yagis,
                       toprak nemi, radyasyon) -> sapma duzeltmeli senaryo uretimi icin kullanilir
Atif: Hersbach ve dig. (ERA5), Muñoz-Sabater ve dig. (2021, ERA5-Land, ESSD 13, 4349-4383), Open-Meteo.com (CC BY 4.0).

Kurulum (bir kez):   pip install requests pandas
Calistirma (repo kokunde):
  python src/hava_veri_indir.py                  # hepsi
  python src/hava_veri_indir.py --sadece-gecmis
  python src/hava_veri_indir.py --sadece-tahmin  # 16 gun (her gun yenilenir) + mevsimsel (ayda bir)
  python src/hava_veri_indir.py --baslangic 2010-01-01

Ciktilar (src/veri_hava/):
  hava_gunluk_gecmis.csv    ilce x gun (2003-10-01 ->)
  hava_aylik.csv            ilce x yil x ay ozetleri (ortalama, yagis toplami, don ve sicak gun sayisi);
                            yagis/ET0 toplami yalniz (ay gunu - 1) gecerli gun varsa, yoksa bos; *_eksik_orani eksik gun payi
  hava_nasa_karsilastirma.csv  birim bazinda aylik yagis/ET0/sicaklik korelasyonu (NASA POWER ile kaba tutarlilik)
  hava_tahmin_16gun.csv     ilce x gun, onumuzdeki 16 gun
  hava_mevsimsel_tahmin.csv ilce x gun, onumuzdeki ~7 ay (topluluk ortalamasi, p10, p90, min, max)
  hava_mevsimsel_uye_aylik.csv  ilce x uye x ay (51 uye; senaryo dagilimi icin)
  hava_mevsimsel_anomali.csv    ilce x ay, ECMWF anomalileri (6 ay)
  hava.sqlite               ayni tablolar SQLite'ta
  envanter.txt              ozet
Tam gecmis indirmesi bitince data/ altina tek seferde yazmak icin (kismi indirmede hicbir sey yazilmaz):
  python src/hava_veri_indir.py --noktalar data/points/zeytin_il17_noktalar.csv --sadece-gecmis --bitis 2026-10-06 --yayinla
Ham yanitlar veri_hava/ham/ altinda saklanir; yeniden calistirinca indirilenler atlanir.
Onbellek anahtarlari: gecmis surum + model + birim_id + tarih araligi (gecmis_v2_<model>_...), 16 gun tahmin gun,
mevsimsel ay bazinda. v1 dosyalari (gecmis_<birim>_..., tek istek era5_land, yagis null) kullanilmaz: yeniden indirmede
ERA5-Land Tmin/Tmax da degisti (Tort ayni; 30.11.2026'da Tmin ort. -0,1 C, en cok -1,6 C), tum seri yeniden alinir.
"""
import argparse
import datetime as dt
import gzip
import json
import shutil
import sqlite3
import sys
import time
from pathlib import Path

import pandas as pd
import requests

ROOT = Path(__file__).resolve().parent
POINTS = ROOT.parent / "data" / "points" / "zeytin_il17_noktalar.csv"
BOLGE = None
OUT = ROOT / "veri_hava"
RAW = OUT / "ham"

ARCHIVE = "https://archive-api.open-meteo.com/v1/archive"
FORECAST = "https://api.open-meteo.com/v1/forecast"
SEASONAL = "https://seasonal-api.open-meteo.com/v1/seasonal"
TZ = "Europe/Istanbul"

DAILY = ["temperature_2m_max", "temperature_2m_min", "temperature_2m_mean", "precipitation_sum",
         "et0_fao_evapotranspiration", "shortwave_radiation_sum", "wind_speed_10m_max"]
# Gecmis: degisken grubu -> Open-Meteo modeli. era5_land yagis, ET0, radyasyon ve ruzgari null dondurur.
GECMIS_MODELLERI = {
    "era5_land": ["temperature_2m_max", "temperature_2m_min", "temperature_2m_mean"],
    "era5": ["precipitation_sum", "et0_fao_evapotranspiration", "shortwave_radiation_sum", "wind_speed_10m_max"],
}
GECMIS_MODEL_SUTUNU = {"era5_land": "model_sicaklik", "era5": "model_yagis_et0_rad_ruzgar"}
GECMIS_SURUM = 2  # ham onbellek anahtari ve indirme_durumu.json; v1 = yalniz era5_land (yagis bos)
assert sorted(sum(GECMIS_MODELLERI.values(), [])) == sorted(DAILY)
NASA_AYLIK = ROOT.parent / "data" / "weather" / "nasa_power_aylik.csv"
SEASONAL_VARS = ["temperature_2m_max", "temperature_2m_min", "precipitation_sum",
                 "et0_fao_evapotranspiration", "shortwave_radiation_sum"]
SEASONAL_DAYS = 217  # API'nin izin verdigi en uzun ufuk
SEASONAL_MONTHLY = ["temperature_2m_mean", "temperature_2m_anomaly", "precipitation_mean", "precipitation_anomaly",
                    "soil_moisture_0_to_7cm_anomaly", "soil_moisture_7_to_28cm_anomaly",
                    "soil_moisture_28_to_100cm_anomaly", "shortwave_radiation_anomaly"]

SESSION = requests.Session()


class DownloadPaused(RuntimeError):
    """Kota doldugunda ham veriyi koruyarak basarili bir kontrol noktasi olustur."""


def log(msg):
    print(msg, flush=True)


def get_json(url, params, tries=12):
    """GET + JSON, 429/5xx'te bekleyip tekrar dener. (status, json) dondurur."""
    for k in range(tries):
        try:
            r = SESSION.get(url, params=params, timeout=90)
        except requests.RequestException as e:
            log(f"   baglanti hatasi ({e.__class__.__name__}), {5 * (k + 1)} sn bekleniyor")
            time.sleep(5 * (k + 1))
            continue
        if r.status_code == 200:
            try:
                return 200, r.json()
            except ValueError:  # bazen 200 ile bos/yarim govde donuyor
                log(f"   bos/bozuk JSON yaniti, {5 * (k + 1)} sn sonra tekrar")
                time.sleep(5 * (k + 1))
                continue
        try:
            reason = r.json().get("reason", "")
        except ValueError:
            reason = r.text[:200]
        if r.status_code == 429:
            if "daily" in reason.lower():
                raise DownloadPaused("Gunluk API kotasi doldu; bir sonraki calistirmada devam edilecek.")
            if "hourly" in reason.lower():
                raise DownloadPaused("Saatlik API kotasi doldu; bir sonraki calistirmada devam edilecek.")
            wait = 70
            log(f"   429 {reason[:80]} - {wait} sn bekleniyor")
            time.sleep(wait)
            continue
        if r.status_code >= 500:
            time.sleep(10 * (k + 1))
            continue
        return r.status_code, {"reason": reason}
    raise DownloadPaused(f"Istek tekrar sinirina ulasti: {url}")


def points():
    p = pd.read_csv(POINTS, encoding="utf-8")
    need = {"ilce", "il", "lat", "lon"}
    if not need <= set(p.columns):
        sys.exit(f"{POINTS.name} sutunlari eksik: {need - set(p.columns)}")
    if BOLGE:
        p = p[p["bolge"].isin(BOLGE)]
        if p.empty:
            sys.exit(f"bolge filtresiyle nokta kalmadi: {BOLGE}")
    return p


def daily_frame(j, pt, extra=None):
    d = j["daily"]
    df = pd.DataFrame(d)
    df.insert(0, "tarih", pd.to_datetime(df.pop("time")).dt.date.astype(str))
    for c, v in (("lon", pt.lon), ("lat", pt.lat), ("il", pt.il), ("ilce", pt.ilce), ("birim_id", getattr(pt, "birim_id", ""))):
        df.insert(0, c, v)
    for k, v in (extra or {}).items():
        df[k] = v
    return df


def cached(path, fetch):
    if path.exists() and path.stat().st_size > 0:
        return json.loads(path.read_text(encoding="utf-8"))
    j = fetch()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(j), encoding="utf-8")
    time.sleep(1.0)
    return j


def degisken_modeli():
    return {v: m for m, vs in GECMIS_MODELLERI.items() for v in vs}


def bos_degiskenler(j, vs):
    d = j.get("daily") or {}
    return [v for v in vs if not any(x is not None for x in d.get(v) or [])]


def gecmis_parca(pt, model, vs, a, b):
    """Bir birim, bir model, bir tarih araligi. Ham yanit gecmis_v2_<model>_<birim>_<a>_<b>.json olarak saklanir."""
    f = RAW / f"gecmis_v{GECMIS_SURUM}_{model}_{pt.birim_id}_{a}_{b}.json"

    def fetch():
        prm = dict(latitude=pt.lat, longitude=pt.lon, start_date=a, end_date=b,
                   daily=",".join(vs), timezone=TZ, models=model)
        st, j = get_json(ARCHIVE, prm)
        bos = bos_degiskenler(j, vs) if st == 200 else vs
        if st != 200 or bos:
            log(f"   {model} kullanilamadi ({j.get('reason') or 'bos: ' + ','.join(bos)}), varsayilan modelle deneniyor")
            prm.pop("models")
            st, j = get_json(ARCHIVE, prm)
            if st != 200:
                sys.exit(f"Archive hatasi {pt.ilce}: {j.get('reason')}")
            bos = bos_degiskenler(j, vs)
            if bos:  # null dolu yaniti onbellege yazma; bir sonraki calistirmada tekrar denensin
                raise DownloadPaused(f"{pt.ilce} {a}..{b}: {','.join(bos)} tum donemde bos")
            j["_model"] = "best_match"
        else:
            j["_model"] = model
        return j
    return cached(f, fetch)


def gecmis(start, end=None):
    end = end or (dt.date.today() - dt.timedelta(days=6)).isoformat()
    cuts = [start, "2015-01-01"] if start < "2015-01-01" else [start]
    spans = [(cuts[i], (cuts[i + 1] if i + 1 < len(cuts) else None)) for i in range(len(cuts))]
    spans = [(a, (dt.date.fromisoformat(b) - dt.timedelta(days=1)).isoformat() if b else end) for a, b in spans]
    frames = []
    P = points()
    for n, pt in enumerate(P.itertuples(), 1):
        for a, b in spans:
            try:
                parts = [gecmis_parca(pt, model, vs, a, b) for model, vs in GECMIS_MODELLERI.items()]
            except DownloadPaused as exc:
                # Atomik: kismi indirmede gunluk/aylik CSV yazilmaz (ilerleme ham/ onbelleginde); yalniz durum yazilir.
                # Eski kismi cikti kaldiysa silinir ki is akisi onu data/ altina kopyalamasin.
                for eski in ("hava_gunluk_gecmis.csv", "hava_aylik.csv", "hava_nasa_karsilastirma.csv"):
                    (OUT / eski).unlink(missing_ok=True)
                status = {"history_complete": False, "surum": GECMIS_SURUM, "reason": str(exc), "start": start,
                          "end": end, "target_units": len(P), "completed_units": n - 1,
                          "available_units": len({f.birim_id.iloc[0] for f in frames}),
                          "rows": sum(len(f) for f in frames), "degisken_modeli": degisken_modeli()}
                (OUT / "indirme_durumu.json").write_text(json.dumps(status, ensure_ascii=False, indent=2), encoding="utf-8")
                (OUT / "envanter.txt").write_text(f"KISMI INDIRME: {status}\n", encoding="utf-8")
                raise
            df = None
            for (model, vs), j in zip(GECMIS_MODELLERI.items(), parts):
                x = daily_frame(j, pt, {GECMIS_MODEL_SUTUNU[model]: j.get("_model", model)})
                x = x[[c for c in x if c not in DAILY or c in vs]]
                df = x if df is None else df.merge(x[["tarih"] + vs + [GECMIS_MODEL_SUTUNU[model]]],
                                                   on="tarih", how="outer", validate="one_to_one")
            frames.append(df)
        log(f"[{n}/{len(P)}] gecmis: {pt.ilce} ({pt.il})")
    df = pd.concat(frames, ignore_index=True).drop_duplicates(["birim_id", "tarih"]).sort_values(["il", "ilce", "tarih"])
    df = df[["birim_id", "ilce", "il", "lat", "lon", "tarih"] + DAILY + list(GECMIS_MODEL_SUTUNU.values())]
    df.to_csv(OUT / "hava_gunluk_gecmis.csv", index=False, encoding="utf-8")
    return df


def aylik(df):
    d = df.copy()
    t = pd.to_datetime(d["tarih"])
    d["yil"], d["ay"], d["ay_gunu"] = t.dt.year, t.dt.month, t.dt.days_in_month
    g = d.groupby(["birim_id", "il", "ilce", "yil", "ay"])
    out = g.agg(gun_sayisi=("tarih", "count"),
                tmean=("temperature_2m_mean", "mean"), tmax_ort=("temperature_2m_max", "mean"),
                tmin_ort=("temperature_2m_min", "mean"), yagis_mm=("precipitation_sum", lambda s: s.sum(min_count=1)),
                et0_mm=("et0_fao_evapotranspiration", lambda s: s.sum(min_count=1)),
                radyasyon_ort=("shortwave_radiation_sum", "mean"),
                ruzgar_max_ort=("wind_speed_10m_max", "mean")).reset_index()
    # toplamlar: eksik gun 0 sayilmaz; NASA aylik tablosu gibi en az (ay gunu - 1) gecerli gun gerekir
    ay_gunu = g["ay_gunu"].first().values
    for c, ad in (("precipitation_sum", "yagis"), ("et0_fao_evapotranspiration", "et0")):
        gecerli = g[c].count().values
        out[f"{ad}_eksik_orani"] = 1 - gecerli / ay_gunu
        out[f"{ad}_mm"] = out[f"{ad}_mm"].where(gecerli >= ay_gunu - 1)
    out["don_gunu"] = g["temperature_2m_min"].apply(lambda s: int((s < 0).sum())).values
    out["sicak_gun_30"] = g["temperature_2m_max"].apply(lambda s: int((s >= 30).sum())).values
    out["sicak_gun_35"] = g["temperature_2m_max"].apply(lambda s: int((s >= 35).sum())).values
    out = out.round(3)
    out.to_csv(OUT / "hava_aylik.csv", index=False, encoding="utf-8")
    return out


def nasa_karsilastir(ay, nasa_yolu=None):
    """Birim bazinda aylik korelasyon: Open-Meteo (ERA5/ERA5-Land) - NASA POWER. Kaba tutarlilik kontrolu."""
    nasa_yolu = Path(nasa_yolu or NASA_AYLIK)
    if not nasa_yolu.exists():
        return None, [f"NASA karsilastirmasi: {nasa_yolu} yok"]
    n = pd.read_csv(nasa_yolu, usecols=["birim_id", "yil", "ay", "yagis_mm", "et0_hs_mm", "t2m_ort"])
    m = ay.merge(n, on=["birim_id", "yil", "ay"], suffixes=("", "_nasa"))
    satir = []
    for b, x in m.groupby("birim_id"):
        r = dict(birim_id=b, il=x.il.iloc[0], ilce=x.ilce.iloc[0])
        for ad, c1, c2 in (("yagis", "yagis_mm", "yagis_mm_nasa"), ("et0", "et0_mm", "et0_hs_mm"),
                           ("tmean", "tmean", "t2m_ort")):
            y = x[[c1, c2]].dropna()
            r[f"{ad}_ay_sayisi"] = len(y)
            r[f"{ad}_r"] = y[c1].corr(y[c2]) if len(y) >= 12 else float("nan")
            if ad != "tmean":
                r[f"{ad}_oran"] = y[c1].mean() / y[c2].mean() if len(y) and y[c2].mean() > 0 else float("nan")
        satir.append(r)
    k = pd.DataFrame(satir).round(3)
    k.to_csv(OUT / "hava_nasa_karsilastirma.csv", index=False, encoding="utf-8")
    q = lambda s: f"medyan {s.median():.3f}, p10 {s.quantile(.1):.3f}, min {s.min():.3f}"
    lines = [f"NASA POWER karsilastirmasi ({len(k)} birim, aylik, birim bazinda Pearson r):",
             f"  yagis  r: {q(k.yagis_r)}; ERA5/NASA ortalama orani medyan {k.yagis_oran.median():.2f}"
             f"; r<0.6 birim: {int((k.yagis_r < 0.6).sum())}",
             f"  ET0    r: {q(k.et0_r)} (ERA5 FAO-PM - NASA Hargreaves); oran medyan {k.et0_oran.median():.2f}",
             f"  Tort   r: {q(k.tmean_r)}"]
    return k, lines


def tahmin16():
    P = points()
    frames = []
    now = dt.datetime.now().isoformat(timespec="minutes")
    for n, pt in enumerate(P.itertuples(), 1):
        prm = dict(latitude=pt.lat, longitude=pt.lon, daily=",".join(DAILY), forecast_days=16, timezone=TZ)
        def fetch(prm=prm, pt=pt):
            st, j = get_json(FORECAST, prm)
            if st != 200:
                raise DownloadPaused(f"Tahmin hatasi {pt.ilce}: {j.get('reason')}")
            return j
        j = cached(RAW / f"tahmin16_{pt.birim_id}_{now[:10]}.json", fetch)
        frames.append(daily_frame(j, pt, {"indirme_zamani": now}))
        time.sleep(0.5)
        log(f"[{n}/{len(P)}] 16 gun tahmin: {pt.ilce}")
    df = pd.concat(frames, ignore_index=True)
    df.to_csv(OUT / "hava_tahmin_16gun.csv", index=False, encoding="utf-8")
    return df


def mevsimsel():
    """ECMWF SEAS5: gunluk 51 uye (~7 ay) + aylik anomaliler (6 ay). Model ayda bir guncellenir, onbellek ay bazinda."""
    P = points()
    now = dt.datetime.now().isoformat(timespec="minutes")
    key = now[:7]
    daily, members, anom = [], [], []
    for n, pt in enumerate(P.itertuples(), 1):
        def fetch_daily(pt=pt):
            prm = dict(latitude=pt.lat, longitude=pt.lon, daily=",".join(SEASONAL_VARS),
                       forecast_days=SEASONAL_DAYS, timezone=TZ)
            st, j = get_json(SEASONAL, prm)
            if st != 200:
                raise DownloadPaused(f"Mevsimsel tahmin hatasi {pt.ilce}: {j.get('reason')}")
            return j

        def fetch_monthly(pt=pt):
            prm = dict(latitude=pt.lat, longitude=pt.lon, monthly=",".join(SEASONAL_MONTHLY), timezone=TZ)
            st, j = get_json(SEASONAL, prm)
            if st != 200:
                raise DownloadPaused(f"Mevsimsel anomali hatasi {pt.ilce}: {j.get('reason')}")
            return j
        j = cached(RAW / f"mevsimsel_{pt.birim_id}_{key}.json", fetch_daily)
        jm = cached(RAW / f"mevsimsel_aylik_{pt.birim_id}_{key}.json", fetch_monthly)
        ids = dict(birim_id=pt.birim_id, il=pt.il, ilce=pt.ilce)
        d = j["daily"]
        t = pd.Series([str(x)[:10] for x in d["time"]])
        out = pd.DataFrame({"tarih": t})
        long = []
        for v in SEASONAL_VARS:
            cols = [k for k in d if k.startswith(v) and "anomaly" not in k]
            if not cols:
                continue
            m = pd.DataFrame({k: d[k] for k in cols}).apply(pd.to_numeric, errors="coerce")
            out[v + "_ort"], out[v + "_min"], out[v + "_max"] = m.mean(axis=1), m.min(axis=1), m.max(axis=1)
            out[v + "_p10"], out[v + "_p90"] = m.quantile(0.1, axis=1), m.quantile(0.9, axis=1)
            out[v + "_uye_sayisi"] = len(cols)
            mm = m.set_axis([c.split("_member")[1] if "_member" in c else "00" for c in cols], axis=1)
            mm["ay"] = t.str[:7].values
            agg = "sum" if v in ("precipitation_sum", "et0_fao_evapotranspiration") else "mean"
            gun = mm.groupby("ay").size()
            # yalnizca o aydaki tum gunleri dolu olan uyeler (ufkun sonunda bazi degiskenler erken bitiyor)
            g = mm.groupby("ay").agg(agg).where(mm.groupby("ay").count().eq(gun, axis=0))
            long.append(g.stack(future_stack=True).rename(v).rename_axis(["ay", "uye"]).reset_index()
                          .merge(gun.rename("gun_sayisi").reset_index(), on="ay"))
        for c, v in reversed(list(ids.items())):
            out.insert(0, c, v)
        out["tahmin_ayi"] = key  # ayni ay icinde tekrar calistirinca dosya degismesin
        daily.append(out)
        if long:
            u = long[0]
            for x in long[1:]:
                u = u.merge(x, on=["ay", "uye", "gun_sayisi"], how="outer")
            members.append(u.assign(**ids))
        mo = jm.get("monthly") or {}
        if mo.get("time"):
            a = pd.DataFrame(mo).rename(columns={"time": "ay"})
            a["ay"] = a["ay"].astype(str).str[:7]
            anom.append(a.assign(**ids))
        log(f"[{n}/{len(P)}] mevsimsel: {pt.ilce}")
    df = pd.concat(daily, ignore_index=True).round(3)
    df.to_csv(OUT / "hava_mevsimsel_tahmin.csv", index=False, encoding="utf-8")
    if members:
        u = pd.concat(members, ignore_index=True).round(3)
        u["tahmin_ayi"] = key
        u.to_csv(OUT / "hava_mevsimsel_uye_aylik.csv", index=False, encoding="utf-8")
    if anom:
        a = pd.concat(anom, ignore_index=True).round(4)
        a["tahmin_ayi"] = key
        a.to_csv(OUT / "hava_mevsimsel_anomali.csv", index=False, encoding="utf-8")
    return df


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sadece-gecmis", action="store_true")
    ap.add_argument("--sadece-tahmin", action="store_true")
    ap.add_argument("--baslangic", default="2003-10-01")
    ap.add_argument("--bitis", help="Gecmis icin sabit son tarih; devam eden indirmede onbellegi korur.")
    ap.add_argument("--bolge", help="virgullu bolge filtresi, orn. Ege veya Ege,Marmara (Akdeniz, Guneydogu da var)")
    ap.add_argument("--noktalar", help="alternatif nokta CSV (ilce,il,lat,lon[,birim_id])")
    ap.add_argument("--yayinla", action="store_true",
                    help="gecmis eksiksiz bittiyse ciktilari data/weather/openmeteo/ altina yaz (kismi indirmede yazmaz)")
    a = ap.parse_args()
    global POINTS, BOLGE
    if a.noktalar:
        POINTS = Path(a.noktalar).resolve()
    if a.bolge:
        BOLGE = [b.strip() for b in a.bolge.split(",")]
    OUT.mkdir(exist_ok=True)
    RAW.mkdir(exist_ok=True)
    tables, lines = {}, []
    if not a.sadece_tahmin:
        try:
            g = gecmis(a.baslangic, a.bitis)
        except DownloadPaused as exc:
            log(str(exc))
            return
        tables["hava_gunluk_gecmis"], tables["hava_aylik"] = g, aylik(g)
        status = {"history_complete": True, "surum": GECMIS_SURUM, "start": a.baslangic,
                  "end": a.bitis or g.tarih.max(), "target_units": len(points()),
                  "completed_units": g.birim_id.nunique(), "rows": len(g), "degisken_modeli": degisken_modeli()}
        (OUT / "indirme_durumu.json").write_text(json.dumps(status, ensure_ascii=False, indent=2), encoding="utf-8")
        lines.append(f"gecmis gunluk: {len(g)} satir, {g.ilce.nunique()} ilce, {g.tarih.min()} .. {g.tarih.max()}")
        lines.append(f"eksik deger (gunluk): {int(g[DAILY].isna().sum().sum())}")
        lines += [f"  {c}: {int(g[c].isna().sum())} bos ({g[c].isna().mean():.2%}), model "
                  f"{','.join(sorted(g[GECMIS_MODEL_SUTUNU[degisken_modeli()[c]]].dropna().unique()))}" for c in DAILY]
        A = tables["hava_aylik"]
        tam_ay = A.gun_sayisi.eq(pd.to_datetime(A.yil.astype(str) + "-" + A.ay.astype(str) + "-01").dt.days_in_month)
        lines.append(f"aylik: {len(A)} satir; yagis_mm bos {int(A.yagis_mm.isna().sum())} (tam aylarda "
                     f"{int(A.yagis_mm[tam_ay].isna().sum())}), et0_mm bos {int(A.et0_mm.isna().sum())}; "
                     f"eksik gun orani ort. yagis {A.yagis_eksik_orani.mean():.4f}, et0 {A.et0_eksik_orani.mean():.4f}")
        k, kl = nasa_karsilastir(A)
        lines += kl
        if k is not None:
            tables["hava_nasa_karsilastirma"] = k
    if not a.sadece_gecmis:
        try:
            t = tahmin16()
            tables["hava_tahmin_16gun"] = t
            lines.append(f"16 gun tahmin: {len(t)} satir, {t.tarih.min()} .. {t.tarih.max()}")
            forecast_status = {"forecast_complete": True, "forecast_date": dt.date.today().isoformat(),
                               "forecast_units": int(t.birim_id.nunique()), "downloaded_at": dt.datetime.now().isoformat()}
            try:
                m = mevsimsel()
                tables["hava_mevsimsel_tahmin"] = m
                lines.append(f"mevsimsel tahmin: {len(m)} satir, {m.tarih.min()} .. {m.tarih.max()}")
                forecast_status.update(seasonal_month=dt.date.today().isoformat()[:7], seasonal_available=True)
            except DownloadPaused as exc:
                lines.append(f"mevsimsel tahmin: alinamadi ({exc})")
                forecast_status.update(seasonal_available=False, seasonal_reason=str(exc))
        except DownloadPaused as exc:
            forecast_status = {"forecast_complete": False, "forecast_date": None, "reason": str(exc)}
            log(str(exc))
        (OUT / "tahmin_durumu.json").write_text(json.dumps(forecast_status, ensure_ascii=False, indent=2), encoding="utf-8")
    con = sqlite3.connect(OUT / "hava.sqlite")
    for k, v in tables.items():
        v.to_sql(k, con, index=False, if_exists="replace")
    con.close()
    (OUT / ("envanter_tahmin.txt" if a.sadece_tahmin else "envanter.txt")).write_text("\n".join(lines), encoding="utf-8")
    log("\n".join(lines))
    if a.yayinla and "hava_gunluk_gecmis" in tables:
        yayinla(tables["hava_gunluk_gecmis"])


GECMIS_CIKTILARI = ("hava_gunluk_gecmis.csv", "hava_aylik.csv", "hava_nasa_karsilastirma.csv",
                    "indirme_durumu.json", "envanter.txt")


def yayinla(g, hedef=None):
    """Eksiksiz gecmisi data/weather/openmeteo/ altina yazar. Kismi ya da daha az birimli cikti mevcut dosyayi ezmez."""
    hedef = Path(hedef or ROOT.parent / "data" / "weather" / "openmeteo")
    durum = json.loads((OUT / "indirme_durumu.json").read_text(encoding="utf-8"))
    tam = (durum.get("history_complete") and durum.get("surum") == GECMIS_SURUM
           and durum.get("completed_units") == durum.get("target_units") == g.birim_id.nunique())
    if not tam:
        sys.exit(f"yayinlanmadi: gecmis eksik ({durum})")
    if g[GECMIS_MODELLERI["era5"]].isna().all().any():
        sys.exit("yayinlanmadi: yagis/ET0/radyasyon/ruzgardan biri tum donemde bos")
    eski = hedef / "hava_gunluk_gecmis.csv.gz"
    if eski.exists():
        n_eski = pd.read_csv(eski, usecols=["birim_id"]).birim_id.nunique()
        if g.birim_id.nunique() < n_eski:
            sys.exit(f"yayinlanmadi: yeni dosyada {g.birim_id.nunique()} birim var, mevcut dosyada {n_eski}")
    hedef.mkdir(parents=True, exist_ok=True)
    for ad in GECMIS_CIKTILARI:
        kaynak = OUT / ad
        if not kaynak.exists():
            continue
        if ad == "hava_aylik.csv" or not ad.endswith(".csv"):
            shutil.copyfile(kaynak, hedef / ad)
        else:  # is akisindaki gzip -n ile ayni: zaman damgasi ve dosya adi gomulmez
            with open(kaynak, "rb") as fi, open(hedef / (ad + ".gz"), "wb") as fo, \
                    gzip.GzipFile(filename="", mode="wb", fileobj=fo, mtime=0) as gz:
                shutil.copyfileobj(fi, gz)
    log(f"yayinlandi: {hedef} ({g.birim_id.nunique()} birim, {len(g)} satir)")


if __name__ == "__main__":
    main()
