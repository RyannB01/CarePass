from chest_eval import *
from iu_data import cohort,folder
torch.set_num_threads(1)
torch.set_flush_denormal(True)
w=np.load(base.parent/'chest_heads.npz')['weights']
def cached(split):
    with np.load(base/(split+'_private.npz')) as d:
        return (d['x']@w[0,:-1]+w[0,-1]),d['y'][:,0]
val,truth=cached("validation")
# Highest cutoff meeting >=85% sensitivity, ties included.
new=float(np.sort(val[truth])[::-1][int(np.ceil(.85*truth.sum()))-1])
old=json.loads((base/'fit.json').read_text())['heads'][0]['cut']
def rates(s,y):
    def perf(c):
        pred=s>=c
        return dict(sensitivity=pred[y].mean(),specificity=(~pred[~y]).mean(),tp=int(pred[y].sum()),fp=int(pred[~y].sum()))
    return dict(auc=auc(y,s),positives=int(y.sum()),total=len(y),standard=perf(old),sensitive=perf(new))
summary=dict(previous=old,cut=new,score=float(torch.tensor(new).sigmoid()),validation=rates(val,truth),nih=rates(*cached('test')))
(base/'sensitivity.json').write_text(json.dumps(summary,indent=2))
print(summary,flush=True)
net=chest.model().to(memory_format=torch.channels_last)
tags=['pulmonary atelectasis','cardiomegaly','consolidation','pulmonary edema','pleural effusion']
labels=[];scores=[];images=[];seen=set()
cohort_last=cohort()[-1][0]
for n,terms in cohort():
    raw=(folder/n).read_bytes()
    digest=hashlib.sha256(raw).digest()
    if digest in seen:continue
    seen.add(digest)
    labels.append([k in terms for k in tags])
    images.append(np.array(chest.prepare(raw)[0]))
    if len(images)==4 or n==cohort_last:
        with torch.inference_mode():
            x=torch.tensor(np.stack(images),dtype=torch.float32).unsqueeze(1)
            f=net.features((x/255*2-1)*1024).relu()
            original=net.classifier(f.mean((2,3)))[:,list(chest.LABELS)]
            scores.extend(torch.stack([original,chest.adapted_logits(net,f)],1).numpy())
        images=[]
        if len(scores)%100==0:print(len(scores),flush=True)
assert len(scores)==len(labels)
s=np.array(scores);y=np.array(labels)
stats={}
rng=np.random.default_rng(442)
for j,k in enumerate(tags):
    t=y[:,j];a=s[:,0,j];b=s[:,1,j]
    item=stats[k]=dict(positive=int(t.sum()))
    if not t.any():continue
    boot=[]
    for idx in rng.integers(len(t),size=(1000,len(t))):
        if not t[idx].any():continue
        v=auc(t[idx],b[idx])
        boot.append((v,v-auc(t[idx],a[idx])))
    item.update(before=auc(t,a),after=auc(t,b),interval=np.percentile(boot,[2.5,97.5],axis=0).T.tolist())
report=dict(reports=len(y),metrics=stats,atelectasis=rates(s[:,1,0],y[:,0]))
(base/'indiana.json').write_text(json.dumps(report,indent=2))
print(report)
