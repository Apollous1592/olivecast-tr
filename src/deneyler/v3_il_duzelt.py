"""İl×yıl artığı deneyi (Yontem 8c, 'İl düzeyi'). python src/deneyler/v3_il_duzelt.py"""
import sys, warnings; sys.path.insert(0, str(__import__('pathlib').Path(__file__).resolve().parents[1])); warnings.simplefilter('ignore')
import numpy as np, pandas as pd, model_tahmin as mt
t=pd.read_csv(str(__import__('pathlib').Path(__file__).resolve().parents[2])+'/data/model/dogrulama_tahminleri.csv.gz'); RNG=np.random.default_rng(0)
def yil(v,c): return v.groupby('yil').apply(lambda g: mt.wmape(g.y,g[c],g.uretim_ton))
for k in (-2,-1,3,6,10,11):
    h=mt.ufuk(k); m='arama|secili+tuik' if h==1 else 'arama|secili'
    v=t[(t.kesim==k)&(t.y>0)].dropna(subset=[m]).copy(); v['a']=v.uretim_ton/v.y
    # il artigi (ulusal toplam sabit) - yalniz dogrulama yillari; bilinme: Y-h ve oncesi
    v['p']=v.groupby('yil',group_keys=False).apply(lambda g:g[m]*(g.a*g.y).sum()/(g.a*g[m]).sum())
    g=v.assign(tp=v.a*v.p).groupby(['il','yil'])[['uretim_ton','tp']].sum(); r=np.log(g.uretim_ton/g.tp).rename('r').reset_index()
    r=r.sort_values(['il','yil'])
    sonuc=[]
    for lam in (0.5,1.0):
        for tur in ('sabit','sabit+lag2'):
            def kor(Y,il):
                gec=r[(r.il==il)&(r.yil<=Y-h)]
                if len(gec)<2: return 0.0
                n=len(gec); b=gec.r.mean()*n/(n+2)  # buzulme
                if tur=='sabit+lag2':
                    l2=gec[gec.yil==Y-2].r
                    if len(l2): b+=0.2*(l2.iloc[0]-gec.r.mean())
                return lam*b
            f=v[['il','yil']].drop_duplicates(); f['c']=[kor(Y,il) for il,Y in zip(f.il,f.yil)]
            w=v.merge(f,on=['il','yil']); w['q']=w[m]*np.exp(w.c)
            # ulusal toplami koru (kalibrasyon sabit kalsin)
            w['q']=w.groupby('yil',group_keys=False).apply(lambda g:g.q*(g.a*g[m]).sum()/(g.a*g.q).sum())
            d=yil(w,'q')-yil(w,m); se=np.std([d[RNG.choice(d.index.values,len(d))].mean() for _ in range(2000)])
            sonuc.append(f"lam{lam} {tur}: {yil(w,m).mean():.4f}->{yil(w,'q').mean():.4f} fark {d.mean():+.4f}±{se:.4f} -24 {d.drop(2024).mean():+.4f} iyilesen {int((d<0).sum())}/{len(d)} havuz {mt.wmape(w.y,w[m],w.uretim_ton):.4f}->{mt.wmape(w.y,w.q,w.uretim_ton):.4f}")
    print('kesim',k,m); [print('  ',s) for s in sonuc]
