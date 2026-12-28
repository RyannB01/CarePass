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

import urllib.request
atlas=private/'atlas.pq'
if not atlas.exists():urllib.request.urlretrieve("https://huggingface.co/datasets/magnooj/fracatlas-vlm-512/resolve/0a24c790c0ac5d059ed91c5adbd72825c1833bf5/data/train-00000-of-00001.parquet",atlas)
assert hashlib.sha256(atlas.read_bytes()).hexdigest()=='c069714c744df0e3578c4d9fdb4259b3faff0d4be6c44d3e0d69879fdeb17139'
det=fracture.sessions()[1]
def propose(im,truth):
    x,geo=fracture.preprocess(im,True)
    out=det.run(None,{det.get_inputs()[0].name:x})[0]
    return dict(truth=truth,boxes=fracture.boxes(out,geo,floor=.001,limit_count=12))
def cache(name,items):
    with (private/(name+'.jsonl')).open('w') as f:
        for i,(im,truth) in enumerate(items):
            print(json.dumps(propose(im,truth)),file=f,flush=True)
            if i%25==0:print(name,i,flush=True)
def graz():
    ordered=sorted(wanted,key=lambda n:hashlib.sha256(('graz-lock-'+n.split('_')[0]).encode()).digest())
    images=dict(db.execute("select image.path,image.bytes from read_parquet(?) where image.path in (select unnest(?))",[files,wanted]).fetchall())
    for name in ordered:
        with Image.open(io.BytesIO(images.pop(name))) as im:
            yield Image.fromarray((np.array(im)//257).astype('uint8')),[corners(r) for r in ref[name[:-4]].split(';') if r]
def frac():
    for raw,bs in db.execute("select image.bytes,fracture_boxes from read_parquet(?) where fracture=1 order by sha256(image_id) limit 120",[str(atlas)]).fetchall():
        yield Image.open(io.BytesIO(raw)).convert('L'),[[x,y,x+w,y+h] for x,y,w,h in bs]
cache('atlas',frac())
cache('wrist',graz())
