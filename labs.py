"""Conservative parser for English lab rows. Reference intervals come from the report."""
import base64
import io
import json
import re
import subprocess
import sys
from decimal import Decimal
from pathlib import Path
from pydantic import BaseModel, Field, model_validator

ROOT = Path(__file__).resolve().parent
if (ROOT / ".localpy").exists():
    sys.path.insert(0,str(ROOT/".localpy"))

import pymupdf
from PIL import Image, ImageOps

TESTS = {
    "Haemoglobin": (r"ha?emoglobin|hgb|hb", ["g/dL","g/L"]),
    "HbA1c": (r"hba[1il]c|a1c", ["%","mmol/mol"]),
    "Creatinine": (r"(?:serum )?creatinine", ["mg/dL","umol/L"]),
    "Glucose": (r"glucose", ["mg/dL","mmol/L"]),
    "Fasting glucose": (r"fasting (?:blood )?glucose|fbs", ["mg/dL","mmol/L"]),
}
NUM = r"\d{1,6}(?:\.\d{1,5})?"

class Reading(BaseModel):
    name:str
    value:str = Field(pattern="^"+NUM+"$")
    unit:str
    low:str = Field(default="",pattern="^(?:"+NUM+")?$")
    high:str = Field(default="",pattern="^(?:"+NUM+")?$")
    page:int = Field(ge=1,le=5)

    @model_validator(mode="after")
    def valid(self):
        if self.name not in TESTS or self.unit not in TESTS[self.name][1]:
            raise ValueError("Unsupported measurement")
        if bool(self.low)!=bool(self.high) or (self.low and Decimal(self.low)>=Decimal(self.high)):
            raise ValueError("Supply both limits in order or leave both blank")
        return self

    def result(self):
        flag="No interval"
        if self.low:
            flag=("Low" if Decimal(self.value)<Decimal(self.low) else
                  "High" if Decimal(self.value)>Decimal(self.high) else "In range")
        return {**self.model_dump(),"flag":flag}

class Review(BaseModel):
    lab:str=Field(min_length=1,max_length=80)
    results:list[Reading]=Field(min_length=1,max_length=30)

def parse(text, page):
    for line in text.splitlines():
        line=" ".join(line.replace("µ","u").replace("μ","u").split())
        for name,(aliases,units) in TESTS.items():
            pattern=rf"(?:{aliases})\s*[:|]?\s*({NUM})\s*({'|'.join(units)})(?:\s+[HL])?(?:\s+[\[(]?\s*({NUM})\s*[-–—]\s*({NUM})\s*[\])]?)?"
            m=re.fullmatch(pattern,line,re.I)
            if m:
                val,unit,low,high=m.groups("")
                unit=next(u for u in units if u.lower()==unit.lower())
                if low and Decimal(low)>=Decimal(high):
                    low=high=""
                yield Reading(name=name,value=val,unit=unit,low=low,high=high,page=page).result()
                break

def scan(image):
    if image.width*image.height>16_000_000:
        raise ValueError("Large image")
    gray=ImageOps.autocontrast(ImageOps.exif_transpose(image).convert("L"))
    gray.thumbnail((2400,3000))
    images=[]
    for target in (0,1150,1550,2000):
        ratio=min(3,target/gray.width,3000/gray.height) if target else 1
        size=tuple(max(1,round(x*ratio)) for x in gray.size)
        if size in [item.size for item in images]:
            continue
        images.append(gray if size==gray.size else gray.resize(size,Image.Resampling.LANCZOS))
    if len(images)<2:
        images.append(gray.resize(tuple(max(1,x*2//3) for x in gray.size)))
    payload=[]
    for im in images:
        buf=io.BytesIO()
        im.save(buf,"PNG")
        payload.append(base64.b64encode(buf.getvalue()).decode())
    proc=subprocess.run(["node",str(ROOT/"ocr.cjs")],input=json.dumps(payload).encode(),
                        capture_output=True,timeout=65,check=True)
    passes=json.loads(proc.stdout)
    from layout import detect
    tables=[detect(r.pop("tsv",""),TESTS,NUM) for r in passes]
    return {**passes[0],"alternates":[r["text"] for r in passes[1:]],"tables":tables}

def reconcile(page,number):
    primary=list(parse(page["text"],number))
    if "alternates" not in page:
        yield from primary
        return
    passes=[primary]+[list(parse(t,number)) for t in page["alternates"]]
    for rows,detected in zip(passes,page.get("tables",[])):
        for row in parse("\n".join(detected),number):
            if row not in rows:rows.append(row)
    for key in dict.fromkeys((r["name"],r["unit"]) for rows in passes for r in rows):
        candidates=[[r for r in rows if (r["name"],r["unit"])==key] for rows in passes]
        for i in range(max(map(len,candidates))):
            seen=[rows[i] for rows in candidates if i<len(rows)]
            row=seen[0].copy()
            risky=any("." not in r["value"] and "." in r["low"]+r["high"] for r in seen)
            if len(seen)<2 or risky or any(r!=row for r in seen) or any(len(rows)>1 for rows in candidates):
                row.update(value="",low="",high="",flag="Check original",disputed=True)
            yield row

def extract(data,mime):
    pages=[]
    if mime=="application/pdf":
        with pymupdf.open(stream=data,filetype="pdf") as pdf:
            if pdf.needs_pass or not 1<=len(pdf)<=5:
                raise ValueError("Provide one to five unencrypted pages")
            for page in pdf:
                text=page.get_text(sort=True).strip()
                if text and (list(parse(text,1)) or not page.get_images()):
                    pages.append(dict(text=text,confidence=None))
                else:
                    scale=min(3,2400/max(page.rect.width,page.rect.height))
                    pix=page.get_pixmap(matrix=pymupdf.Matrix(scale,scale),colorspace=pymupdf.csGRAY)
                    pages.append(scan(Image.frombytes("L",(pix.width,pix.height),pix.samples)))
    else:
        with Image.open(io.BytesIO(data)) as image:
            pages.append(scan(image))
    results=[]
    for i,page in enumerate(pages,1):
        page["text"]=page["text"][:12000]
        results.extend(reconcile(page,i))
        page.pop("alternates",None)
        if "tables" in page:
            page["tableRows"]=max(map(len,page.pop("tables")),default=0)
    return dict(pages=pages,results=results[:30],lab="")

def chart_labs(db,pid):
    rows=db.execute("""SELECT r.id,r.day,r.title,r.verified,l.payload,r.uploaded_at,r.source,r.mime FROM records r
        JOIN labs l ON l.record=r.id WHERE r.patient=? ORDER BY r.day DESC,r.id DESC""",(pid,))
    return [dict(id=r[0],day=r[1],title=r[2],verified=r[3],uploaded_at=r[5],source=r[6],mime=r[7],**json.loads(r[4])) for r in rows]



def render_page(data,mime,page):
    if mime=="application/pdf":
        with pymupdf.open(stream=data,filetype="pdf") as doc:
            if doc.needs_pass or not 1<=page<=len(doc):
                raise ValueError("Missing page")
            source=doc[page-1]
            scale=min(3,1800/max(source.rect.width,source.rect.height))
            return source.get_pixmap(matrix=pymupdf.Matrix(scale,scale),alpha=False).tobytes("png")
    if page!=1:
        raise ValueError("Missing page")
    with Image.open(io.BytesIO(data)) as image:
        if image.width*image.height>16000000:
            raise ValueError("Image too large")
        view=ImageOps.exif_transpose(image)
        view.thumbnail((1800,1800))
        output=io.BytesIO()
        view.convert("RGB").save(output,"PNG")
        return output.getvalue()
