"""Frozen external validation. Run from the project root after download.py."""
import sys,gzip,csv,json,hashlib,time
from pathlib import Path
base=Path(__file__).resolve().parent
sys.path[:0]=[str(base.parent),str(base/'deps')]
import labs,chest,duckdb,numpy as np,torch
torch.set_num_threads(4)
def auc(y,s):
    # Average ranks give ties half credit.
    order=np.argsort(s)
    ordered=s[order]
    cut=np.r_[0,np.flatnonzero(np.diff(ordered))+1,len(s)]
    ranks=np.repeat((cut[:-1]+cut[1:]+1)/2,np.diff(cut))
    m=y.sum()
    return (ranks[y[order]].sum()-m*(m+1)/2)/(m*(len(s)-m))
def report(rows,metadata):
    rng=np.random.default_rng(26122026)
    metrics={}
    for j,label in enumerate(chest.LABELS.values()):
        y=np.array([r[0][j] for r in rows],dtype=bool)
        s=np.array([r[1][j] for r in rows])
        boot=[]
        for _ in range(1000):
            ids=rng.integers(0,len(rows),len(rows))
            if 0<y[ids].sum()<len(rows):boot.append(auc(y[ids],s[ids]))
        metrics[label]=dict(positive=int(y.sum()),negative=int((~y).sum()),auc=float(auc(y,s)),interval=np.percentile(boot,[2.5,97.5]).tolist())
    data=dict(metadata,scored=len(rows),metrics=metrics,macro=float(np.mean([m["auc"] for m in metrics.values()])),checkpoint=chest.SHA)
    print(json.dumps(data,indent=1))
    (base/'chest-results.json').write_text(json.dumps(data,indent=2))
def run():
    assert hashlib.sha256((base/"Data_Entry_2017_v2020.csv.gz").read_bytes()).hexdigest()=="9d4de640ee4f760215d8be98376b20387ca52f9c6b4d1b727cb588fb82f40b80"
    with gzip.open(base/'Data_Entry_2017_v2020.csv.gz','rt') as f:meta={r["Image Index"]:r for r in csv.DictReader(f)}
    db=duckdb.connect(config={'threads':2})
    files=sorted(base.glob("test-*.parquet"))
    assert len(files)==12
    seen=set();people={};eligible=0
    for file in files:
        for name,labels in db.execute("select filename, labels from read_parquet(?)",[str(file)]).fetchall():
            r=meta[name]
            assert name not in seen
            seen.add(name)
            if not (18<=int(r["Patient Age"])<=100 and r["View Position"] in ("PA","AP")):continue
            eligible+=1
            patient=r["Patient ID"]
            if patient not in people or name<people[patient]:people[patient]=name
    assert len(seen)==25596
    patients=sorted(people,key=lambda x: hashlib.sha256(("CarePass-v1-"+x).encode()).digest())[:2000]
    wanted={people[pid] for pid in patients}
    info=dict(split=len(seen),eligible=eligible,patients=len(people),selected=len(wanted),excluded=0)
    print(info,flush=True)
    net=chest.model().to(memory_format=torch.channels_last)
    rows=[];batch=[];labels=[];start=time.time()
    def score():
        x=torch.tensor(np.stack(batch),dtype=torch.float32).unsqueeze(1)
        with torch.inference_mode():
            features=net.features((x/255*2-1)*1024).relu()
            preds=net.classifier(features.mean((2,3)))[:,list(chest.LABELS)].sigmoid().numpy()
        assert np.isfinite(preds).all()
        rows.extend(zip(labels,preds.tolist()))
        batch.clear();labels.clear()
    for path in files:
        subset=db.execute("select filename,image.bytes from read_parquet(?) where filename in (select unnest(?))",[str(path),list(wanted)]).fetchall()
        for name,raw in subset:
            try:small=chest.prepare(raw)[0]
            except ValueError:
                info['excluded']+=1
                continue
            findings=meta[name]["Finding Labels"].split('|')
            labels.append([("Effusion" if label=="Pleural effusion" else label) in findings for label in chest.LABELS.values()])
            batch.append(np.array(small))
            if len(batch)==16:score()
        print(path.name,len(rows),round(time.time()-start,1),flush=True)
    if batch:score()
    assert len(rows)+info["excluded"]==len(wanted)
    report(rows,info)
if __name__=="__main__":run()
