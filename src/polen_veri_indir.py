"""
Zeytin poleni verilerini indirir ve Turkiye icin ozetler.

Kaynaklar
  1) FMI / SILAM Avrupa polen yeniden analizi v1.1 (CC BY 4.0), 1985-2022,
     yillik "Seasonal Pollen Integral" (SPI) haritalari, ~0.1 derece.
     Sofiev ve dig. (2024), Scientific Data 11, 1082, doi:10.1038/s41597-024-03686-2
     https://european-pollen-reanalysis.lake.fmi.fi/v_1.1/SPI_maps/
  2) CAMS Avrupa hava kalitesi tahmini, Open-Meteo Air Quality API uzerinden
     saatlik olive_pollen (Ekim 2023 sonrasi; ticari olmayan kullanim).
     https://open-meteo.com/en/docs/air-quality-api

Kurulum (Windows, bir kez):
  py -m pip install requests xarray netCDF4 pandas numpy

Calistirma (bu dosyanin bulundugu klasorde):
  py polen_veri_indir.py            # her seyi indir ve ozetle
  py polen_veri_indir.py --sadece-fmi
  py polen_veri_indir.py --sadece-openmeteo

Ciktilar (veri/ klasoru):
  fmi_spi/cnc_srf_OLIVE_SPI_<yil>.nc4     ham yillik haritalar (~1.2 MB/yil)
  fmi_olive_spi_turkiye_grid.csv          Turkiye kutusundaki tum hucreler x yil
  fmi_olive_spi_ilceler.csv               zeytin ilceleri x yil (en yakin hucre)
  openmeteo_olive_pollen_saatlik.csv      ilce x saat (2023-10 sonrasi)
  openmeteo_olive_pollen_yillik.csv       ilce x yil sezon toplami
  envanter.txt                            ne kadar veri indigini ozetler
"""
import argparse
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
import requests
import xarray as xr

FMI_BASE = "https://european-pollen-reanalysis.lake.fmi.fi/v_1.1/SPI_maps/"
FMI_YEARS = range(1985, 2023)
OM_URL = "https://air-quality-api.open-meteo.com/v1/air-quality"
OM_START, OM_END = "2023-10-01", "2025-12-31"
# Turkiye sinirlayici kutusu (derece)
TR_LAT, TR_LON = (35.8, 42.2), (25.6, 44.9)

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "veri"
POINTS = ROOT / "zeytin_ilceleri_noktalar.csv"


def log(msg):
    print(msg, flush=True)


def download(url, dest, tries=3):
    if dest.exists() and dest.stat().st_size > 0:
        return True
    dest.parent.mkdir(parents=True, exist_ok=True)
    for k in range(tries):
        try:
            with requests.get(url, stream=True, timeout=120) as r:
                if r.status_code == 404:
                    log(f"  bulunamadi: {url}")
                    return False
                r.raise_for_status()
                tmp = dest.with_suffix(dest.suffix + ".part")
                with open(tmp, "wb") as f:
                    for chunk in r.iter_content(1 << 20):
                        f.write(chunk)
                tmp.replace(dest)
            return True
        except requests.RequestException as e:
            log(f"  hata ({k + 1}/{tries}): {e}")
            time.sleep(5 * (k + 1))
    return False


def _coord_names(ds):
    lat = next((c for c in ("lat", "latitude", "y") if c in ds.coords or c in ds.dims), None)
    lon = next((c for c in ("lon", "longitude", "x") if c in ds.coords or c in ds.dims), None)
    if lat is None or lon is None:
        raise ValueError(f"enlem/boylam koordinati bulunamadi: {list(ds.coords)} {list(ds.dims)}")
    return lat, lon


def _main_var(ds, lat, lon):
    cands = [v for v in ds.data_vars if lat in ds[v].dims and lon in ds[v].dims]
    if not cands:
        raise ValueError(f"2B veri degiskeni bulunamadi: {list(ds.data_vars)}")
    olive = [v for v in cands if "OLIV" in v.upper()]
    return (olive or cands)[0]


def read_spi(path):
    """Bir yillik SPI dosyasini (lat, lon) 2B DataArray olarak dondurur."""
    ds = xr.open_dataset(path)
    lat, lon = _coord_names(ds)
    var = _main_var(ds, lat, lon)
    da = ds[var]
    extra = [d for d in da.dims if d not in (lat, lon)]
    if extra:  # zaman / seviye boyutu varsa tek degere indir
        da = da.sum(dim=extra) if "time" in extra and da.sizes.get("time", 1) > 1 else da.isel({d: 0 for d in extra})
    da = da.rename({lat: "lat", lon: "lon"}).sortby("lat")
    units = da.attrs.get("units", "?")
    return da.load(), var, units


