"""Train an experimental wrist candidate ranker. Keep the adult app separate."""
from pathlib import Path
import sys,json
base=Path(__file__).resolve().parent
sys.path[:0]=[str(base.parent),str(base.parent/'.localpy')]
import fracture,numpy as np
def read(name):
    return [json.loads(r) for r in (base/'private'/(name+'.jsonl')).read_text().splitlines()]
a,g=read('atlas'),read('wrist')
assert len(a)==120 and len(g)==365
dev=g[:160];val=g[160:230];test=g[230:]
feats=fracture.region_features
def quality(b,row):
    return max((fracture.overlap(b['rect'],t) for t in row['truth']),default=0.)
def fit(rows):
    x=[];y=[]
    for row in rows:
        for b in row['boxes']:
            x.append(feats(b));y.append(quality(b,row))
    x=np.array(x);y=np.array(y)
    mean=x.mean(0);mean[-1]=0
    sd=x.std(0);sd[-1]=1
    x=(x-mean)/sd
    coef=np.linalg.solve(x.T@x+10*np.eye(x.shape[1]),x.T@y)/sd
    coef[-1]-=mean@coef
    return coef
# Apply the same geometric correction at all locations using positive training matches.
def correction(rows):
    offsets=[]
    for row in rows:
        for b in row['boxes'][:3]:
            if quality(b,row)<.25:continue
            x,y,r,s=b['rect']
            target=max(row['truth'],key=lambda t:fracture.overlap(t,b['rect']))
            offsets.append((np.array(target)-b['rect'])/np.array([r-x,s-y]*2))
    return np.median(offsets,0)
coef=fit(a+dev);shift=correction(a+dev)
def evaluate(rows,method):
    top,rank,adjust=method
    det=[]
    for i,row in enumerate(rows):
        candidates=[]
        for b in row['boxes']:
            score=b['score']
            if not top and score<.25:continue
            if rank:score=float(feats(b)@coef)
            x,y,r,s=b['rect']
            rect=np.clip(np.array(b['rect'])+shift*np.array([r-x,s-y]*2)*adjust,0,1).tolist()
            candidates.append((score,i,rect))
        det+=sorted(candidates,reverse=True)[:top or 12]
    num=sum(len(r['truth']) for r in rows)
    def ap(level):
        hit=set();tp=[]
        for score,i,rect in sorted(det,reverse=True):
            best,j=max(((fracture.overlap(t,rect),j) for j,t in enumerate(rows[i]['truth']) if (i,j) not in hit),default=(0,-1))
            if best>=level:hit.add((i,j))
            tp.append(int(best>=level))
        p=np.cumsum(tp)/np.arange(1,len(tp)+1)
        r=np.cumsum(tp)/num
        return np.mean([p[r>=t].max(initial=0) for t in np.linspace(0,1,101)]),len(hit)
    return dict(n=len(rows),boxes=len(det),truth=num,hits=ap(.5)[1],AP50=ap(.5)[0],mAP=np.mean([ap(t/100)[0] for t in range(50,100,5)]))
options=[(top,rank,adjust) for top in (1,2,3) for rank in (0,1) for adjust in (0,1)]
chosen=max(options,key=lambda m:evaluate(val,m)['AP50'])
report=dict(train_atlas=len(a),train_graz=len(dev),validation=len(val),choice=chosen,coef=coef.tolist(),shift=shift.tolist(),original=evaluate(test,(0,0,0)),lower_only=evaluate(test,(chosen[0],0,0)),learned=evaluate(test,(chosen[0],1,1)),selected=evaluate(test,chosen))
(base/'wrist.json').write_text(json.dumps(report,indent=2))
print(report)
