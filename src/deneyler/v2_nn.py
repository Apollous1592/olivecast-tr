"""
Model v2 deneyleri (2): log olcekte dogrusal model, dogrusal + GBM hibriti ve sinir agi (PyTorch).

Agac modelleri (HGB, XGBoost) egitimde gorulmus verim araliginin disina tahmin uretemez. Hedef log(verim) ve
gecikmeler log olcekte verildiginde dogrusal ve sinir agi modelleri capa duzeyiyle birlikte buyuyen tahmin
uretebilir. Sinir agi: birim ve il gomme (embedding) + iki gizli katman (MLP), L1 kaybi, 3 tohumlu topluluk.

Degerlendirme v2_deney.py ile ayni (rolling-origin 2012-2025, egitim yil < Y; 2023-2025 iyimser).
  python src/deneyler/v2_nn.py --kesim=-1,6
Cikti: data/model/v2/nn_<kesim>.csv, nn_tahmin_<kesim>.csv.gz
"""
import argparse
import json

import numpy as np
import pandas as pd
import torch
from sklearn.linear_model import Ridge

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # src/: operasyonel moduller

import model_tahmin as mt
import ozellik_uret as oz
import v2_deney as v2
from model_arama import kur

E = v2.E
LOG = ["lag1", "lag2", "lag3", "ort3", "y_2", "y_3", "y_4", "olcek4", "faz_ort", "il_lag1", "tr_lag1", "y_1"]
torch.set_num_threads(1)


class Hazirlik:
    """Egitim satirlarindan ogrenilen donusum: log gecikmeler, medyanla doldurma, standartlastirma."""

    def __init__(self, tr, feats):
        self.feats = [f for f in feats if f not in ("il_kod",)]
        X = self._log(tr)
        self.med = X.median()
        X = X.fillna(self.med)
        self.ort, self.ss = X.mean(), X.std().replace(0, 1).fillna(1)

    def _log(self, D):
        X = D[self.feats].astype(float).copy()
        for c in X:
            if c in LOG:
                X[c] = np.log(X[c].clip(lower=0) + E)
        return X

    def __call__(self, D):
        X = self._log(D).fillna(self.med)
        return ((X - self.ort) / self.ss).fillna(0).to_numpy(np.float32)


class Ag(torch.nn.Module):
    def __init__(self, n_x, n_birim, n_il, gizli=64, birim_dim=8, il_dim=4, dusurme=0.2):
        super().__init__()
        self.birim = torch.nn.Embedding(n_birim, birim_dim)
        self.il = torch.nn.Embedding(n_il, il_dim)
        self.mlp = torch.nn.Sequential(
            torch.nn.Linear(n_x + birim_dim + il_dim, gizli), torch.nn.GELU(), torch.nn.Dropout(dusurme),
            torch.nn.Linear(gizli, gizli), torch.nn.GELU(), torch.nn.Dropout(dusurme), torch.nn.Linear(gizli, 1))
        # artik baglanti: log(capa) dogrudan cikisa eklenir, ag yalnizca sapmayi ogrenir
        self.dogrusal = torch.nn.Linear(n_x, 1)

    def forward(self, x, b, i):
        z = torch.cat([x, self.birim(b), self.il(i)], dim=1)
        return (self.mlp(z) + self.dogrusal(x)).squeeze(1)


