"""NIH adaptation. No reads of the test features or test results."""
from chest_eval import *
a,b=[np.load(base/(s+'_private.npz')) for s in ['train','validation']]
assert not set(a['ids'])&set(b['ids'])
x,z=[torch.tensor(d['x'],dtype=torch.float64) for d in (a,b)]
y=torch.tensor(a['y'][:,:2],dtype=x.dtype)
v=b['y'][:,:2]
def cutoff(t,s):
    return float(max(np.unique(s),key=lambda c: (s[t]>=c).mean()-(s[~t]>=c).mean()))
best=[-1,-1]
config=[None,None]
weights=np.zeros((2,x.size(1)+1))
def consider(w,desc):
    scores=(z@w[:-1]+w[-1]).numpy()
    for j in range(2):
        value=auc(v[:,j],scores[:,j])
        if value>best[j]:
            best[j]=value
            weights[j]=w[:,j].numpy()
            config[j]=dict(label=list(chest.LABELS.values())[j],dev_auc=value,baseline_auc=auc(v[:,j],z[:,j].numpy()),baseline_cut=cutoff(v[:,j],z[:,j].numpy()),cut=cutoff(v[:,j],scores[:,j]),**desc)
orig=torch.eye(2,x.size(1)+1,dtype=x.dtype).T
consider(orig,dict(method='baseline'))
for start,end in [(5,1029),(1029,5125),(5,5125)]:
    u=x[:,start:end]
    sd=u.std(0).clamp_min(.01)
    h=(u-u.mean(0))/sd
    k=h@h.T/h.size(1)
    for alpha in (.05,.5,2,10,50):
        coef=h.T@torch.linalg.solve(k+alpha*torch.eye(len(k)),y-y.mean(0))/h.size(1)/sd[:,None]
        w=torch.zeros_like(orig)
        w[start:end]=coef*x[:,:2].std(0)/(u@coef).std(0)
        w[-1]=x[:,:2].mean(0)-u.mean(0)@w[start:end]
        for mix in (.25,.5,.75,1):
            consider(mix*w+(1-mix)*orig,dict(method='ridge',columns=[start,end],alpha=alpha,mix=mix))
np.savez_compressed(base.parent/'chest_heads.npz',weights=weights.astype('float32'))
summary=dict(train=len(x),validation=len(z),train_positive=a['y'][:,:2].sum(0).tolist(),dev_positive=v.sum(0).tolist(),heads=config)
(base/'fit.json').write_text(json.dumps(summary,indent=2))
print(summary)
a.close();b.close()
