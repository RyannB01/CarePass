"""Local, source-labelled general information. Requests never leave CarePass."""
from collections import defaultdict
from pathlib import Path
import json
import re
from urllib.parse import urlsplit

from references import REFERENCES, ENC, NHS

SNAPSHOT=json.loads(Path(__file__).with_name("topics.json").read_text(encoding="utf8"))
TOPICS={}
NAMES=defaultdict(set)

def normalize(text):
    text=text.casefold().replace("’","'").replace("oedema","edema").replace("anaemia","anemia")
    text=text.replace("haemoglobin","hemoglobin").replace("paediatric","pediatric")
    return " ".join(re.findall(r"[a-z0-9]+",text))

def add(key,entry):
    TOPICS[key]=entry
    for name in [entry["name"],*entry["aliases"]]:
        term=normalize(name)
        if len(term)>=2:
            NAMES[term].add(key)

MORE={
 "pmle":["PMLE","polymorphic light eruption","polymorphous light eruption","PLE sun rash"],
 "appendectomy":["appendicectomy"],
 "allergy":["drug allergies","medication allergy"],
 "haemoglobin":["HGB","Hb","hemoglobin test"],
 "hba1c":["A1C","glycated haemoglobin","hemoglobin a1c"],
 "creatinine":["serum creatinine","creatinine test"],
}
EXTRA=[
 ("atelectasis","Atelectasis","In atelectasis, part of the lung loses its normal air volume and collapses. Occasionally the entire lung is involved.",ENC+"000065.htm",[]),
 ("pleural","Pleural effusion","Fluid collects in the space between the tissue covering the lung and the lining of the chest wall.",ENC+"000086.htm",["pleural effusions"]),
 ("pulmonary","Pulmonary edema","Pulmonary edema means excess fluid has collected within the lungs.",ENC+"000140.htm",["pulmonary oedema"]),
 ("cardiomegaly","Cardiomegaly","Cardiomegaly means the heart appears enlarged. The term describes a finding and does not identify its underlying cause.","https://my.clevelandclinic.org/health/diseases/21490-enlarged-heart-cardiomegaly",["enlarged heart"]),
 ("consolidation","Lung consolidation","Consolidation describes a denser area on lung imaging where material has replaced air in the small air spaces.","https://pmc.ncbi.nlm.nih.gov/articles/PMC11444493/",["consolidation","pulmonary consolidation"]),
 ("angioedema","Angioedema","Angioedema is sudden swelling that may occur with an allergic reaction. Swelling affecting the throat or breathing can be serious.",NHS+"angioedema/",[]),
 ("penicillin","Penicillin allergy","An immune reaction to penicillin can cause symptoms such as a rash, itching or hives. The record must be checked for the individual's reported reaction.","https://www.mayoclinic.org/diseases-conditions/penicillin-allergy/symptoms-causes/syc-20376222",["penicillin allergies"])
]
EXACT={
 "Allergy":["allergies"],"Fractures":["fracture","broken bones"],"Hives":["urticaria"],
 "MRI Scans":["MRI","MRI scan","magnetic resonance imaging"],"CT Scans":["CT","CT scan","computed tomography"],
 "X-Rays":["x-ray","xray","xrays"],"Blood Glucose":["glucose","blood sugar"],
 "Rashes":["rash","skin rash"],"Anemia":["anaemia"],"Diabetes Type 2":["type 2 diabetes","T2DM"]
}
for item in SNAPSHOT["topics"]:
    item["aliases"].extend(EXACT.get(item["name"],[]))
    add("ml:"+item["url"].split("/")[-1].split(".")[0],item)
for key,(name,text,url) in REFERENCES.items():
    if key not in ("asthma","hba1c"):
        add(key,dict(name=name,overview=text,url=url,aliases=MORE.get(key,[])))
for key,name,text,url,aliases in EXTRA:
    add(key,dict(name=name,overview=text,url=url,aliases=aliases))
TOPICS["pmle"].update(symptoms="After sun exposure, itchy or burning spots, blisters or patches may appear within hours or days.",
                    causes="Sunlight can trigger the rash. Episodes may recur after further exposure.")
for alias in MORE["hba1c"]:
    NAMES[normalize(alias)].add("ml:a1c")
for alias in ("pmle","polymorphic light eruption","polymorphous light eruption","sun rash"):
    NAMES[alias]={"pmle"}

def question_text(text):
    # Repair common openers before looking up the term.
    return re.sub(r"^(?:please )?(?:what in|what id|whats|whatis|wat is|what iz) ", "what is ", normalize(text))

