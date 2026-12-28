"""Cache frozen features privately. Keep the evaluation patients separate from development."""
from chest_eval import *
torch.set_num_threads(1);torch.set_flush_denormal(True)
def key(value):
    return hashlib.sha256(("CarePass-v1-"+value).encode()).hexdigest()
def patient_records(files,meta,db):
    pool={}
    for path in files:
        for name, in db.execute("select filename from read_parquet(?)",[str(path)]).fetchall():
            r=meta[name]
            if not(18<=int(r["Patient Age"])<=100 and r['View Position'] in ('AP','PA')):continue
            pool.setdefault(r["Patient ID"],[]).append(name)
    return pool
def run_feature(split):
    with (base/"Data_Entry_2017_v2020.csv.gz").open("rb") as f:assert hashlib.file_digest(f,"sha256").hexdigest()=="9d4de640ee4f760215d8be98376b20387ca52f9c6b4d1b727cb588fb82f40b80"
    with gzip.open(base/"Data_Entry_2017_v2020.csv.gz","rt") as f:meta={r["Image Index"]:r for r in csv.DictReader(f)}
    db=duckdb.connect(config={'threads':2})
    def paths(name,count):
        return [base/f"{name}-{i:05}-of-00012.parquet" for i in range(count)]
    blocked=set()
    for part,count in [('test',12),('validation',5),('train',3)]:
        files=paths(part,count)
        people=patient_records(files,meta,db)
        if split==part:break
        blocked.update(people)
    def truth(name):
        findings=meta[name]["Finding Labels"].split('|')
        return [("Effusion" if label=="Pleural effusion" else label) in findings for label in chest.LABELS.values()]
    choices={}
    for patient,names in people.items():
        if patient in blocked:continue
        if split=='test':name=min(names)
        else:name=min(names,key=lambda k:(-sum(truth(k)[:2]),key(k)))
        choices[patient]=name
    if split=='test':selected=sorted(choices,key=key)[:2000]
    else:
        pos=[pid for pid,k in choices.items() if any(truth(k)[:2])]
        neg=[pid for pid,k in choices.items() if not any(truth(k)[:2])]
        selected=sorted(pos,key=key)[:(1400 if split=='train' else 300)]+sorted(neg,key=key)[:(1400 if split=='train' else 500)]
    wanted={choices[x] for x in selected}
    assert len(wanted)==len(selected)
    print(split,len(people),len(blocked.intersection(people)),len(selected),flush=True)
    net=chest.model().to(memory_format=torch.channels_last)
    batches=[];batch=[];ids=[];labels=[];start=time.time()
    def score():
        x=torch.tensor(np.stack(batch),dtype=torch.float32).unsqueeze(1)
        with torch.inference_mode():
            features=net.features((x/255*2-1)*1024).relu()
            mean=features.mean((2,3))
            logits=net.classifier(mean)[:,list(chest.LABELS)]
            values=torch.cat([logits,mean,torch.nn.functional.adaptive_avg_pool2d(features,2).flatten(1)],1)
            assert torch.isfinite(values).all()
            batches.append(values.numpy())
        batch.clear()
        if batches:(base/(split+'.progress')).write_text(str((len(ids),round(time.time()-start,1))))
    for path in files:
        subset=db.execute("select filename,image.bytes from read_parquet(?) where filename in (select unnest(?))",[str(path),list(wanted)]).fetchall()
        for name,raw in subset:
            small=chest.prepare(raw)[0]
            labels.append(truth(name));ids.append(key(meta[name]["Patient ID"]))
            batch.append(np.array(small))
            if len(batch)==4:score()
    if batch:score()
    assert len(set(ids))==len(selected)
    tmp=base/(split+'_tmp_private.npz')
    np.savez(tmp,x=np.concatenate(batches),y=labels,ids=ids)
    tmp.replace(base/(split+'_private.npz'))
    print('completed',split,len(ids))
if __name__=='__main__':
    split=sys.argv[1]
    if split not in ('train','test','validation'):raise ValueError(split)
    cache=base/(split+'_private.npz')
    if split=='test' and (base/'test.progress').exists() and not cache.exists():
        # A second invocation may race the first while it writes private features.
        while not cache.exists() and time.time()-(base/'test.progress').stat().st_mtime<30:
            time.sleep(2)
    if not cache.exists():run_feature(split)
