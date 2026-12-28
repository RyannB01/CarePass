"""Deterministic spelling regression test, no patient records or model calls."""
import sys,json
from pathlib import Path
base=Path(__file__).resolve().parent
sys.path.insert(0,str(base.parent))
import knowledge as k
from collections import Counter
counts=Counter()
for key,item in k.TOPICS.items():
    name=k.normalize(item["name"])
    result=k.interpret("Could you explain "+name+" in simple terms?")
    counts["exact" if result["key"]==key else "exact_other"]+=1
    words=name.split()
    i=max(range(len(words)),key=lambda j:len(words[j]))
    w=words[i]
    if len(w)<5 or not w.isalpha():continue
    pos=len(w)//2
    words[i]=w[:pos]+w[pos+1:]
    altered=" ".join(words)
    if altered in k.NAMES:continue
    answer=k.interpret("Can you explain "+altered+"?")
    if answer["key"]==key:counts["recovered"]+=1
    elif any(t["key"]==key for t in answer["choices"]):counts["clarification"]+=1
    elif answer["key"]:counts["different"]+=1
    else:counts["unresolved"]+=1
print(dict(counts))
(base/"vocabulary.json").write_text(json.dumps(counts,indent=2))