def search(text):
    term=question_text(text)
    term=re.sub(r"^(?:what is|what s|what are|what does|explain|define|meaning of|tell me about) (?:a |an |the )?", "", term)
    term=re.sub(r" (?:mean|stand for)$", "", term)
    if len(term)<2:
        return []
    ranks={}
    for label,keys in NAMES.items():
        if label==term:
            rank=0
        elif label.startswith(term):
            rank=1
        elif " "+term in label:
            rank=2
        elif len(term)>3 and term in label:
            rank=3
        else:
            continue
        for key in keys:
            ranks[key]=min(ranks.get(key,4),rank)
    if term not in NAMES and (not ranks or len(term.split())>1):
        for label,_,_ in matcher.find(term):
            for k in NAMES[label]:ranks[k]=0
    keys=sorted(ranks,key=lambda k:(ranks[k],len(TOPICS[k]["name"]),TOPICS[k]["name"]))
    return [dict(key=k,name=TOPICS[k]["name"]) for k in keys[:8]]

from term_match import Matcher
for alias in ("allergic","allergic reaction"):
    NAMES[alias].add("ml:allergy")
matcher=Matcher(NAMES)
# Ambiguous family terms can suggest more specific indexed topics.
from term_match import distance
from functools import lru_cache
@lru_cache(maxsize=256)
def alternatives(term):
    matches=set()
    for name,keys in NAMES.items():
        for word in name.split():
            if len(word)>=6 and abs(len(term)-len(word))<=1 and distance(word,term,1)<=1:
                matches.update(keys)
    return sorted(matches) if len(matches)<=6 else []

def interpret(q,previous=""):
    text=question_text(q)
    section="symptoms" if re.search(r"\b(symptoms?|symtoms?|symptons?|signs?|feel like|look like|recognise|recognize|notice)\b",text) else (
        "causes" if re.search(r"\b(causes?|triggers?|caused|why|leads? to|bring[s]? on|come[s]? from|get it|how does (this|that|it) happen)\b",text) else "overview")
    explicit=bool(re.search(r"\b(explain|describe|define|meaning|means?|understand|stands? for|full form|in simple|in plain|tell me about|what exactly|what actually|break down|what is meant|how does .* work)\b",text))
    record=bool(re.search(r"\b(when|where|recorded|documented|diagnosed|which date|how long|severity|how bad|how severe|complications?|history|latest|recent|previous|last|show|list|find|results?|trend|compare|my|mine|his|her|their|patient|i have|does (?:she|he)|did (?:she|he|i)|is (?:she|he)|(?:she|he) has|chart|records?)\b",text))
    if explicit and not re.search(r"\b(when|recorded|how severe|results?|trend|how long)\b",text):record=False
    out=dict(key="",section=section,choices=[],correction="",reference=False)
    hits=matcher.find(text)
    if not hits and re.search(r"\b(explain|mean|define|understand|what is)\b",text):
        from term_match import FILLER
        content=[w for w in text.split() if len(w)>3 and w not in FILLER]
        if len(content)==1:
            options=alternatives(content[0])
            if options:
                out["choices"]=[dict(key=k,name=TOPICS[k]["name"]) for k in options]
                return out
    if hits:
        options=sorted({k for label,_,_ in hits for k in NAMES[label]})
        label,cost,span=hits[0]
        if len(options)!=1 or (cost and min(len(span),len(label))<=4):
            out["choices"]=[dict(key=k,name=TOPICS[k]["name"]) for k in options[:6]]
            return out
        key=options[0]
        out.update(key=key,reference=not record or text==span,correction=label if cost else "")
        return out
    if previous in TOPICS and re.fullmatch(r"(?:(?:and|what|are|about|the|any|its|please|which|common) )*(?:symptoms?|causes?|triggers?|signs?|symtoms?)",text):
        out.update(key=previous,reference=True)
        return out
    if previous in TOPICS and (re.search(r"\b(it|its|that|this|them)\b",text) or text in (
        "symptoms","causes","what symptoms","what causes","triggers","and symptoms",
        "and the symptoms","what about symptoms","what about causes","tell me more","more","why","how long","when")):
        out.update(key=previous,reference=not record and (explicit or section!="overview" or text in ("more","what is it","tell me more")))
    return out

def resolve(q,previous=""):
    result=interpret(q,previous)
    return (result["key"] if result["reference"] else ""),result["section"]

def card(key,section="overview"):
    item=TOPICS[key]
    domain=urlsplit(item["url"]).hostname
    publisher={"medlineplus.gov":"MedlinePlus","www.nhs.uk":"NHS","www.mayoclinic.org":"Mayo Clinic",
               "my.clevelandclinic.org":"Cleveland Clinic","pmc.ncbi.nlm.nih.gov":"PubMed Central"}[domain]
    available=section in item
    return dict(key=key,name=item["name"],text=item.get(section,item["overview"]),url=item["url"],
                publisher=publisher,section=section if available else "overview",
                missing=None if available else section,sections=[k for k in ("overview","symptoms","causes") if k in item])

def mentioned(key,text):
    # Do not join a disease to a patient on shared words such as "type" or "lung".
    value=" "+normalize(text)+" "
    item=TOPICS[key]
    return any(" "+normalize(n)+" " in value and len(normalize(n))>=3
               for n in [item["name"],*item["aliases"]] if len(NAMES.get(normalize(n),()))==1)
