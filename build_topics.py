"""Rebuild the offline health topic snapshot from MedlinePlus.gov public summary XML."""
import io
import json
import re
import sys
import urllib.request
import zipfile
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from pathlib import Path

URL="https://medlineplus.gov/xml/mplus_topics_compressed_2026-12-12.zip"

class Summary(HTMLParser):
    def __init__(self):
        super().__init__()
        self.blocks=[]
        self.buffer=[]

    def handle_data(self,data):
        self.buffer.append(data)

    def handle_starttag(self,tag,attrs):
        if tag in ("p","li","h2","h3","h4","br"):
            self.flush("p")

    def handle_endtag(self,tag):
        if tag in ("p","li","h2","h3","h4"):
            self.flush(tag)

    def flush(self,tag):
        text=" ".join("".join(self.buffer).split())
        if text:
            self.blocks.append((tag,text))
        self.buffer=[]

def excerpt(lines):
    text=" ".join(lines)
    if len(text)<=520:
        return text
    sentences=re.split(r'(?<=[.?!])\s+',text)
    kept=[]
    for sentence in sentences:
        if len(" ".join(kept+[sentence]))>520:
            break
        kept.append(sentence)
    return " ".join(kept) or sentences[0]

def sections(html):
    parser=Summary()
    parser.feed(html)
    parser.flush("p")
    key="overview"
    parts={"overview":[]}
    for tag,line in parser.blocks:
        if tag.startswith("h"):
            if not parts["overview"]:
                key="overview"
            elif "symptom" in line.lower() or "signs of" in line.lower():
                key="symptoms"
            elif "caus" in line.lower():
                key="causes"
            elif parts["overview"]:
                key=None
        elif key:
            if tag=="li" and line[-1] not in ".!?":
                line+="."
            parts.setdefault(key,[]).append(line)
    return {k:excerpt(v) for k,v in parts.items() if v}

def build(raw):
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        root=ET.fromstring(z.read("mplus_topics_2026-12-12.xml"))
    topics=[]
    for item in root:
        if item.get("language")!="English" or not item.findtext("full-summary"):
            continue
        desc=sections(item.findtext("full-summary"))
        if not desc.get("overview"):
            continue
        assert item.get("url").startswith("https://medlineplus.gov/")
        aliases=[a.text.strip() for a in item.findall("also-called") if a.text]
        topics.append(dict(name=item.get("title"),url=item.get("url"),aliases=aliases,**desc))
    if len(topics)<1000:
        raise ValueError("Incomplete topic export")
    Path(__file__).with_name("topics.json").write_text(json.dumps(dict(source=URL,date="2026-12-12",
        topics=topics),ensure_ascii=False,indent=1),encoding="utf8")
    print(len(topics),"topics",sum("symptoms" in r for r in topics),"symptom sections")

if __name__=="__main__":
    build(Path(sys.argv[1]).read_bytes() if len(sys.argv)>1 else urllib.request.urlopen(URL,timeout=90).read())
