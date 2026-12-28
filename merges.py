"""Two-party dependent reconciliation. All mutations run inside BEGIN IMMEDIATE."""
import hashlib
import json
import time
from fastapi import HTTPException
from providers import address

def setup(db):
    db.execute("""CREATE TABLE IF NOT EXISTS merges(
        id INTEGER PRIMARY KEY, a INTEGER NOT NULL,b INTEGER, sender TEXT NOT NULL, recipient TEXT NOT NULL,
        state TEXT NOT NULL, version TEXT, first_ok INTEGER DEFAULT 0, second_ok INTEGER DEFAULT 0,
        created INTEGER NOT NULL, summary TEXT)""")
    if "qr_target" not in {r[1] for r in db.execute("PRAGMA table_info(merges)")}:
        db.execute("ALTER TABLE merges ADD COLUMN qr_target INTEGER")
    if "baseline" not in {r[1] for r in db.execute("PRAGMA table_info(merges)")}:
        db.execute("ALTER TABLE merges ADD COLUMN baseline TEXT")
    db.execute("""CREATE TABLE IF NOT EXISTS merge_records(
        mid INTEGER, rid INTEGER, digest TEXT, PRIMARY KEY(mid,rid))""")
    db.execute("""CREATE TABLE IF NOT EXISTS merge_orders(
        mid INTEGER, oid TEXT, PRIMARY KEY(mid,oid))""")
    db.execute("""CREATE TABLE IF NOT EXISTS reversal_votes(
        mid INTEGER PRIMARY KEY, revision INTEGER NOT NULL, approver TEXT,
        chart TEXT, assignments TEXT)""")
    db.execute("""CREATE TABLE IF NOT EXISTS merge_events(
        mid INTEGER, actor TEXT, action TEXT, at TEXT DEFAULT CURRENT_TIMESTAMP)""")

def active(db,pid):
    return db.execute("SELECT * FROM merges WHERE state='Merged' AND (a=? OR b=?)",(pid,pid)).fetchone()

def canonical(db,pid):
    row=active(db,pid)
    return row["a"] if row else pid

def event(db,m,email,text):
    db.execute("INSERT INTO merge_events(mid,actor,action) VALUES(?,?,?)",(m["id"],email,text))
    for pid in (m["a"],m["b"]):
        if pid:
            db.execute("INSERT INTO history(patient,event) VALUES(?,?)",(pid,f"Profile merge #{m['id']} / {text}"))

def eligible(db,pid,email):
    p=db.execute("SELECT * FROM patients WHERE id=? AND owner=? AND relation!='Self'",(pid,email)).fetchone()
    if not p or active(db,pid):
        raise HTTPException(403,"Choose a dependent you registered who is not already merged.")
    if db.execute("SELECT 1 FROM family_links WHERE patient=?",(pid,)).fetchone():
        raise HTTPException(409,"Resolve pending invitations and existing co-guardian access before merging. The combined chart must be private to the two approving guardians.")
    return p

def request(db,email,pid,target,qr_target=None):
    eligible(db,pid,email)
    if qr_target:
        row=db.execute("SELECT owner FROM patients WHERE id=? AND relation!='Self'",(qr_target,)).fetchone()
        if not row or target or active(db,qr_target):
            raise HTTPException(422,"Use the QR code of the separate dependent profile.")
        target=row[0]
    else:
        target=address(target)
    if target==email or not db.execute("SELECT 1 FROM patients WHERE owner=? AND relation='Self'",(target,)).fetchone():
        raise HTTPException(422,"Use the other guardian's registered patient email.")
    if db.execute("SELECT 1 FROM merges WHERE a=? AND recipient=? AND state IN ('Requested','Review')",(pid,target)).fetchone():
        raise HTTPException(409,"A request is already pending.")
    mid=db.execute("INSERT INTO merges(a,sender,recipient,state,created,qr_target) VALUES(?,?,?,'Requested',?,?)",
                   (pid,email,target,int(time.time()),qr_target)).lastrowid
    m=db.execute("SELECT * FROM merges WHERE id=?",(mid,)).fetchone()
    event(db,m,email,"Requested")
    return mid

