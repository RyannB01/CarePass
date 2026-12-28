"""Research-only matching and rigid registration. No progression labels."""
from datetime import date
from pathlib import Path
import io
import sys

import chest
import fracture
import numpy as np
from PIL import Image

ROOT=Path(__file__).resolve().parent
if (ROOT/".vision").is_dir():
    sys.path.append(str(ROOT/".vision"))
import cv2

CHEST="Chest X-ray"
BONE="Bone X-ray"
REGIONS=("Hand","Wrist","Forearm","Shoulder","Hip","Femur","Knee","Lower leg","Ankle")
PROJECTIONS=("AP","PA","Lateral","Oblique")

def valid_metadata(kind,site,side,view):
    if kind==CHEST:
        return site=="Chest" and side=="Both" and view in ("AP","PA")
    return kind==BONE and site in REGIONS and side in ("Left","Right") and view in PROJECTIONS

def match(old,new,dob):
    if old["day"]>=new["day"]:
        raise ValueError("Choose two different dates in chronological order.")
    first=date.fromisoformat(old["day"])
    if first.year-dob.year-((first.month,first.day)<(dob.month,dob.day))<18:
        raise ValueError("Both scans must be from an adult profile at the time of the scan.")
    fields=("kind","site","side","view")
    if not all(valid_metadata(*(r[k] for k in fields)) for r in (old,new)):
        raise ValueError("Each report needs a supported body region, side and projection.")
    if any(old[k]!=new[k] for k in fields):
        raise ValueError("Body region, side and projection must match.")

def register(a,b):
    # Map previous pixels onto the current canvas. Reject large geometry changes.
    if abs((a.width/a.height)/(b.width/b.height)-1)>.08:
        raise ValueError("Image shapes differ too much to align.")
    b=b.copy()
    b.thumbnail((640,640))
    w,h=b.size
    ref=np.asarray(b,dtype=np.float32)/255
    prior=np.asarray(a.resize(b.size,Image.Resampling.LANCZOS),dtype=np.float32)/255
    if np.array_equal(prior,ref):
        raise ValueError("These appear to be the same image.")
    reject="Alignment unreliable. Check projection, position and field of view."
    try:
        (dx,dy),response=cv2.phaseCorrelate(ref,prior)
        if response<.08:
            dx=dy=0
        start=np.array([[1,0,dx],[0,1,dy]],np.float32)
        _,warp=cv2.findTransformECC(ref,prior,start,cv2.MOTION_EUCLIDEAN,
            (cv2.TERM_CRITERIA_COUNT|cv2.TERM_CRITERIA_EPS,80,1e-6))
    except cv2.error as exc:
        raise ValueError(reject) from exc
    if not np.isfinite(warp).all() or warp[0,0]<.99 or abs(warp[0,2])>.16*w or abs(warp[1,2])>.16*h:
        raise ValueError(reject)
    def apply(x):
        return cv2.warpAffine(x,warp,(w,h),flags=cv2.INTER_LINEAR|cv2.WARP_INVERSE_MAP)
    valid=apply(np.ones_like(prior))>.999
    if valid.mean()<.85:
        raise ValueError(reject)
    moved=apply(prior)
    src,dst=moved[valid],ref[valid]
    if min(src.std(),dst.std())<.02:
        raise ValueError(reject)
    corr=float(np.corrcoef(src,dst)[0,1])
    if not np.isfinite(corr) or corr<.8:
        raise ValueError(reject)
    aligned=np.clip((moved-src.mean())*(dst.std()/src.std())+dst.mean(),0,1)
    aligned[~valid]=0
    def blur(x):
        return cv2.GaussianBlur(x,(11,11),1.5)
    u,v=blur(aligned),blur(ref)
    score=((2*u*v+.0001)*(2*(blur(aligned*ref)-u*v)+.0009)/
           ((u*u+v*v+.0001)*(blur(aligned**2)+blur(ref**2)-u*u-v*v+.0009)))
    inner=cv2.erode(valid.astype("uint8"),np.ones((11,11),"uint8")).astype(bool)
    delta=np.abs(ref-aligned)
    # Fixed intensity scale, with blue reserved for non-overlap.
    rgb=np.stack([delta*3,delta*1.6,delta*.45],axis=-1)
    rgb[~valid]=[.10,.22,.32]
    def preview(array):
        return chest.png(Image.fromarray((np.clip(array,0,1)*255).round().astype("uint8")))
    return dict(previous=preview(prior),current=preview(ref),aligned=preview(aligned),
                difference=preview(rgb),overlap=float(valid.mean()),ssim=float(score[inner].mean()),
                before=float(np.abs(prior-ref)[valid].mean()),after=float(delta[valid].mean()))

def scores(raw,kind):
    if kind==CHEST:
        return {r["name"]:r["score"] for r in chest.analyze(raw)["findings"]}
    result=fracture.analyze(raw)
    return {"Fracture screening":result["score"],"Candidate boxes":len(result["boxes"])}

def compare(old,new,kind,site):
    result=register(fracture.decode(old),fracture.decode(new))
    result["scores"]=[]
    if kind==BONE and site not in ("Hand","Hip","Shoulder","Femur","Lower leg"):
        result["note"]="This region supports image comparison only."
        return result
    try:
        a,b=scores(old,kind),scores(new,kind)
        result["scores"]=[dict(name=k,old=v,new=b[k]) for k,v in a.items()]
    except (ValueError,ImportError,OSError,RuntimeError):
        result["note"]="Score comparison unavailable. Check image format and local model setup."
    return result

def practice(kind):
    source="chest.png" if kind==CHEST else "fractured_clear.jpg"
    im=fracture.decode((ROOT/"public"/"examples"/source).read_bytes())
    im.thumbnail((800,800))
    # Negative control: shift one image and adjust exposure, keeping anatomy fixed.
    shifted=cv2.warpAffine(np.array(im),np.float32([[1,0,12],[0,1,-8]]),im.size)
    def encode(image):
        buf=io.BytesIO()
        image.save(buf,"PNG")
        return buf.getvalue()
    newer=Image.fromarray((shifted*.92+6).astype("uint8"))
    return compare(encode(im),encode(newer),kind,"Chest" if kind==CHEST else "Hand")
