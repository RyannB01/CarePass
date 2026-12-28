"""Reconstruct printed lab tables from word boxes. No template coordinates."""
import re
from statistics import median

def detect(tsv,tests,num):
    words=[]
    for line in tsv.splitlines():
        parts=line.split('\t',11)
        if len(parts)!=12 or parts[0]!='5' or not parts[-1].strip():continue
        x,y,w,h=map(int,parts[6:10])
        if h and w:words.append((x,y+h/2,w,h,parts[-1].strip()))
    if not words:return []
    height=median(t[3] for t in words)
    lines=[]
    for t in sorted(words,key=lambda t:t[1]):
        if not lines or t[1]-lines[-1][0][1]>height*.65:lines.append([])
        lines[-1].append(t)
    # A test needs a result and a unit on the same baseline. Repeated
    # numeric columns identify tables even when ruling lines are absent.
    numeric=lambda s:re.fullmatch(num,s)
    rows=[]
    for line in lines:
        line.sort()
        for i,t in enumerate(line):
            if not i or i+1>=len(line) or not numeric(t[4]):continue
            unit=line[i+1][4].lower().replace('gm/','g/').replace('μ','u').replace('µ','u')
            if line[i+1][0]<t[0]+t[2]*.8:continue
            before=[v[4] for v in line[:i] if v[4] not in ('|',':','↑','↓')]
            after=' '.join(v[4] for v in line[i+2:]).strip()
            label=' '.join(before).strip(' :')
            for name,(pattern,units) in tests.items():
                u=next((v for v in units if v.lower()==unit),None)
                if not u:continue
                direct=re.fullmatch(pattern,label,re.I)
                embedded=name=='Haemoglobin' and re.search(r'HGB$',label,re.I)
                if not (direct or embedded):continue
                if not direct and not any(other is not line and any(numeric(v[4]) and abs(v[0]-t[0])<height*2 for v in other) for other in lines):continue
                interval=re.fullmatch(rf'(?:[HL]\s*)?({num})\s*[-–—]\s*({num})',after)
                if after and not interval and not re.match(r'^[MF]\s*:',after,re.I):continue
                if not direct and not interval:continue
                result=f"{name} {t[4]} {u}"
                if interval:result+=f" {interval[1]}-{interval[2]}"
                rows.append(result)
    return rows[:30]
