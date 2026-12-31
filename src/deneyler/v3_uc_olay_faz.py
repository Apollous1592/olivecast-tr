"""v3_uc_olay.py devami: uc olay x faz iliskisinin yil etkisi cikarilarak, yil ve il bazinda isaret tutarliligiyla sinanmasi. python src/deneyler/v3_uc_olay_faz.py (once v3_uc_olay.py)"""
import sys,warnings;warnings.simplefilter('ignore');sys.path.insert(0,str(__import__('pathlib').Path(__file__).resolve().parents[1]));sys.path.insert(0,str(__import__('pathlib').Path(__file__).resolve().parent))
import numpy as np,pandas as pd
from scipy.stats import spearmanr
import v3_uc_olay as u, model_tahmin as mt
t=pd.read_csv('data/model/dogrulama_tahminleri.csv.gz');M=u.M
v=t[(t.kesim==11)&t.y.notna()&t[M].notna()&t.ort3.notna()].copy();d=mt.panel(True)
v=v.merge(d[['birim_id','yil','agac_veren']],on=['birim_id','yil']).merge(d[['birim_id','yil','y']].assign(yil=d.yil+1).rename(columns={'y':'y_t1'}),on=['birim_id','yil'])
v['artik']=np.log((v.y+.5)/(v[M]+.5));v['var']=v.y_t1<v.ort3
b=v.groupby('birim_id').agac_veren.mean();v=v[v.birim_id.isin(b[b>=b.median()].index)]
G=pd.read_csv('data/model/v2/uc_olay_gosterge.csv');G=G[(G.yil>=2004)&(G.yil<=2025)]
for c in ['nasa_kis_don5','nasa_kis_don7','nasa_kis_soguk','era5_kis_don5','era5_kis_soguk','nasa_yaz_et0','era5_yaz_38']:
    G[c+'_an']=G[c]-G.groupby('birim_id')[c].transform('mean')
v=v.merge(G,on=['birim_id','yil'])
for c in ['nasa_kis_don5','nasa_kis_don7','nasa_kis_soguk','era5_kis_don5','era5_kis_soguk','nasa_yaz_et0','era5_yaz_38']:
    a=c+'_an';out=[]
    for f,ad in ((True,'var'),(False,'yok')):
        w=v[v['var']==f].copy()
        # yil etkisi cikarilmis
        for z in (a,'artik'): w[z+'_y']=w[z]-w.groupby('yil')[z].transform('mean')
        r=spearmanr(w[a+'_y'],w['artik_y'])
        # yil bazinda isaret
        ry=w.groupby('yil').apply(lambda g: spearmanr(g[a],g.artik)[0] if g[a].nunique()>1 and len(g)>=8 else np.nan).dropna()
        # il bazinda (iller arasi bagimsizlik)
        ri=w.groupby('il').apply(lambda g: spearmanr(g[a],g.artik)[0] if g[a].nunique()>1 and len(g)>=8 else np.nan).dropna()
        out.append(f"{ad}: yil-ici rho {r[0]:+.3f} (p {r[1]:.3f}); yillarda isaret -:{(ry<0).sum()}/{len(ry)}; illerde -:{(ri<0).sum()}/{len(ri)}")
    print(c,' | '.join(out))
# mevcut ozellikle karsilastirma: kis_don (Tmin<0 gun, NASA aylik) - modelin zaten gordugu
import ozellik_uret as oz
A=oz.aylik_tablo()
A=A[A.birim_id.isin(v.birim_id.unique())]
k=A[(A.ay>=11)|(A.ay<=2)].copy(); k['Y']=k.yil+(k.ay>=11)
K=k.groupby(['birim_id','Y']).don_gunu.sum().rename('kis_don0').reset_index().rename(columns={'Y':'yil'})
K['kis_don0_an']=K.kis_don0-K.groupby('birim_id').kis_don0.transform('mean')
w=v.merge(K,on=['birim_id','yil'])
for f,ad in ((True,'var'),(False,'yok')):
    x=w[w['var']==f].copy()
    for z in ('kis_don0_an','nasa_kis_don7_an','artik'): x[z+'_y']=x[z]-x.groupby('yil')[z].transform('mean')
    print(ad,'mevcut kis_don(<0) yil-ici rho',round(spearmanr(x.kis_don0_an_y,x.artik_y)[0],3),' don7 ile korelasyon',round(spearmanr(x.kis_don0_an_y,x.nasa_kis_don7_an_y)[0],2))
print('don7>0 olan birim-yil payi',round((w.nasa_kis_don7>0).mean(),2),'; illere gore', w[w.nasa_kis_don7>0].il.value_counts().head(6).to_dict())
