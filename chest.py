"""Local TorchXRayVision CheXpert inference for classroom use."""
import base64
import hashlib
import io
from functools import lru_cache
from pathlib import Path
from threading import Lock

ROOT = Path(__file__).resolve().parent
WEIGHTS = ROOT / 'weights' / 'chex.pt'
URL = 'https://github.com/mlmed/torchxrayvision/releases/download/v1/chex-densenet121-d121-tw-lr001-rot45-tr15-sc15-seed0-best.pt'
SHA = '1a914ae802170187a4852e594708206c12468eeeefd66aa4e8e26141649d61a4'
LABELS = {0:'Atelectasis',10:'Cardiomegaly',1:'Consolidation',4:'Edema',7:'Pleural effusion'}
lock = Lock()

@lru_cache(maxsize=1)
def model():
    import torch
    from torch import nn
    class Layer(nn.Sequential):
        def forward(self,x):
            return torch.cat((x,super().forward(x)),1)
    raw=WEIGHTS.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=SHA:
        raise RuntimeError("Incorrect checkpoint")
    classes=[nn.Sequential,nn.Conv2d,nn.BatchNorm2d,nn.ReLU,nn.MaxPool2d,nn.AvgPool2d,nn.Linear]
    for name,cls in [("DenseNet",nn.Module),("_DenseLayer",Layer),("_DenseBlock",nn.Sequential),("_Transition",nn.Sequential)]:
        classes.append((cls,"torchxrayvision.models."+name))
    # The legacy Torch archive includes module source records. Resolve only the
    # named layers above and tensor rebuild helpers, never the archived source.
    import collections, pickle, types, warnings
    allowed={c.__module__+"."+c.__name__:c for c in classes if isinstance(c,type)}
    allowed.update({c[1]:c[0] for c in classes if isinstance(c,tuple)})
    allowed.update({"collections.OrderedDict":collections.OrderedDict,
                    "torch._utils._rebuild_parameter":torch._utils._rebuild_parameter,
                    "torch._utils._rebuild_tensor_v2":torch._utils._rebuild_tensor_v2})
    class Restricted(pickle.Unpickler):
        def find_class(self,module,name):
            return allowed[module+"."+name]
    reader=types.SimpleNamespace(Unpickler=Restricted,load=pickle.load,__name__="restricted")
    with warnings.catch_warnings():
        warnings.filterwarnings("ignore",category=torch.serialization.SourceChangeWarning)
        net=torch.load(io.BytesIO(raw),map_location="cpu",pickle_module=reader,weights_only=False)
    return net.eval().requires_grad_(False)


def png(image):
    out=io.BytesIO()
    image.save(out,"PNG")
    return "data:image/png;base64,"+base64.b64encode(out.getvalue()).decode()

def prepare(raw):
    from PIL import Image,ImageOps,ImageStat
    try:
        with Image.open(io.BytesIO(raw)) as original:
            w,h=original.size
            if original.format not in ("PNG","JPEG") or original.mode not in ("RGB","RGBA","L") or getattr(original,"n_frames",1)!=1:
                raise ValueError("Use a single 8-bit PNG or JPEG.")
            if min(w,h)<224 or w*h>16000000 or max(w,h)>1.8*min(w,h):
                raise ValueError("Use a full frontal image, at least 224 pixels on each side and at most 16 megapixels.")
            if original.mode=="RGBA" and original.getextrema()[3][0]!=255:
                raise ValueError("Transparent images are unsupported.")
            image=ImageOps.exif_transpose(original).convert("L")
    except (OSError,Image.DecompressionBombError) as exc:
        raise ValueError("Cannot read this image.") from exc
    w,h=image.size
    side=min(w,h)
    left,top=(w-side)//2,(h-side)//2
    crop=image.crop((left,top,left+side,top+side))
    small=crop.resize((224,224),Image.Resampling.BILINEAR)
    if ImageStat.Stat(small).stddev[0]<5:
        raise ValueError("Too little image contrast for this demo.")
    image.thumbnail((740,740))
    crop.thumbnail((560,560))
    return small,image,crop

def adapted_logits(net,features):
    import torch
    import numpy as np
    mean=features.mean((2,3))
    raw=net.classifier(mean)[:,list(LABELS)]
    spatial=torch.nn.functional.adaptive_avg_pool2d(features,2).flatten(1)
    inputs=torch.cat([raw,mean,spatial],1)
    with np.load(ROOT/"chest_heads.npz",allow_pickle=False) as archive:
        w=torch.as_tensor(archive["weights"],device=inputs.device,dtype=inputs.dtype)
    adjusted=inputs@w[:,:-1].T+w[:,-1]
    return torch.cat([adjusted,raw[:,2:]],1)

def analyze(raw):
    small,image,crop=prepare(raw)
    import torch
    import numpy as np
    from PIL import Image
    with lock,torch.enable_grad():
        net=model()
        x=torch.tensor(np.array(small),dtype=torch.float32).reshape(1,1,224,224)
        x=(x/255*2-1)*1024
        features=net.features(x).relu().requires_grad_()
        logits=adapted_logits(net,features)[0]
        if not torch.isfinite(logits).all():
            raise RuntimeError("Invalid model output")
        findings=[]
        for idx,name in enumerate(LABELS.values()):
            grad=torch.autograd.grad(logits[idx],features,retain_graph=True)[0]
            cam=(features.detach()*grad.mean((2,3),keepdim=True)).sum(1).relu()
            overlay=None
            if cam.max()>0:
                intensity=torch.nn.functional.interpolate((cam/cam.max()).unsqueeze(0),
                    size=(crop.height,crop.width),mode="bilinear",align_corners=False)[0,0].numpy()
                rgba=np.stack([np.full_like(intensity,255),205*(1-intensity),
                               25*(1-intensity),230*intensity],axis=-1)
                overlay=png(Image.fromarray(rgba.astype("uint8")))
            findings.append(dict(name=name,score=logits[idx].detach().sigmoid().item(),overlay=overlay))
        return dict(original=png(image),crop=png(crop),findings=findings)

if __name__=="__main__":
    import urllib.request
    if not WEIGHTS.exists() or hashlib.sha256(WEIGHTS.read_bytes()).hexdigest()!=SHA:
        WEIGHTS.parent.mkdir(exist_ok=True)
        with urllib.request.urlopen(URL,timeout=120) as response:
            data=response.read()
        if hashlib.sha256(data).hexdigest()!=SHA:
            raise RuntimeError("Unexpected model file. Download cancelled.")
        WEIGHTS.write_bytes(data)
    model()
    print("CheXpert DenseNet-121 ready.")
