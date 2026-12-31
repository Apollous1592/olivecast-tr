"""
TUIK "Bitkisel Uretim" bulten zincirini kontrol eder; yeni 1. tahmin, 2. tahmin ya da kesin (Istatistikleri) bulteni
yayimlandiysa zeytin satirini data/raw/tuik_tahmin/zeytin_tahminleri.csv dosyasina ekler (CRLF korunur).

Kaynak: TUIK veri portali JSON API'si (https://veriportali.tuik.gov.tr/api/tr/press/<id>). Dosyadaki en son TUIK
bulteninden baslanir; bultenin `lastPress` ve `previousPresses` alanlari zincirdeki tum bultenleri verir. Rakam,
bultenin "Meyve ... uretim miktarlari" xls tablosundaki "Zeytin - Olive" satirindan okunur ve tablodaki degisim
yuzdesiyle capraz kontrol edilir; tutmazsa satir yazilmaz.

  python src/tuik_bulten_kontrol.py            # yeni bulten varsa ekler
  python src/tuik_bulten_kontrol.py --kuru     # yalniz ne eklenecegini yazar
GitHub Actions her gun calistirir.
"""
import argparse
import csv
import html
import io
import re
import sys
from pathlib import Path

import pandas as pd
import requests

ROOT = Path(__file__).resolve().parents[1]
DOSYA = ROOT / "data/raw/tuik_tahmin/zeytin_tahminleri.csv"
API = "https://veriportali.tuik.gov.tr"
BASLIK = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
                        "Chrome/126.0 Safari/537.36",
          "X-Requested-With": "XMLHttpRequest", "Accept": "application/json"}
TUR = {"Bitkisel Üretim 1.Tahmini": "1_tahmin", "Bitkisel Üretim 2.Tahmini": "2_tahmin",
       "Bitkisel Üretim İstatistikleri": "kesin"}


def bulten(pid):
    r = requests.get(f"{API}/api/tr/press/{pid}", headers=BASLIK, timeout=60)
    r.raise_for_status()
    d = r.json()
    if d.get("isError"):
        raise RuntimeError(f"press {pid}: {d.get('message')}")
    return d["data"]


def oku():
    with open(DOSYA, encoding="utf-8", newline="") as f:  # CRLF korunur (satir sonu cevirisi yapma)
        return f.read()


def mevcut():
    lines = oku().split("\r\n")
    rows = list(csv.DictReader(io.StringIO("\n".join(lines))))
    var = {(int(r["yil"]), r["tahmin_turu"]) for r in rows if r["kaynak"] == "TÜİK" and r["tur"] == "toplam"}
    ids = [int(m.group(1)) for r in rows if r["kaynak"] == "TÜİK" for m in [re.search(r"/press/(\d+)", r["url"])] if m]
    return var, max(ids)


def zeytin_satiri(d):
    t = next(x for x in d["tables"] if "Meyve" in x["title"])
    r = requests.get(API + t["url"], headers=BASLIK, timeout=120)
    r.raise_for_status()
    x = pd.read_excel(io.BytesIO(r.content), header=None)
    for _, row in x.iterrows():
        ad = " ".join(str(v) for v in row.values if isinstance(v, str))
        if "Zeytin" in ad and "Olive" in ad and "diğer" not in ad.lower():
            nums = [float(v) for v in row.values if isinstance(v, (int, float)) and pd.notna(v)]
            onceki, simdi, degisim = nums[0], nums[2], nums[4]
            if abs((simdi / onceki - 1) * 100 - degisim) > 0.5:
                raise ValueError(f"tablo tutarsiz: {nums}")
            return round(simdi), round(degisim, 2), round(onceki)
    raise ValueError("Zeytin satiri bulunamadi")


def zeytin_cumlesi(d):
    t = html.unescape(re.sub(r"\s+", " ", re.sub("<[^>]+>", " ", d.get("content", ""))))
    c = [s.strip() for s in re.split(r"(?<=[.!?])\s", t) if "zeytin" in s.lower()]
    return c[0] if c else ""


def satir(pid, d, tur):
    ton, degisim, onceki = zeytin_satiri(d)
    cumle = zeytin_cumlesi(d)
    not_ = (f"TÜİK bülteni '{d['title']}, {d['period']}' (press id {pid}), 'Meyve ürünleri, içecek ve baharat bitkileri "
            f"üretim miktarları' xls tablosu, Zeytin satırı (önceki yıl: {onceki} t); "
            + (f'bülten metni: "{cumle}"; ' if cumle else "") + "tuik_bulten_kontrol.py ile otomatik eklendi")
    return [str(int(d["period"])), "TÜİK", tur, d["date"][:10], str(ton), f"{degisim:.2f}".rstrip("0").rstrip("."),
            "toplam", f"{API}/tr/press/{pid}", not_]


def ekle(yeni):
    lines = oku().split("\r\n")
    for r in yeni:
        buf = io.StringIO()
        csv.writer(buf, lineterminator="").writerow(r)
        yil = r[0]
        konum = max((i for i, l in enumerate(lines) if l.startswith(yil + ",")), default=len(lines) - 1)
        lines.insert(konum + 1, buf.getvalue())
    with open(DOSYA, "w", encoding="utf-8", newline="") as f:
        f.write("\r\n".join(lines))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--kuru", action="store_true")
    a = ap.parse_args()
    var, son_id = mevcut()
    d = bulten(son_id)
    zincir = [d.get("lastPress")] + list(d.get("previousPresses") or [])
    yeni = []
    for p in zincir:
        if not p or p["title"] not in TUR:
            continue
        yil, tur = int(p["period"]), TUR[p["title"]]
        if yil < 2010 or (yil, tur) in var:
            continue
        pid = int(re.search(r"/press/(\d+)", p["url"]).group(1))
        try:
            b = bulten(pid)
            yeni.append(satir(pid, b, tur))
            print(f"yeni bulten: {yil} {tur} (press {pid}): {yeni[-1][4]} t, %{yeni[-1][5]}")
        except Exception as e:  # tablo henuz yuklenmemis olabilir; ertesi gun tekrar denenir
            print(f"UYARI {yil} {tur} (press {pid}) okunamadi: {e}", file=sys.stderr)
    if not yeni:
        print(f"yeni bulten yok (son kayitli press {son_id}; zincirde {len(zincir)} bulten)")
        return
    if a.kuru:
        print("--kuru: dosyaya yazilmadi")
        return
    ekle(yeni)
    print(f"{len(yeni)} satir eklendi -> {DOSYA.name}")


if __name__ == "__main__":
    main()
