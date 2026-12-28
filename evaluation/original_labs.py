"""Conservative parser for English lab rows. Reference intervals come from the report."""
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
    "HbA1c": (r"hba1c|a1c", ["%","mmol/mol"]),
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

def ocr(image):
    if image.width*image.height>16_000_000:
        raise ValueError("Large image")
    image=ImageOps.exif_transpose(image).convert("L")
    image.thumbnail((2400,3000))
    stream=io.BytesIO()
    ImageOps.autocontrast(image).save(stream,"PNG")
    proc=subprocess.run(["node",str(ROOT/"ocr.cjs")],input=stream.getvalue(),
                        capture_output=True,timeout=30,check=True)
    return json.loads(proc.stdout)

def scan(image):
    first=ocr(image)
    second=ocr(image.resize((max(1,image.width*2//3),max(1,image.height*2//3))))
    return {**first,"alternate":second["text"][:12000]}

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
        alternate=list(parse(page.get("alternate",""),i))
        for row in parse(page["text"],i):
            if "alternate" in page:
                decimal_risk="." not in row["value"] and "." in row["low"]+row["high"]
                if row not in alternate or decimal_risk:
                    row.update(value="",low="",high="",flag="Check original",disputed=True)
            results.append(row)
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
