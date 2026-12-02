import pandas as pd, numpy as np
from scipy.spatial import cKDTree
c=pd.read_pickle('base.pkl'); c=c[c.x.notna()].reset_index(drop=True)
P=c[['x','y']].values; T=cKDTree(P); pop=c['pop'].values; bpe=c.bpe.values; ret=c.retail.values
rings=[0,2,5,10,20,40]
nb=T.query_ball_point(P,r=40)
d_all=[np.hypot(*(P[j]-P[i]).T) for i,j in enumerate(map(np.array,nb))]
for a,b in zip(rings[:-1],rings[1:]):
    c[f'popr_{a}_{b}']=[pop[np.array(j)][(d>a)&(d<=b)&(np.array(j)!=i)].sum() for i,(j,d) in enumerate(zip(nb,d_all))]
    c[f'salr_{a}_{b}']=[bpe[np.array(j)][(d>a)&(d<=b)&(np.array(j)!=i)].sum() for i,(j,d) in enumerate(zip(nb,d_all))]
c['ret10']=[ret[np.array(j)][d<=10].sum() for j,d in zip(nb,d_all)]
c['pop10']=[pop[np.array(j)][d<=10].sum() for j,d in zip(nb,d_all)]
# nearest other commune with a salon; nearest commune >=10k
for name,mask in [('d_salon',bpe>0),('d_pole10k',pop>=10000),('d_pole50k',pop>=50000)]:
    tt=cKDTree(P[mask]); idx=np.where(mask)[0]
    dd,ii=tt.query(P,k=2); first_self=idx[ii[:,0]]==np.arange(len(c))
    c[name]=np.where(first_self,dd[:,1],dd[:,0])
# is the commune the biggest within 10 km?
c['is_top10']=[int(pop[i]>=pop[np.array(j)][d<=10].max()) for i,(j,d) in enumerate(zip(nb,d_all))]
c.to_pickle('feats.pkl'); print(c.filter(like='popr').describe().T[['mean','50%']]); print(c[['d_salon','d_pole10k','d_pole50k']].describe().T)
# population-weighted distance from a commune without salon to nearest salon commune
z=c[c.bpe==0]; print('pop in communes without salon',z['pop'].sum(),'share',z['pop'].sum()/c['pop'].sum()); print('pop-weighted median km',np.average(z.d_salon,weights=z['pop']), z.d_salon.quantile([.5,.9]).to_dict())