def preview(db,a,b):
    people=[]
    fingerprint=[]
    duplicates={}
    studies={}
    allergies=set()
    for pid in (a,b):
        person=dict(db.execute("SELECT id,name,dob,gender,blood FROM patients WHERE id=?",(pid,)).fetchone())
        counts={}
        for r in db.execute("""SELECT id,kind,title,day,source,verified,digest,mime FROM records
                              WHERE patient=? ORDER BY id""",(pid,)):
            fingerprint.append(tuple(r))
            kind=r["kind"]
            if kind=="Allergy":
                allergies.add(r["title"].strip().casefold().rstrip(".") in ("no known allergies","none","nka","no allergies"))
            counts[kind]=counts.get(kind,0)+1
            if r["digest"]:duplicates.setdefault(r["digest"],[]).append(r["id"])
            if kind in ("Chest X-ray","Bone X-ray","CT","MRI","Ultrasound"):
                studies.setdefault((kind,r["day"]),[]).append(r["id"])
        for sql in ("SELECT id,state,due,record,tests,issuer,lab FROM lab_orders WHERE patient=? ORDER BY id",
                    "SELECT d.* FROM decisions d JOIN records r ON r.id=d.record WHERE r.patient=? ORDER BY d.rowid",
                    "SELECT l.* FROM labs l JOIN records r ON r.id=l.record WHERE r.patient=? ORDER BY r.id",
                    "SELECT x.* FROM projections x JOIN records r ON r.id=x.record WHERE r.patient=? ORDER BY r.id"):
            fingerprint.extend(tuple(r) for r in db.execute(sql,(pid,)))
        person["counts"]=counts
        person["orders"]=db.execute("SELECT count(*) FROM lab_orders WHERE patient=? AND state='Open' AND due>?",(pid,time.time())).fetchone()[0]
        people.append(person)
    conflicts=[k for k in ("name","dob","gender","blood") if people[0][k]!=people[1][k]]
    if len(allergies)>1:conflicts.append("allergy history")
    result=dict(people=people,conflicts=conflicts,duplicates=[v for v in duplicates.values() if len(v)>1],
                studies=[v for v in studies.values() if len(v)>1])
    result["version"]=hashlib.sha256(json.dumps([result,fingerprint]).encode()).hexdigest()
    return result

def pending(db,email):
    items=[]
    for m in db.execute("""SELECT * FROM merges WHERE (sender=? OR recipient=?)
        AND state IN ('Requested','Review','Merged') ORDER BY id DESC""",(email,email)):
        incoming=m["recipient"]==email
        item=dict(id=m["id"],incoming=incoming,email=m["sender"] if incoming else m["recipient"],
                  state=m["state"],primary=m["a"],secondary=m["b"])
        if m["qr_target"]:
            item["target"]=m["qr_target"]
            if not incoming:item["email"]="Requested by QR code"
        if m["state"]=="Review":
            item["preview"]=preview(db,m["a"],m["b"])
            item["approved"]=bool(m["version"]==item["preview"]["version"] and m["second_ok" if incoming else "first_ok"])
        if m["state"]=="Merged":
            import disputes
            item["dispute"]=disputes.family_info(db,m)
            item["preview"]=json.loads(m["summary"])
            vote=db.execute("SELECT * FROM reversal_votes WHERE mid=?",(m["id"],)).fetchone()
            item["revision"]=vote["revision"] if vote else 0
            if vote and vote["approver"]:
                current=preview(db,m["a"],m["b"])["version"]
                item["reversal"]="stale" if current!=vote["chart"] else "waiting" if vote["approver"]==email else "review"
        items.append(item)
    return items

def move(db,m,summary):
    mid,a,b=m["id"],m["a"],m["b"]
    baseline={table:[r[0] for r in db.execute("SELECT id FROM "+table+" WHERE patient=?",(a,))]
              for table in ("records","lab_orders")}
    db.execute("UPDATE merges SET baseline=? WHERE id=?",(json.dumps(baseline),mid))
    db.execute("INSERT INTO merge_records SELECT ?,id,digest FROM records WHERE patient=?",(mid,b))
    db.execute("INSERT INTO merge_orders SELECT ?,id FROM lab_orders WHERE patient=?",(mid,b))
    # The unique index is per chart. Keep the original digest in the provenance table.
    db.execute("UPDATE records SET digest=NULL WHERE patient=? AND digest IN (SELECT digest FROM records WHERE patient=?)",(b,a))
    db.execute("UPDATE records SET patient=? WHERE patient=?",(a,b))
    db.execute("UPDATE lab_orders SET patient=? WHERE patient=?",(a,b))
    db.execute("UPDATE merges SET state='Merged',summary=? WHERE id=?",(json.dumps(summary),mid))
    if "blood" in summary["conflicts"]:
        db.execute("UPDATE patients SET blood='Unknown' WHERE id=?",(a,))
    for other in db.execute("""SELECT * FROM merges WHERE state IN ('Requested','Review')
                              AND (a IN (?,?) OR b IN (?,?))""",(a,b,a,b)).fetchall():
        db.execute("UPDATE merges SET state='Closed' WHERE id=?",(other["id"],))
        event(db,other,"system","Superseded")