def fmi_step(points):
    log("FMI yillik SPI haritalari indiriliyor (38 dosya, ~46 MB)...")
    ok = []
    for y in FMI_YEARS:
        name = f"cnc_srf_OLIVE_SPI_{y}.nc4"
        if download(FMI_BASE + name, OUT / "fmi_spi" / name):
            ok.append(y)
    download(FMI_BASE + "_all_years_SPI_mean_cnc_srf_OLIVE_.nc4", OUT / "fmi_spi" / "_all_years_SPI_mean_cnc_srf_OLIVE_.nc4")
    log(f"  indirilen yil: {len(ok)} ({min(ok) if ok else '-'}-{max(ok) if ok else '-'})")

    grid_rows, pt_rows, meta = [], [], {}
    for y in ok:
        da, var, units = read_spi(OUT / "fmi_spi" / f"cnc_srf_OLIVE_SPI_{y}.nc4")
        meta = {"degisken": var, "birim": units,
                "cozunurluk_lat": float(np.abs(np.diff(da.lat.values)).mean()),
                "cozunurluk_lon": float(np.abs(np.diff(da.lon.values)).mean())}
        tr = da.sel(lat=slice(*TR_LAT), lon=slice(*TR_LON))
        df = tr.to_dataframe(name="spi").reset_index()[["lat", "lon", "spi"]]
        df["yil"] = y
        grid_rows.append(df)
        for _, p in points.iterrows():
            v = da.sel(lat=p.lat, lon=p.lon, method="nearest")
            pt_rows.append({"ilce": p.ilce, "il": p.il, "bolge": p.bolge, "yil": y,
                            "hucre_lat": float(v.lat), "hucre_lon": float(v.lon), "spi": float(v)})
    if not grid_rows:
        return None
    grid = pd.concat(grid_rows, ignore_index=True)
    grid.to_csv(OUT / "fmi_olive_spi_turkiye_grid.csv", index=False)
    pts = pd.DataFrame(pt_rows)
    pts.to_csv(OUT / "fmi_olive_spi_ilceler.csv", index=False)
    return grid, pts, meta


def openmeteo_step(points):
    log(f"Open-Meteo (CAMS) olive_pollen indiriliyor: {OM_START} - {OM_END}...")
    frames = []
    for _, p in points.iterrows():
        params = {"latitude": p.lat, "longitude": p.lon, "hourly": "olive_pollen",
                  "domains": "cams_europe", "start_date": OM_START, "end_date": OM_END,
                  "timezone": "Europe/Istanbul"}
        try:
            r = requests.get(OM_URL, params=params, timeout=120)
            r.raise_for_status()
            h = r.json().get("hourly", {})
            df = pd.DataFrame({"zaman": h.get("time", []), "olive_pollen": h.get("olive_pollen", [])})
            df["ilce"], df["il"] = p.ilce, p.il
            frames.append(df)
            log(f"  {p.ilce}: {df['olive_pollen'].notna().sum()} dolu saat")
        except (requests.RequestException, ValueError) as e:
            log(f"  {p.ilce}: hata {e}")
        time.sleep(1)  # ucretsiz kotaya saygi
    if not frames:
        return None
    hourly = pd.concat(frames, ignore_index=True)
    hourly["zaman"] = pd.to_datetime(hourly["zaman"])
    hourly.to_csv(OUT / "openmeteo_olive_pollen_saatlik.csv", index=False)
    yearly = (hourly.assign(yil=hourly["zaman"].dt.year)
              .groupby(["ilce", "il", "yil"])
              .agg(sezon_toplam_saatlik=("olive_pollen", "sum"),
                   dolu_saat=("olive_pollen", lambda s: int(s.notna().sum())),
                   tepe=("olive_pollen", "max"))
              .reset_index())
    yearly.to_csv(OUT / "openmeteo_olive_pollen_yillik.csv", index=False)
    return hourly, yearly


def inventory(fmi, om, points):
    lines = ["ZEYTIN POLENI VERI ENVANTERI", "=" * 40]
    if fmi:
        grid, pts, meta = fmi
        nz = grid[grid.spi > 0]
        lines += [
            "FMI SILAM yeniden analizi (yillik SPI):",
            f"  degisken={meta['degisken']}  birim={meta['birim']}  "
            f"cozunurluk~{meta['cozunurluk_lat']:.3f}x{meta['cozunurluk_lon']:.3f} derece",
            f"  yillar: {grid.yil.min()}-{grid.yil.max()} ({grid.yil.nunique()} yil)",
            f"  Turkiye kutusundaki hucre: {grid[['lat','lon']].drop_duplicates().shape[0]}",
            f"  SPI>0 olan hucre (en az bir yil): {nz[['lat','lon']].drop_duplicates().shape[0]}",
            f"  ilce noktasi: {pts.ilce.nunique()}  satir: {len(pts)}",
            "  ilce bazinda 2004-2022 ortalama SPI (TUIK paneliyle ortusen donem):",
        ]
        m = pts[pts.yil.between(2004, 2022)].groupby(["bolge", "ilce"]).spi.agg(["mean", "std"])
        lines += ["    " + l for l in m.round(1).to_string().splitlines()]
        zero = pts.groupby("ilce").spi.max()
        zero = zero[zero <= 0]
        if len(zero):
            lines.append(f"  UYARI: hic polen gostermeyen ilceler: {', '.join(zero.index)}")
    else:
        lines.append("FMI verisi indirilemedi.")
    lines.append("")
    if om:
        hourly, yearly = om
        lines += ["Open-Meteo / CAMS saatlik olive_pollen:",
                  f"  donem: {hourly.zaman.min()} - {hourly.zaman.max()}",
                  f"  dolu saat orani: {hourly.olive_pollen.notna().mean():.1%}",
                  "  yillik sezon toplamlari (ilk 10 satir):"]
        lines += ["    " + l for l in yearly.head(10).to_string(index=False).splitlines()]
    else:
        lines.append("Open-Meteo verisi indirilmedi.")
    txt = "\n".join(lines)
    (OUT / "envanter.txt").write_text(txt, encoding="utf-8")
    log("\n" + txt)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--sadece-fmi", action="store_true")
    ap.add_argument("--sadece-openmeteo", action="store_true")
    a = ap.parse_args(argv)
    OUT.mkdir(exist_ok=True)
    points = pd.read_csv(POINTS)
    fmi = None if a.sadece_openmeteo else fmi_step(points)
    om = None if a.sadece_fmi else openmeteo_step(points)
    inventory(fmi, om, points)


if __name__ == "__main__":
    sys.exit(main())
