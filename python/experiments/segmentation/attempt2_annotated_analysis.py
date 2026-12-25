import sys, json
from pathlib import Path
import numpy as np, pandas as pd
ROOT=Path(__file__).resolve().parents[1]; sys.path.insert(0,str(ROOT/'src'))
from segmentation.attempt2 import segment_window_attempt2, kmeans1d_2
ts=pd.read_parquet(ROOT/'data/processed/windows_timeseries.parquet')
man=pd.read_csv(ROOT/'data/processed/windows_manifest.csv').set_index('sample_id')
res=pd.read_csv(ROOT/'data/processed/attempt_2/real_segmentation_results.csv').set_index('sample_id')
segs=pd.read_csv(ROOT/'data/processed/attempt_2/real_segments.csv')

def ols_line(x,y):
    X=np.c_[x,np.ones_like(x)]; beta,*_=np.linalg.lstsq(X,y,rcond=None); pred=X@beta; sse=float(np.sum((y-pred)**2)); return beta, sse

rows=[]
for sid in ['BENIGN_006','BENIGN_021','BENIGN_040','BENIGN_051','BENIGN_057','BENIGN_080','BENIGN_082','BENIGN_097','BENIGN_098','BENIGN_020','BENIGN_007','NT_LEAK_ACCEL','NT_LEAK_SAWTOOTH','NT_BENIGN_RING','NT_BENIGN_SOFT']:
    g=ts[ts.sample_id==sid].sort_values('point_index'); t=g.t_rel_min.values; y=g.heap_mib.values
    sg=segs[segs.sample_id==sid].sort_values('segment_index')
    rows.append({'sample_id':sid,'label':man.loc[sid,'label_name'],'family':man.loc[sid,'family'],
        'n_points':len(y),'heap_start':round(float(y[0]),2),'heap_end':round(float(y[-1]),2),
        'attempt1_N':int(res.loc[sid,'attempt1_n_segments']),'attempt1_slopes':res.loc[sid,'attempt1_slopes_json'],
        'attempt2_N':int(res.loc[sid,'attempt2_n_segments']),
        'attempt2_types':';'.join(sg.segment_type.tolist()),
        'attempt2_slopes':';'.join(f'{v:.2f}' for v in sg.slope_mib_per_min.tolist()),
        'attempt2_osc_low_high':';'.join(f'{a:.1f}..{b:.1f}' if np.isfinite(a) and np.isfinite(b) else '-' for a,b in zip(sg.osc_low_mib,sg.osc_high_mib)),
        'attempt2_inlier_endpoints':';'.join(f'{a:.1f}->{b:.1f}' for a,b in zip(sg.heap_start_inlier_mib,sg.heap_end_inlier_mib)),
        'attempt2_outliers':int(sg.n_outliers.sum())})
df=pd.DataFrame(rows); out=ROOT/'reports/tables/attempt_2'; out.mkdir(parents=True,exist_ok=True); df.to_csv(out/'annotated_cases_attempt2_vs_attempt1.csv',index=False)
print(df.to_string(index=False))

# Accel one vs two
for sid in ['NT_LEAK_ACCEL','NT_LEAK_SAWTOOTH']:
    g=ts[ts.sample_id==sid].sort_values('point_index'); t=g.t_rel_min.values; y=g.heap_mib.values; n=len(y)
    _,sse1=ols_line(t,y)
    # best 2-seg split OLS
    best=None
    for k in range(3,n-3+1):
        _,s1=ols_line(t[:k],y[:k]); _,s2=ols_line(t[k:],y[k:]); tot=s1+s2
        if best is None or tot<best[0]: best=(tot,k,s1,s2)
    sse2,k,s1,s2=best
    bic1=n*np.log(sse1/n)+2*np.log(n); bic2=n*np.log(sse2/n)+4*np.log(n)
    # 2 segments robust from attempt2
    sg=segs[segs.sample_id==sid].sort_values('segment_index')
    print('\n',sid,'one-line SSE',round(sse1,2),'RMSE',round(np.sqrt(sse1/n),2),'BIC',round(bic1,2),'| best 2-seg split',k,'SSE',round(sse2,2),'RMSE',round(np.sqrt(sse2/n),2),'BIC',round(bic2,2),'| new slopes',sg.slope_mib_per_min.round(2).tolist())
# BENIGN_006 1 vs 4 segments (attempt1 no-floor segmentation from phase2 original?)
g=ts[ts.sample_id=='BENIGN_006'].sort_values('point_index'); t=g.t_rel_min.values; y=g.heap_mib.values; n=len(y)
_,sse1=ols_line(t,y); bic1=n*np.log(sse1/n)+2*np.log(n)
# old no-floor 4 segments bounds [4,7,10]
bnds=[0,4,7,10,n]; sse4=0
for a,b in zip(bnds[:-1],bnds[1:]): _,s=ols_line(t[a:b],y[a:b]); sse4+=s
bic4=n*np.log(sse4/n)+8*np.log(n)
print('\nBENIGN_006: level mean',round(y.mean(),3),'range',round(y.max()-y.min(),3),'1seg SSE',round(sse1,5),'RMSE',round(np.sqrt(sse1/n),4),'BIC',round(bic1,2),'| 4seg SSE',round(sse4,5),'RMSE',round(np.sqrt(sse4/n),4),'BIC',round(bic4,2))
# BENIGN_098: one line vs best 2-seg OLS vs oscillation plateau center residual; halves centers
g=ts[ts.sample_id=='BENIGN_098'].sort_values('point_index'); t=g.t_rel_min.values; y=g.heap_mib.values; n=len(y)
_,sse1=ols_line(t,y)
best=None
for k in range(3,n-3+1):
    _,s1=ols_line(t[:k],y[:k]); _,s2=ols_line(t[k:],y[k:]); tot=s1+s2
    if best is None or tot<best[0]: best=(tot,k)
sse2,k=best; c,lab=kmeans1d_2(y); center=(c[0]+c[1])/2
sse_osc=float(np.sum((y-center)**2))
print('BENIGN_098: 1line RMSE',round(np.sqrt(sse1/n),1),'best2split',k,'RMSE',round(np.sqrt(sse2/n),1),'gain%',round(100*(1-sse2/sse1),1),'| oscillation plateau center',round(center,1),'RMSE',round(np.sqrt(sse_osc/n),1),'| centers',np.round(c,1),'frac',round(np.mean(lab),2))
for part,(a,b) in [('first_half',(0,n//2)),('second_half',(n//2,n))]:
    cc,ll=kmeans1d_2(y[a:b]); print('  ',part,'centers',np.round(cc,1),'center',round((cc[0]+cc[1])/2,1))
# BENIGN_040/021/057 data numbers
for sid in ['BENIGN_040','BENIGN_021','BENIGN_057']:
    g=ts[ts.sample_id==sid].sort_values('point_index'); y=g.heap_mib.values; c,lab=kmeans1d_2(y)
    print(sid,'2means centers',np.round(c,1),'mid',round((c[0]+c[1])/2,1),'frac_high',round(np.mean(lab),2),'transitions',int(np.sum(lab[1:]!=lab[:-1])))