def reversal_plan(db,m,email):
    mid,a,b=m["id"],m["a"],m["b"]
    baseline=json.loads(m["baseline"] or "{}")
    original=set(baseline.get("records",[]))
    original.update(r[0] for r in db.execute("SELECT rid FROM merge_records WHERE mid=?",(mid,)))
    previous=set(baseline.get("lab_orders",[]))
    previous.update(r[0] for r in db.execute("SELECT oid FROM merge_orders WHERE mid=?",(mid,)))
    orders=db.execute("""SELECT o.id,o.record,o.tests,o.state,o.created,f.name AS lab FROM lab_orders o
        LEFT JOIN accounts x ON x.email=o.lab LEFT JOIN facilities f ON f.id=x.facility
        WHERE o.patient=? ORDER BY o.id""",(a,)).fetchall()
    linked={o["record"]:o for o in orders if o["record"] is not None}
    items=[]
    for row in db.execute("""SELECT id,title,kind,day,source,mime,verified,uploaded_at FROM records
                             WHERE patient=? ORDER BY id""",(a,)):
        rid=row["id"]
        if rid in original:continue
        item=dict(row,key=f"record-{rid}")
        if rid in linked:
            item.update(order=linked[rid]["id"],lab=linked[rid]["lab"])
        items.append(item)
    for o in orders:
        if o["record"] is not None or o["id"] in previous:continue
        items.append(dict(key="order-"+o["id"],order=o["id"],title=", ".join(json.loads(o["tests"])),
                          source=o["lab"],kind="Lab order",state=o["state"],created=o["created"]))
    signature=preview(db,a,b)["version"]
    vote=db.execute("SELECT * FROM reversal_votes WHERE mid=?",(mid,)).fetchone()
    revision=vote["revision"] if vote else 0
    version=hashlib.sha256(json.dumps([mid,revision,signature,items]).encode()).hexdigest()
    plan=dict(items=items,version=version,legacy=m["baseline"] is None,revision=revision,chart=signature)
    if vote and vote["approver"] and vote["chart"]==signature:
        plan.update(proposal=json.loads(vote["assignments"]),mine=vote["approver"]==email)
    return plan

def reverse(db,m,version,assignments,email,withdraw=False):
    mid,a,b=m["id"],m["a"],m["b"]
    plan=reversal_plan(db,m,email)
    if plan["version"]!=version:
        raise HTTPException(409,"The chart or proposal changed. Refresh the reversal review.")
    revision=plan["revision"]
    if withdraw:
        if "proposal" not in plan:raise HTTPException(409,"No current proposal.")
        db.execute("UPDATE reversal_votes SET revision=revision+1,approver=NULL,chart=NULL,assignments=NULL WHERE mid=?",(mid,))
        event(db,m,email,f"Reversal proposal {revision} "+("withdrawn" if plan["mine"] else "declined"))
        return False
    try:
        choices=json.loads(assignments)
    except (ValueError,RecursionError):
        raise HTTPException(422,"Invalid record assignments.")
    if (not isinstance(choices,dict) or set(choices)!={i["key"] for i in plan["items"]}
        or any(type(v) is not int or v not in (a,b) for v in choices.values())):
        raise HTTPException(422,"Assign every listed item to one of these two profiles.")
    # A revision has exactly one prior signer. A different plan starts a new vote.
    if choices!=plan.get("proposal"):
        revision+=1
        db.execute("INSERT OR REPLACE INTO reversal_votes(mid,revision,approver,chart,assignments) VALUES(?,?,?,?,?)",
                   (mid,revision,email,plan["chart"],json.dumps(choices,sort_keys=True)))
        db.execute("INSERT INTO merge_events(mid,actor,action) VALUES(?,?,?)",
                   (mid,email,json.dumps(dict(revision=revision,assignments=choices,version=version))))
        event(db,m,email,f"Reversal proposal {revision} approved by first guardian")
        return False
    if plan["mine"]:
        raise HTTPException(409,"The other guardian must approve this proposal.")
    event(db,m,email,f"Reversal proposal {revision} approved by second guardian")
    return separate(db,m,plan,choices,email)

