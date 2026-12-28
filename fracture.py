"""Two independent FracAtlas research models. All processing stays local."""
import hashlib
import io
import math
from functools import lru_cache
from pathlib import Path
import sys
from threading import Lock
import urllib.request

ROOT = Path(__file__).resolve().parent
URL = "https://huggingface.co/MHkhan50/fracatlas-convnext-tiny/resolve/6d6ac3adece508bd8c13d6b5e5db709d067b01f8/"
FILES = {
    "convnext_tiny_fracatlas.onnx": "5b11911f36cbde277bbc250db145701e076d1444433c5fcf7fc28710f32c2688",
    "yolo11s_fracatlas.onnx": "3a2eeaa6f98fab9824039d5ef00dc9f394192fb3260eda028be8c87cb4c564f3",
}
SAMPLES = {-1:"fractured_clear", -2:"fractured_subtle", -3:"not_fractured"}
LOCK = Lock()

def valid(path):
    if not path.is_file():
        return False
    with path.open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()==FILES[path.name]

def install():
    for name in FILES:
        p=ROOT/"weights"/name
        p.parent.mkdir(exist_ok=True)
        if valid(p):
            continue
        tmp=p.with_suffix(".part")
        print("Downloading",name,flush=True)
        urllib.request.urlretrieve(URL+name,tmp)
        with tmp.open("rb") as f:
            if hashlib.file_digest(f,"sha256").hexdigest()!=FILES[name]:
                raise RuntimeError("Weight checksum mismatch")
        tmp.replace(p)

@lru_cache(maxsize=1)
def sessions():
    if (ROOT/".deps").is_dir():
        sys.path.append(str(ROOT/".deps"))
    import onnxruntime as ort
    opt=ort.SessionOptions()
    opt.intra_op_num_threads=3
    paths=[ROOT/"weights"/n for n in FILES]
    if not all(map(valid,paths)):
        raise RuntimeError("Weights unavailable")
    return tuple(ort.InferenceSession(str(p),sess_options=opt,providers=["CPUExecutionProvider"]) for p in paths)

def decode(raw):
    from PIL import Image,ImageOps,ImageStat
    try:
        with Image.open(io.BytesIO(raw)) as im:
            if im.format not in ("PNG","JPEG") or im.mode not in ("L","RGB","RGBA") or getattr(im,"n_frames",1)!=1:
                raise ValueError("Select a single 8-bit PNG or JPEG.")
            if min(im.size)<128 or im.width*im.height>16000000:
                raise ValueError("Use at least 128 pixels per side and at most 16 megapixels.")
            if im.mode=="RGBA" and im.getextrema()[3][0]!=255:
                raise ValueError("Transparent images are unsupported.")
            gray=ImageOps.exif_transpose(im).convert("L")
    except (OSError,Image.DecompressionBombError) as exc:
        raise ValueError("Cannot read this image.") from exc
    if ImageStat.Stat(gray).stddev[0]<5:
        raise ValueError("Too little contrast to run the models.")
    return gray

def preprocess(im,detector):
    import numpy as np
    from PIL import Image
    size=640 if detector else 384
    scale=size/max(im.size)
    fn=round if detector else int
    w,h=[max(1,fn(v*scale)) for v in im.size]
    x,y=(size-w)//2,(size-h)//2
    square=Image.new("L",(size,size),114 if detector else 0)
    square.paste(im.resize((w,h),Image.Resampling.BILINEAR),(x,y))
    tensor=np.repeat(np.asarray(square,dtype=np.float32)[None,None,:,:]/255,3,axis=1)
    if not detector:
        tensor-=np.array([.485,.456,.406],dtype=np.float32)[:,None,None]
        tensor/=np.array([.229,.224,.225],dtype=np.float32)[:,None,None]
    return tensor,(x,y,w,h)

def overlap(a,b):
    def area(r):
        return (r[2]-r[0])*(r[3]-r[1])
    width=max(0,min(a[2],b[2])-max(a[0],b[0]))
    height=max(0,min(a[3],b[3])-max(a[1],b[1]))
    shared=width*height
    return shared/(area(a)+area(b)-shared)

def boxes(pred,geometry,*,floor=.25,limit_count=30):
    import numpy as np
    x,y,w,h=geometry
    if pred.ndim!=3 or pred.shape[:2]!=(1,5) or not np.isfinite(pred).all():
        raise RuntimeError("Invalid detector output")
    candidates=pred[0].T
    candidates=candidates[candidates[:,4]>=floor]
    kept=[]
    def limit(v):
        return max(0,min(1,v))
    for i in candidates[:,4].argsort()[::-1]:
        cx,cy,bw,bh,score=map(float,candidates[i])
        rect=[limit((cx-bw/2-x)/w),limit((cy-bh/2-y)/h),
              limit((cx+bw/2-x)/w),limit((cy+bh/2-y)/h)]
        if rect[0]>=rect[2] or rect[1]>=rect[3]:
            continue
        if all(overlap(rect,b["rect"])<=.7 for b in kept):
            kept.append(dict(rect=rect,score=score))
        if len(kept)==limit_count:
            break
    return kept

def region_features(box):
    import numpy as np
    x,y,r,s=box['rect']
    w,h=r-x,s-y
    return np.array([np.log(box['score']),abs(x+r-1),abs(y+s-1),y+s,
                     np.log(w),np.log(h),np.log(w/h)**2,w*h,1.])

def teaching_regions(output,geo):
    import json,numpy as np
    settings=json.loads((ROOT/'evaluation'/'wrist.json').read_text())
    if settings['choice']!=[1,1,0]:
        raise RuntimeError("Unsupported teaching ranker configuration")
    candidates=boxes(output,geo,floor=.001,limit_count=12)
    return sorted(candidates,key=lambda b:float(region_features(b)@settings['coef']),reverse=True)[:1]

def analyze(raw,*,teaching=False):
    from chest import png
    im=decode(raw)
    with LOCK:
        classifier,detector=sessions()
        x,_=preprocess(im,False)
        logit=classifier.run(None,{classifier.get_inputs()[0].name:x})[0].item()
        if not math.isfinite(logit):
            raise RuntimeError("Invalid classifier output")
        score=1/(1+math.exp(-logit/1.7511969803361616))
        x,geo=preprocess(im,True)
        output=detector.run(None,{detector.get_inputs()[0].name:x})[0]
        regions=boxes(output,geo)
        extra={"teachingBoxes":teaching_regions(output,geo)} if teaching else {}
    im.thumbnail((1024,1024))
    return dict(image=png(im),score=score,boxes=regions,**extra,
                review=max(score,1-score)<.8,above=score>=.37005003067843817)

if __name__=="__main__":
    install()
    sessions()
    print("Both fracture models ready.")
