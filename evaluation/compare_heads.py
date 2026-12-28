from chest_eval import *
ds=[np.load(base/(part+'_private.npz')) for part in ['train','validation','test']]
assert sum(len(d['ids']) for d in ds)==len(set(np.concatenate([d['ids'] for d in ds])))
x,y=ds[-1]['x'],ds[-1]['y']
w=np.load(base.parent/'chest_heads.npz')['weights']
pred=x[:,:5].copy()
pred[:,:2]=x@w[:,:-1].T+w[:,-1]
fit=json.loads((base/'fit.json').read_text())
ref=json.loads((base/'chest-results.json').read_text())
def performance(y,s,c):
    t=s>=c
    return dict(accuracy=float((t==y).mean()),sensitivity=float(t[y].mean()),specificity=float((~t[~y]).mean()),balanced=float((t[y].mean()+(~t[~y]).mean())/2))
results={}
for j,label in enumerate(chest.LABELS.values()):
    t=y[:,j];old=x[:,j];new=pred[:,j]
    a,b=auc(t,old),auc(t,new)
    assert abs(a-ref['metrics'][label]['auc'])<.00001
    m=results[label]=dict(before=a,after=b,positive=int(t.sum()))
    if j>=2: continue
    cfg=fit['heads'][j]
    m.update(original=performance(t,old,cfg['baseline_cut']),adapted=performance(t,new,cfg['cut']))
    rng=np.random.default_rng(121)
    boot=[]
    for _ in range(2000):
        i=rng.integers(len(t),size=len(t))
        score=auc(t[i],new[i])
        boot.append([score,score-auc(t[i],old[i])])
    m['ci'],m['delta_ci']=np.percentile(boot,[2.5,97.5],axis=0).T.tolist()
report=dict(test=len(y),overlap=0,macro=np.mean([m['after'] for m in results.values()]),metrics=results)
print(report)
(base/'adapted.json').write_text(json.dumps(report,indent=2))
for d in ds:d.close()
