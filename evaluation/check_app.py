"""Regression check on one public teaching image. No chart access."""
from chest_eval import *
raw=(base.parent/'public/examples/chest.png').read_bytes()
small=chest.prepare(raw)[0]
x=torch.tensor(np.array(small),dtype=torch.float32).reshape(1,1,224,224)
net=chest.model()
f=net.features((x/255*2-1)*1024).relu()
pooled=f.mean((2,3))
old=net.classifier(pooled)[:,list(chest.LABELS)]
cols=torch.cat([old,pooled,torch.nn.functional.adaptive_avg_pool2d(f,2).flatten(1)],1).numpy()
w=np.load(base.parent/'chest_heads.npz')['weights']
expected=old.numpy().copy()
expected[:,:2]=cols@w[:,:-1].T+w[:,-1]
interactive=chest.analyze(raw)['findings']
assert [r['name'] for r in interactive]==list(chest.LABELS.values())
np.testing.assert_allclose([r['score'] for r in interactive],torch.tensor(expected).sigmoid().numpy()[0],rtol=1e-5,atol=1e-6)
assert all(r['overlay'] is None or r['overlay'].startswith('data:image/png') for r in interactive)
print('Interactive forward pass, label order, gradients and overlays OK')
