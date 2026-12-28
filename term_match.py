"""Local medical vocabulary matching. Only the query is normalised, never the chart."""
import re
from collections import defaultdict
from functools import lru_cache

FILLER=set("""can could would will you please kindly explain explan tell help understand define definition meaning mean means what whats which where when then who why how much about from into this that these those there their them they does did have has having have had also more your hers patient daughter family current recent latest last first show give find list checked check record chart reports results history recorded date since diagnosed diagnosis severe severity know like for and but with are were was just simple simplest simply terms words english plain language exactly actually really symptoms symptom causes cause triggers signs feel feels look looks stand stands full form common happen happens information some about read heard saw mentioned detail details called condition treatment taking take need normal high low other mild note notes noted disease difference between long ago problem most sort around thing question someone person someone give doctor says something medical allergic reaction allergies medication surgery procedure tests test blood level before after visit value trend change changed sick should medication medicines meds medication scan scans seen thanks thank time previous past yesterday""".split())
# No digit substitutions (e.g. type 1 vs type 2) or phonetic guesses.
def distance(a,b,limit):
    if abs(len(a)-len(b))>limit:return limit+1
    prev=list(range(len(b)+1));older=None
    for i,x in enumerate(a,1):
        row=[i]
        for j,y in enumerate(b,1):
            v=min(prev[j]+1,row[-1]+1,prev[j-1]+(x!=y))
            if i>1 and j>1 and x==b[j-2] and y==a[i-2]:
                v=min(v,older[j-2]+1)
            row.append(v)
        if min(row)>limit:return limit+1
        older,prev=prev,row
    return prev[-1]

class Matcher:
    def __init__(self,names):
        self.names=names
        self.index=defaultdict(set)
        self.words={w for name in names for w in name.split()}
        self.edges={(name.split()[0],name.split()[-1]) for name in names}
        self.maxwords=max(len(n.split()) for n in names)
        for name in names:
            for gram in self.grams(name):
                self.index[gram].add(name)

    @staticmethod
    def grams(s):
        return {s[i:i+2] for i in range(len(s)-1) if ' ' not in s[i:i+2]}

    @lru_cache(maxsize=2048)
    def nearby(self,term):
        limit=2 if len(term)>=8 else 1
        grams=self.grams(term)
        candidates=set()
        for gram in grams:candidates.update(self.index.get(gram,()))
        found=[]
        for label in candidates:
            if abs(len(label)-len(term))>limit or len(label)<4:continue
            if re.findall(r'\d+',term)!=re.findall(r'\d+',label):continue
            if len(grams-self.grams(label))>3*limit:continue
            score=distance(term,label,limit)
            if score<=limit:found.append((score,label))
        return sorted(found)

    def find(self,text):
        """Return matched spans, preferring whole terms over their individual words."""
        words=text.split()
        spans=[]
        for i,w in enumerate(words):
            for j in range(i+1,min(i+self.maxwords,len(words))+1):
                part=' '.join(words[i:j])
                if part in self.names:
                    spans.append((i,j,0,part,part))
                    continue
                if len(part)<4 or len(part)>80 or (w in FILLER and (w not in self.words or i+1==j)) or (len(w)<3 and not any(w==x for x,_ in self.edges)):continue
                if len(words[j-1])<3 and not any(words[j-1]==x for _,x in self.edges):continue
                if j>i+1 and any(k in FILLER and k not in self.words for k in words[i:j]):continue
                if not any(len(k)>=4 and k not in FILLER for k in words[i:j]):continue
                for cost,label in self.nearby(part):
                    # Avoid matching across unrelated word boundaries.
                    if part.count(' ')!=label.count(' ') and part.replace(' ','')!=label.replace(' ',''):continue
                    if any(len(src)<=2 and src!=dest for src,dest in zip(part.split(),label.split())):continue
                    spans.append((i,j,cost,part,label))
        if not spans:return []
        # Prefer longer phrases, then closer spellings. Group ties for clarification.
        _,_,best,part,_=min(spans,key=lambda t:(t[0]-t[1],t[2],t[0]))
        return [(label,best,part) for i,j,d,s,label in spans if s==part and d==best]
