"""Shortlist for opening a driving school: validated growth forecast (rank_units.json, markets with 10+ establishments) + three checks.
1. Stable: worst rank across the 5 forecast variants <= 40.
2. Demand per competitor: first-attempt car-test candidates of the median approved school above the median of the 132 ranked markets (official register).
3. Beatable incumbents: candidate-weighted first-attempt pass rate of the town's schools below the median of the 132 markets. Pass rates are shown
   to customers on the official map, so a better school can take share. Checks 2-3 are business judgements, not model results.
Order: checks passed, then forecast rank."""
import pandas as pd, json, os
R=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
U=pd.read_json(f'{R}/data/derived/driving/rank_units.json',dtype={'com':str})
A=U.copy(); MC,MP=A.cps.median(),A.pass1.median()
U=U[U['rank']<=30].copy()
U['c_stable']=U.worst<=40; U['c_demand']=U.cps>=MC; U['c_weak']=U.pass1<MP
U['checks']=U[['c_stable','c_demand','c_weak']].sum(axis=1)
def watch(r):
    w=[]
    if r.wmed<19000: w.append('low incomes: price-sensitive, many learners rely on public funding')
    if r.g2326<0: w.append(f'establishments fell {abs(r.g2326):.0f}% in 2023–26')
    if r.reg>r.reg_exp*1.25: w.append('more approved schools than the model expects')
    return '; '.join(w)
U['watch']=U.apply(watch,axis=1)
U=U.sort_values(['checks','rank'],ascending=[False,True]).reset_index(drop=True); U['final']=U.index+1
U['tier']=U.checks.map({3:'Recommended',2:'Conditional',1:'Downgraded',0:'Downgraded'})
pd.set_option('display.width',250)
print(U[['final','tier','name','rank','worst','cps','pass1','reg','reg_exp','wmed','g2326','watch']].round(2).to_string(index=False))
json.dump({'median_cps':round(MC,1),'median_pass':round(MP,3)},open(f'{R}/data/derived/driving/shortlist_meta.json','w'))
U.to_json(f'{R}/data/derived/driving/shortlist.json',orient='records',force_ascii=False)
