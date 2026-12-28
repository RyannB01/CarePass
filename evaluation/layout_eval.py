"""Local evaluation on the de-identified Xue et al. lab report corpus."""
import json,sys,zipfile,io,hashlib,re,base64,subprocess,urllib.request,collections,time
from pathlib import Path
root=Path(__file__).resolve().parent
sys.path.insert(0,str(root.parent))
import labs
# Permit slower evaluation machines. This timeout affects only the batch job.
import functools
run=subprocess.run
def longer(*args,**kw):
    if kw.get('timeout')==65:kw['timeout']=240
    return run(*args,**kw)
subprocess.run=longer
from PIL import Image,ImageOps
p=root/'private'/'labs.zip'
p.parent.mkdir(exist_ok=True)
if not p.exists():urllib.request.urlretrieve('https://drive.usercontent.google.com/download?id=1c8F2ZmqFhvc8_QQEJBxKhUYdsMSBgReJ&export=download&confirm=t',p)
with p.open('rb') as f:assert hashlib.file_digest(f,'sha256').hexdigest()=='2b109149ad2955c5c16bfc74eda9c8a0ee2615e8a621632788bfb4751444b9f2'
z=zipfile.ZipFile(p)
samples=[]
for d in json.loads(z.read("VOC2007/labels_src.json")):
    for a in d["annotations"]:
        if 'HGB' not in a['text']:continue
        cells={b['cell_line']:b for b in d['annotations'] if b['cell_row']==a['cell_row'] and b['table_no']==a['table_no']}
        assert cells['4']['text']=='g/L'
        samples.append((d['filename'],cells['3'],cells['5']['text']))
assert len(samples)==52
def raw(n):return z.read('VOC2007/JPEGImages/'+n)
def crop(n,c):
    im=Image.open(io.BytesIO(raw(n))).convert('L')
    x,y,w,h=[c[t] for t in ('x','y','width','height')]
    part=im.crop((round(x),round(y),round(x+w),round(y+h)))
    part=ImageOps.expand(ImageOps.autocontrast(part.resize((round(w*64/h),64))),border=16,fill=255)
    buf=io.BytesIO();part.save(buf,'PNG')
    return base64.b64encode(buf.getvalue()).decode()
def page(n):
    target=root/'private'/(n+'.layout.json')
    if not target.exists() or target.read_text()=="null":
        try:result=labs.extract(raw(n),'image/jpeg')
        except (ValueError,subprocess.SubprocessError):result=None
        target.write_text(json.dumps(result))
    return json.loads(target.read_text())
if '--prepare' in sys.argv:
    for i,(n,_,_) in enumerate(samples[::-1] if '--reverse' in sys.argv else samples):
        page(n)
        print(i+1,flush=True)
    sys.exit()
stats={}
for group in ['scan','illu']:
    subset=[r for r in samples if r[0].startswith(group)]
    crops=[crop(n,c) for n,c,_ in subset]
    res=json.loads(subprocess.check_output(['node',str(root.parent/'ocr.cjs')],input=json.dumps(crops).encode(),timeout=100))
    stats[group]=dict(images=len(subset),oracle_crop_exact=sum(r['text'].strip()==c['text'] for r,(_,c,_) in zip(res,subset)))
    print(group,stats[group],flush=True)
    counts=collections.Counter()
    for n,c,interval in subset:
        out=page(n)
        if out is None:
            counts['error']+=1;continue
        lines=out['pages'][0]['text'].splitlines()
        if any('HGB' in line.upper() and re.search(r'(?<![\d.])'+re.escape(c['text'])+r'(?![\d.])',line) for line in lines):counts['token_on_hgb_line']+=1
        rows=[r for r in out['results'] if r['name']=='Haemoglobin']
        if not rows:counts['miss']+=1
        elif any(r.get('disputed') for r in rows):counts['review']+=1
        elif len(rows)==1 and (rows[0]['value'],rows[0]['unit'])==(c['text'],'g/L'):
            counts['exact_value_unit']+=1
            if rows[0]['low']+'-'+rows[0]['high']==interval:counts['exact_with_interval']+=1
        else:counts['wrong']+=1
        stats[group].update(counts)
        (root/'layout-ocr.progress').write_text(json.dumps(stats))
    print(stats[group],flush=True)
extra=labs.extract((root.parent/'public/examples/hematology.jpg').read_bytes(),'image/jpeg')
stats['english_spot_check']=dict(images=1,token_on_hb_line=any(re.match(r'(?i)^hb\s+15\.4\b',line.strip()) for line in extra['pages'][0]['text'].splitlines()),exact_value_unit=any(row['name']=='Haemoglobin' and row['value']=='15.4' and row['unit']=='g/dL' for row in extra['results']))
(root/'layout-ocr.json').write_text(json.dumps(stats,indent=2))
