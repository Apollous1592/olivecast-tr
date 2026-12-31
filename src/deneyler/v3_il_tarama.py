"""İl×yıl artığı deneyi (Yontem 8c, 'İl düzeyi'). python src/deneyler/v3_il_tarama.py"""
import sys, warnings; sys.path.insert(0, str(__import__('pathlib').Path(__file__).resolve().parents[1])); warnings.simplefilter('ignore')
import numpy as np, pandas as pd
from scipy.stats import spearmanr
import model_tahmin as mt, uydu_ozellik as uo
t=pd.read_csv(str(__import__('pathlib').Path(__file__).resolve().parents[2])+'/data/model/dogrulama_tahminleri.csv.gz')
d=mt.panel(True)
def il_artik(k,m='arama|secili'):
    v=t[(t.kesim==k)&(t.y>0)].dropna(subset=[m]).copy(); v['a']=v.uretim_ton/v.y
    v['p']=v.groupby('yil',group_keys=False).apply(lambda g:g[m]*(g.a*g.y).sum()/(g.a*g[m]).sum())
    g=v.assign(tp=v.a*v.p).groupby(['il','yil'])[['uretim_ton','tp']].sum()
    return np.log(g.uretim_ton/g.tp).rename('r').reset_index()
# il verimi serisi
v=d[d.il17].dropna(subset=['uretim_ton','agac_veren'])
ilv=v.groupby(['il','yil'])[['uretim_ton','agac_veren']].sum(); ilv=np.log(ilv.uretim_ton*1000/ilv.agac_veren).rename('ly').reset_index()
def ritim(h):
    x=ilv.copy(); g=x.groupby('il').ly
    o=pd.DataFrame({'il':x.il,'yil':x.yil+h})
    o['il_l1']=x.ly.values; o['il_l2']=g.shift(1).values; o['il_l3']=g.shift(2).values
    o['il_faz']=o.il_l1-o.il_l2
    dl=g.diff(); o['il_genlik']=dl.groupby(x.il).transform(lambda s:s.abs().expanding(3).mean()).values
    o['il_l1_eksi_ort3']=o.il_l1-(o.il_l1+o.il_l2+o.il_l3)/3
    # ulusal benzeri: il fazinin il_ort'a gore
    return o
def tara(R,F,adlar,baslik):
    D=R.merge(F,on=['il','yil'],how='inner')
    D['r_']=D.r-D.groupby('yil').r.transform('mean')
    out=[]
    for c in adlar:
        x=D.dropna(subset=[c])
        if len(x)<30: continue
        xc=x[c]-x.groupby('yil')[c].transform('mean')
        rho,p=spearmanr(xc,x.r_); out.append((c,round(rho,3),round(p,3),len(x)))
    out.sort(key=lambda z:-abs(z[1]))
    print(baslik); [print('  ',*o) for o in out[:12]]
for k in (-1,6,11):
    R=il_artik(k); h=mt.ufuk(k)
    tara(R,ritim(h),['il_l1','il_l2','il_l3','il_faz','il_genlik','il_l1_eksi_ort3'],f'kesim {k} ritim')
    # artığın kendi gecikmeleri (sızıntısız: h yıl önce bilinen)
    a=R.copy(); a['yil']+=h; a=a.rename(columns={'r':'r_lag'}); a2=R.copy(); a2['yil']+=h+1; a2=a2.rename(columns={'r':'r_lag2'})
    tara(R,a.merge(a2,on=['il','yil'],how='outer'),['r_lag','r_lag2'],f'kesim {k} artik gecikmesi')
# uydu: kesim 11 (tüm dönemler), il ortalaması
R=il_artik(11); il_of=d[['birim_id','il']].drop_duplicates()
for s in ('L8','S2'):
    U=uo.ozellikler(11,s).merge(il_of,on='birim_id')
    cs=uo.ozellik_adlari(U); F=U.groupby(['il','yil'])[cs].mean().reset_index()
    tara(R,F,cs,f'uydu {s} (kesim 11)')
print('--- iki yonlu (il ve yil) arindirma ---')
R=il_artik(11)
print('il sabit sapma payi: var(il ort)/var(r_)', end=' ')
R['r_']=R.r-R.groupby('yil').r.transform('mean'); print(round(R.groupby('il').r_.mean().var()/R.r_.var(),2))
print(R.groupby('il').r_.mean().round(2).sort_values().to_string())
for s in ('L8','S2'):
    U=uo.ozellikler(11,s).merge(il_of,on='birim_id'); cs=uo.ozellik_adlari(U)
    F=U.groupby(['il','yil'])[cs].mean().reset_index(); D=R.merge(F,on=['il','yil'])
    for c in ['uydu_ilkbahar_ndmi','uydu_ilkbahar_ndvi','uydu_sonb_ndmi','uydu_ilkbahar_ndre','uydu_cicek_ndre','uydu_ilkbahar_ndmi_an']:
        if c not in D: continue
        x=D.dropna(subset=[c]).copy()
        for z in (c,'r'):
            x[z+'2']=x[z]-x.groupby('yil')[z].transform('mean'); x[z+'2']-=x.groupby('il')[z+'2'].transform('mean')
        il_ort=x.groupby('il')[[c,'r']].mean(); 
        print(s,c,'il-ici',round(spearmanr(x[c+'2'],x['r2'])[0],3),'iller arasi (ortalamalar)',round(spearmanr(il_ort[c],il_ort.r)[0],3),len(il_ort))