def separate(db,m,plan,choices,email):
    mid,a,b=m["id"],m["a"],m["b"]
    version=plan["version"]
    # Restore both originals first. New results follow the guardian's selected
    # destination together with their order, including results of earlier orders.
    db.execute("""UPDATE records SET patient=?,digest=(SELECT digest FROM merge_records
        WHERE mid=? AND rid=records.id) WHERE id IN (SELECT rid FROM merge_records WHERE mid=?)""",(b,mid,mid))
    db.execute("UPDATE lab_orders SET patient=? WHERE id IN (SELECT oid FROM merge_orders WHERE mid=?)",(b,mid))
    for item in plan["items"]:
        dest=choices[item["key"]]
        if "id" in item:
            db.execute("UPDATE records SET patient=? WHERE id=?",(dest,item["id"]))
        if "order" in item:
            db.execute("UPDATE lab_orders SET patient=? WHERE id=?",(dest,item["order"]))
        db.execute("INSERT INTO history(patient,event) VALUES(?,?)",
                   (dest,f"Merge #{mid} reversed / assigned {item['key']} to this profile"))
    db.execute("INSERT INTO merge_events(mid,actor,action) VALUES(?,?,?)",
               (mid,email,json.dumps(dict(assignments=choices,version=version))))
    original=json.loads(m["summary"])["people"][0]
    db.execute("UPDATE patients SET blood=? WHERE id=?",(original["blood"],a))
    db.execute("UPDATE merges SET state='Reversed' WHERE id=?",(mid,))
    return True

def change(db,email,mid,action,child,version,assignments="{}"):
    m=db.execute("SELECT * FROM merges WHERE id=? AND (sender=? OR recipient=?)",(mid,email,email)).fetchone()
    if not m:raise HTTPException(404,"Request unavailable.")
    state=m["state"]
    incoming=email==m["recipient"]
    if action=="cancel" and state in ("Requested","Review"):
        db.execute("UPDATE merges SET state='Closed' WHERE id=?",(mid,))
        event(db,m,email,"Declined or withdrawn")
    elif action=="pair" and incoming and state=="Requested":
        eligible(db,m["a"],m["sender"])
        if m["qr_target"] and child!=m["qr_target"]:
            raise HTTPException(409,"Select the profile shown on the scanned QR code.")
        eligible(db,child,email)
        db.execute("UPDATE merges SET b=?,state='Review' WHERE id=?",(child,mid))
        event(db,dict(m,b=child),email,"Preview shared")
    elif action=="approve" and state=="Review":
        eligible(db,m["a"],m["sender"])
        eligible(db,m["b"],m["recipient"])
        summary=preview(db,m["a"],m["b"])
        if version!=summary["version"]:raise HTTPException(409,"Chart changed. Refresh requests and review both profiles again.")
        if "dob" in summary["conflicts"]:raise HTTPException(409,"Birth dates differ. Resolve identity before merging.")
        first,second=(m["first_ok"],m["second_ok"]) if version==m["version"] else (0,0)
        first,second=(first,1) if incoming else (1,second)
        db.execute("UPDATE merges SET version=?,first_ok=?,second_ok=? WHERE id=?",(version,first,second,mid))
        event(db,m,email,"Preview approved")
        if not (first and second):return
        move(db,m,summary)
        event(db,m,email,"Merged")
    elif action in ("reverse","withdraw") and state=="Merged":
        if not reverse(db,m,version,assignments,email,withdraw=action=="withdraw"):return
        event(db,m,email,"Reversed")
    else:raise HTTPException(409,"Action unavailable. Refresh requests.")
    if action in ("reverse","approve"):
        db.execute("DELETE FROM access WHERE patient IN (?,?)",(m["a"],m["b"]))
        return (m["a"],m["b"])