def nn_tahmin(tr, te, feats, tohumlar=(0, 1, 2), donem=150, lr=3e-3, wd=1e-3):
    h = Hazirlik(tr, feats)
    birimler = {b: k for k, b in enumerate(sorted(set(tr.birim_id) | set(te.birim_id)))}
    iller = {b: k for k, b in enumerate(sorted(set(tr.il) | set(te.il)))}
    Xtr, Xte = torch.tensor(h(tr)), torch.tensor(h(te))
    btr = torch.tensor(tr.birim_id.map(birimler).to_numpy())
    bte = torch.tensor(te.birim_id.map(birimler).to_numpy())
    itr, ite = torch.tensor(tr.il.map(iller).to_numpy()), torch.tensor(te.il.map(iller).to_numpy())
    ytr = torch.tensor(np.log(tr.y.to_numpy() + E), dtype=torch.float32)
    out = []
    for s in tohumlar:
        torch.manual_seed(s)
        m = Ag(Xtr.shape[1], len(birimler), len(iller))
        opt = torch.optim.AdamW(m.parameters(), lr=lr, weight_decay=wd)
        sch = torch.optim.lr_scheduler.CosineAnnealingLR(opt, donem)
        n = len(ytr)
        for _ in range(donem):
            m.train()
            for idx in torch.randperm(n).split(1024):
                opt.zero_grad()
                kayip = torch.nn.functional.l1_loss(m(Xtr[idx], btr[idx], itr[idx]), ytr[idx])
                kayip.backward()
                opt.step()
            sch.step()
        m.eval()
        with torch.no_grad():
            out.append(m(Xte, bte, ite).numpy())
    return np.exp(np.mean(out, axis=0)) - E


def ridge_tahmin(tr, te, feats, alfa=10.0):
    h = Hazirlik(tr, feats)
    m = Ridge(alpha=alfa).fit(h(tr), np.log(tr.y + E))
    return m, h, np.exp(m.predict(h(te))) - E


def hibrit_tahmin(tr, te, feats, ps):
    m, h, _ = ridge_tahmin(tr, te, feats)
    art_tr = np.log(tr.y + E) - m.predict(h(tr))
    taban = m.predict(h(te))
    r = np.mean([kur(q, feats).fit(tr[feats], art_tr).predict(te[feats]) for q in ps], axis=0)
    return np.exp(taban + r) - E


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--kesim", default="-1,6")
    ap.add_argument("--modeller", default="ridge,hibrit,nn")
    a = ap.parse_args()
    ayar = json.loads((mt.OUT / "dogrulama_ayar.json").read_text(encoding="utf-8"))
    mt.GENIS = ayar["genis"]
    mt.SECILI = mt.secili_yukle(mt.GENIS)
    d = mt.panel(mt.GENIS)
    G = oz.izgara(oz.aylik_tablo(), 2026)
    for k in [int(x) for x in a.kesim.split(",")]:
        D = v2.faz_ozellikleri(mt.veri(d, G, k, 2025), mt.ufuk(k))
        D = D[D.yil >= 2006]
        setler = mt.ozellik_setleri(D)
        c = mt.SECILI[k]
        ps = [c["parametre"]] if c["motor"] != "topluluk" else [c["parametre"]["hgb"], c["parametre"]["xgb"]]
        ps = [{**p, "kayip": "l1"} for p in ps]
        temel = setler[c["set"]]
        fsets = {"v1set": temel, "v1set+faz": temel + [f for f in v2.FAZ if f in D and f not in temel]}
        val = D[D.yil.isin(v2.YILLAR) & D.il17].copy()
        sonuc = [dict(kesim=k, model=c0, **v2.olc(val, c0)) for c0 in ("naive", "ort3")]
        for fs, feats in fsets.items():
            for ad in a.modeller.split(","):
                col = f"{fs}|{ad}"
                pr = []
                for Y in v2.YILLAR:
                    tr = D[(D.yil < Y) & D.y.notna() & D.ort3.notna()]
                    te = D[(D.yil == Y) & D.il17]
                    if ad == "ridge":
                        p = ridge_tahmin(tr, te, feats)[2]
                    elif ad == "hibrit":
                        p = hibrit_tahmin(tr, te, feats, ps)
                    else:
                        p = nn_tahmin(tr, te, feats)
                    pr.append(pd.Series(np.clip(p, 0, None), index=te.index))
                val[col] = pd.concat(pr)
                r = dict(kesim=k, model=col, **v2.olc(val, col))
                sonuc.append(r)
                print(r, flush=True)
        pd.DataFrame(sonuc).to_csv(v2.OUT / f"nn_{k}.csv", index=False)
        val[["birim_id", "il", "yil", "y", "uretim_ton", "naive", "ort3"] + [x for x in val if "|" in x]].to_csv(
            v2.OUT / f"nn_tahmin_{k}.csv.gz", index=False)


if __name__ == "__main__":
    main()
