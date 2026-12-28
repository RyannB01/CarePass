"""Join chart facts by profile, date and source. Model outputs never become chart facts."""
import re
import time
from collections import defaultdict
from decimal import Decimal
from threading import RLock

from labs import chart_labs
from records import evidence as allergy_conflict

_lock=RLock()
_outputs={}
_revision=defaultdict(int)

def reset(pid=None,session=None):
    with _lock:
        if pid is not None:
            _revision[pid]+=1
        for key in list(_outputs):
            if key[0]==pid or key[1]==session or key[2]<=time.time():
                del _outputs[key]

def scope(pid,session,until):
    with _lock:
        return (pid,session,until,_revision[pid])

def remember(key,rid,result,previous=None):
    if previous is not None:
        item=dict(type="Comparison",previous=previous,ssim=result["ssim"],scores=result["scores"])
    elif "findings" in result:
        item=dict(type="DenseNet-121 + NIH heads",scores=[{"name":f["name"],"new":f["score"]} for f in result["findings"]])
    else:
        item=dict(type="ConvNeXt-Tiny + YOLO11s",review=result["review"],scores=[
            dict(name="Fracture screening",new=result["score"]),dict(name="Candidate boxes",new=len(result["boxes"]))])
    with _lock:
        reset()
        if key[2]>time.time() and key[3]==_revision[key[0]]:
            _outputs.setdefault(key,{})[(rid,previous)]=item

def measurements(reports):
    grouped=defaultdict(list)
    for report in reports:
        if report["verified"]:
            for value in report["results"]:
                grouped[(value["name"],value["unit"],report["lab"])].append({
                    **value,"id":report["id"],"day":report["day"],"lab":report["lab"]})
    latest=[]
    for series in grouped.values():
        ordered=sorted(series,key=lambda r:r["day"],reverse=True)
        days=sorted({r["day"] for r in ordered},reverse=True)
        current=[r for r in ordered if r["day"]==days[0]]
        prior=[r for r in ordered if len(days)>1 and r["day"]==days[1]]
        if len(current)==len(prior)==1:
            current[0]["prior"]=prior[0]
            current[0]["delta"]=format(Decimal(current[0]["value"])-Decimal(prior[0]["value"]),"+f")
        elif len(current)>1 or len(prior)>1:
            for row in current:
                row["ambiguous"]=True
        latest.extend(current)
    return sorted(latest,key=lambda r:r["day"],reverse=True)

def build(db,key):
    pid=key[0]
    rows=[dict(r) for r in db.execute("""SELECT id,kind,day,title,verified,source,mime,site,side,view
        FROM records LEFT JOIN projections ON record=id WHERE patient=? ORDER BY day DESC,id DESC""",(pid,))]
    sources={r["id"]:r for r in rows}
    with _lock:
        reset()
        results=[dict(item,id=rid) for (rid,prev),item in _outputs.get(key,{}).items()
                 if rid in sources and (prev is None or prev in sources)]
    labs=measurements(chart_labs(db,pid))
    verified=[r for r in rows if r["verified"]]
    days=sorted({r["day"] for r in verified},reverse=True)
    recent=[r for r in verified if r["day"]==days[0]]
    return dict(records=rows,results=results,labs=labs,conflict=allergy_conflict(rows),
                latest=recent,priorDay=days[1] if len(days)>1 else None,
                pending=sum(not r["verified"] for r in rows))

def requested(q):
    text=q.lower()
    if re.search(r"diagnos|dosage|dose|prescri|recommend|treat|should|ignore|other patient",text):
        return False
    return bool(re.search(r"combined (summary|evidence|review)|clinical overview|evidence summary|summari[sz]e (the |this )?(chart|evidence|records)|what (has )?changed( since (the |my |her |his )?last (visit|review))?[?.! ]*$|multimodal",text))

def response(bundle):
    recent=bundle["latest"]
    highlights=[]
    if bundle["conflict"]:
        highlights.append("Allergy entries conflict.")
    if recent:
        highlights.append("Latest verified record date "+recent[0]["day"]+".")
    else:
        highlights.append("No verified records yet.")
    if bundle["priorDay"]:
        highlights.append("Previous verified date "+bundle["priorDay"]+".")
    if bundle["labs"]:
        flagged=sum(r["flag"] in ("High","Low") for r in bundle["labs"])
        assessed=sum(r["flag"] in ("High","Low","In range") for r in bundle["labs"])
        if assessed:
            highlights.append(f"Outside supplied ranges: {flagged} of {assessed} comparable results.")
        for row in [r for r in bundle["labs"] if "delta" in r][:3]:
            unit="percentage points" if row["unit"]=="%" else row["unit"]
            highlights.append(f'{row["name"]} {row["delta"]} {unit} (#{row["prior"]["id"]} to #{row["id"]}).')
    if bundle["results"]:
        highlights.append(f"Temporary imaging analyses available: {len(bundle['results'])}.")
    if bundle["pending"]:
        highlights.append(f"{bundle['pending']} pending review.")
    return dict(message=" ".join(highlights),engine="Combined evidence · source lookup",
                action="Evidence",topic="summary",matches=recent[:4],labs=bundle["labs"][:5],
                conflict=bundle["conflict"],quotes=[],reference=None)
