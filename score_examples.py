"""Refresh the two teaching-image summaries after installing the local weights."""
from pathlib import Path
import labs,chest,fracture,json,hashlib
p=Path('public/examples')
a=(p/'chest.png').read_bytes()
b=(p/'fractured_clear.jpg').read_bytes()
f=fracture.analyze(b)
c=chest.analyze(a)
d=dict(chest={v['name']:round(v['score'],4) for v in c['findings']},bone=dict(score=round(f['score'],4),boxes=len(f['boxes']),review=f['review']),sha256=[hashlib.sha256(x).hexdigest() for x in [a,b]])
print(d)
Path("scanScores.json").write_text(json.dumps(d,indent=2))
