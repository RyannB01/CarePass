from pathlib import Path
import sys,json
sys.path.insert(0,str(Path.cwd()))
from labs import extract,pymupdf
import original_labs
original_labs.ROOT=Path.cwd()
if '--old' in sys.argv:extract=original_labs.extract
from decimal import Decimal
from collections import Counter
stats=Counter()
data=[]
for n in range(12):
 vals=[["Haemoglobin",str(Decimal("9.8")+n*Decimal("0.4")),"g/dL","12.0","16.0"],["HbA1c",str(Decimal("4.8")+n*Decimal("0.2")),"%","4.0","5.7"],["Creatinine",str(Decimal("0.4")+n*Decimal("0.1")),"mg/dL","0.6","1.2"]]
 with pymupdf.open() as d:
  p=d.new_page(width=620,height=340)
  lines=["RIVER LAB   |   Sample panel","Sample date  2026-10-18"]+[f"{k}   {v} {u}   {a} - {b}" for k,v,u,a,b in vals[::-1]]
  for i,line in enumerate(lines):p.insert_text((56,40+i*53),line,fontname="cour",fontsize=16)
  scale=[1,2,3][n%3]
  image=p.get_pixmap(matrix=pymupdf.Matrix(scale,scale)).tobytes("png")
 out=extract(image,"image/png")
 for k,v,u,a,b in vals:
  found=[x for x in out["results"] if x["name"]==k]
  if len(found)!=1:status="missing"
  elif not found[0]["value"]:status="withheld"
  elif all(found[0][attr]==val for attr,val in zip(("value","unit","low","high"),(v,u,a,b))):status="exact"
  else:status="incorrect"
  stats[status]+=1
  data.append(dict(report=n,scale=scale,expected=[k,v,u,a,b],observed=found,status=status))
 print(n,dict(stats),flush=True)
Path("evaluation/secondary-old.json" if "--old" in sys.argv else "evaluation/secondary.json").write_text(json.dumps(data,indent=2))
