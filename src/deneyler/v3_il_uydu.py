"""İl×yıl artığı deneyi (Yontem 8c, 'İl düzeyi'). python src/deneyler/v3_il_uydu.py"""
import sys, warnings; sys.path.insert(0, str(__import__('pathlib').Path(__file__).resolve().parents[1])); warnings.simplefilter('ignore')
import numpy as np, pandas as pd, model_tahmin as mt, uydu_ozellik as uo
t=pd.read_csv(str(__import__('pathlib').Path(__file__).resolve().parents[2])+'/data/model/dogrulama_tahminleri.csv.gz'); d=mt.panel(True); il_of=d[['birim_id','il']].drop_duplicates()
def yil(v,c): return v.groupby('yil').apply(lambda g: mt.wmape(g.y,g[c],g.uretim_ton))
for k in (6,10,11):
    m='arama|secili+tuik'
    v=t[(t.kesim==k)&(t.y>0)].dropna(subset=[m]).copy(); v['a']=v.uretim_ton/v.y
    v['p']=v.groupby('yil',group_keys=False).apply(lambda g:g[m]*(g.a*g.y).sum()/(g.a*g[m]).sum())
    g=v.assign(tp=v.a*v.p).groupby(['il','yil'])[['uretim_ton','tp']].sum(); R=np.log(g.uretim_ton/g.tp).rename('r').reset_index()
    for s,c in (('L8','uydu_ilkbahar_ndmi'),('L8','uydu_ilkbahar_ndmi_an'),('S2','uydu_ilkbahar_ndmi'),('S2','uydu_ilkbahar_ndmi_an'),('S2','uydu_cicek_ndre'),('L8','uydu_cicek_ndvi')):
        U=uo.ozellikler(k,s).merge(il_of,on='birim_id')
        if c not in U or U[c].isna().all(): continue
        F=U.groupby(['il','yil'])[c].mean().rename('x').reset_index()
        F['x']=F.x-F.groupby('yil').x.transform('mean'); F['x']=F.x/F.x.std()
        D=R.merge(F,on=['il','yil'],how='right')
        cor={}
        for Y in sorted(D.yil.unique()):
            tr=D[(D.yil<Y)&D.r.notna()&D.x.notna()]
            if tr.yil.nunique()<2: continue
            r_=tr.r-tr.groupby('yil').r.transform('mean')
            b=float((tr.x*r_).sum()/((tr.x**2).sum()+len(tr)*0.5))  # ridge buzulme
            for il,x in D[D.yil==Y][['il','x']].itertuples(index=False): cor[(il,Y)]=b*x
        w=v.copy(); w['c']=[cor.get((il,Y),np.nan) for il,Y in zip(w.il,w.yil)]
        w=w[w.c.notna()]
        w['q']=w[m]*np.exp(w.c); w['q']=w.groupby('yil',group_keys=False).apply(lambda g:g.q*(g.a*g[m]).sum()/(g.a*g.q).sum())
        dd=yil(w,'q')-yil(w,m)
        print(f"kesim {k} {s} {c:24s} yillar {dd.index.min()}-{dd.index.max()} {yil(w,m).mean():.4f}->{yil(w,'q').mean():.4f} fark {dd.mean():+.4f} iyilesen {(dd<0).sum()}/{len(dd)} yillik {dd.round(3).to_dict()}")
