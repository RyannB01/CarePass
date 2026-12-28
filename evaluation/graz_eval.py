"""Offline domain shift test only. Never register these images with CarePass."""
from chest_eval import *
import fracture,io
from PIL import Image
private=base/'private'
db=duckdb.connect(config={'threads':2})
files=str(private/'*.parquet')
assert hashlib.sha256((private/'labels.csv').read_bytes()).hexdigest()=='569a30b568fd3a462846e95b22e6db19d00bfb2b2a7fecee4dc3801713ff4aea'
ref={r['stem']:r['boxes'] for r in csv.DictReader(open(private/'labels.csv'))}
groups={}
for name,label in db.execute("select image.path,label from read_parquet(?)",[files]).fetchall():
    assert bool(ref[name[:-4]])==('3' in label.split())
    groups.setdefault(name.split('_')[0],[]).append(name)
wanted=[min(g,key=lambda s:hashlib.sha256(s.encode()).digest()) for g in groups.values()]
def corners(box):
    x,y,w,h=map(float,box.split())
    return [x-w/2,y-h/2,x+w/2,y+h/2]
results=[];targets=[];preds=[];seen=set()
for name,raw in db.execute("select image.path,image.bytes from read_parquet(?) where image.path in (select unnest(?)) order by image.path",[files,wanted]).fetchall():
    digest=hashlib.sha256(raw).digest()
    assert digest not in seen
    seen.add(digest)
    truth=[corners(r) for r in ref[name[:-4]].split(';') if r]
    with Image.open(io.BytesIO(raw)) as im:
        assert im.mode=='I;16'
        eight=Image.fromarray((np.array(im)//257).astype('uint8'))
        buf=io.BytesIO()
        eight.save(buf,format='PNG',compress_level=1)
    try:out=fracture.analyze(buf.getvalue())
    except ValueError as e:
        print(str(e));continue
    targets.append(truth)
    preds.extend((p['score'],len(results),p['rect']) for p in out['boxes'])
    results.append((bool(truth),out['score'],out['above'],out['review']))
    if len(results)%20==0:print(len(results),flush=True)
def ap(threshold):
    matched=set();tp=[]
    for score,i,rect in sorted(preds,reverse=True):
        overlaps=[(fracture.overlap(rect,r),j) for j,r in enumerate(targets[i]) if (i,j) not in matched]
        iou,j=max(overlaps,default=(0,-1))
        if iou>=threshold:matched.add((i,j))
        tp.append(int(iou>=threshold))
    precision=np.cumsum(tp)/np.arange(1,len(tp)+1)
    recall=np.cumsum(tp)/sum(map(len,targets))
    return float(np.mean([precision[recall>=t].max(initial=0.) for t in np.linspace(0,1,101)])),len(matched)
y,s,p,r=map(np.array,zip(*results))
rng=np.random.default_rng(994)
ci=np.percentile([auc(y[i],s[i]) for i in rng.integers(len(y),size=(2000,len(y)))],[2.5,97.5])
stats=dict(selected=len(wanted),evaluated=len(y),positives=int(y.sum()),auroc=auc(y,s),ci=ci.tolist(),tp=int(p[y].sum()),tn=int((~p[~y]).sum()),fp=int(p[~y].sum()),fn=int((~p[y]).sum()),sensitivity=p[y].mean(),specificity=(~p[~y]).mean(),accuracy=(p==y).mean(),retained=int((~r).sum()),retained_accuracy=(p[~r]==y[~r]).mean() if (~r).any() else None,boxes=len(preds),annotations=sum(map(len,targets)),matched50=ap(.5)[1],ap50=ap(.5)[0],map50_95=np.mean([ap(i/100)[0] for i in range(50,100,5)]))
print(stats)
(base/'graz.json').write_text(json.dumps(stats,indent=2))
