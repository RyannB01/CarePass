"""Time-limited hospital mediation for synthetic dependent profiles."""
import json
import time
from fastapi import HTTPException
import merges
from providers import address

ROLE = "Hospital admin"
WAIT = 14*86400
WINDOW = 7*86400

def setup(db):
    db.execute("""CREATE TABLE IF NOT EXISTS reviewers(
        email TEXT PRIMARY KEY, facility TEXT NOT NULL UNIQUE, enabled INTEGER NOT NULL)""")
    db.execute("""CREATE TABLE IF NOT EXISTS disputes(
        id INTEGER PRIMARY KEY, mid INTEGER, revision INTEGER, version TEXT,
        facility TEXT, reviewer TEXT, requester TEXT, reason TEXT, note TEXT,
        selected TEXT, opened INTEGER, expires INTEGER, status TEXT, advice TEXT, recommendations TEXT)""")
    if "deadline" not in {r[1] for r in db.execute("PRAGMA table_info(disputes)")}:
        db.execute("ALTER TABLE disputes ADD COLUMN deadline INTEGER")
    db.execute("""CREATE TABLE IF NOT EXISTS case_log(
        id INTEGER PRIMARY KEY, cid INTEGER NOT NULL, at TEXT DEFAULT CURRENT_TIMESTAMP,
        actor TEXT NOT NULL, action TEXT NOT NULL, details TEXT NOT NULL)""")
    for verb in ("UPDATE","DELETE"):
        db.execute(f"""CREATE TRIGGER IF NOT EXISTS immutable_case_{verb} BEFORE {verb} ON case_log
            BEGIN SELECT RAISE(ABORT,'Case history is append only'); END""")
    previous = db.execute("SELECT sql FROM sqlite_master WHERE type='trigger' AND name='track_case_actions'").fetchone()
    if previous and "Superseded" not in previous[0]:
        db.execute("DROP TRIGGER track_case_actions")
    db.execute("""CREATE TRIGGER IF NOT EXISTS track_case_actions AFTER INSERT ON merge_events
        BEGIN INSERT INTO case_log(cid,actor,action,details)
        SELECT id,NEW.actor,'Merge activity',NEW.action FROM disputes WHERE mid=NEW.mid AND status='Open'
        AND NEW.action NOT LIKE '{%' AND expires>CAST(strftime('%s','now') AS INTEGER);
        UPDATE disputes SET status='Superseded' WHERE mid=NEW.mid AND status='Open'
        AND (NEW.action LIKE 'Reversal proposal %' OR NEW.action='Reversed');
        END""")
    db.execute("CREATE INDEX IF NOT EXISTS case_merge ON disputes(mid,id)")
    if not db.execute("SELECT 1 FROM reviewers WHERE facility='city'").fetchone():
        if db.execute("SELECT 1 FROM facilities WHERE id='city' AND kind='Hospital'").fetchone():
            db.execute("INSERT OR IGNORE INTO accounts VALUES('admin@city.example',?,'city',1)",(ROLE,))
            db.execute("""INSERT OR IGNORE INTO reviewers SELECT email,facility,1 FROM accounts
                WHERE role=? AND facility='city' AND example=1""",(ROLE,))

def provision(db,site,email,enabled):
    # Local operator only. No registration or workplace endpoint can grant this role.
    email=address(email)
    if not db.execute("SELECT 1 FROM facilities WHERE id=? AND kind='Hospital'",(site,)).fetchone():
        raise ValueError("Choose a hospital ID.")
    db.execute("INSERT OR IGNORE INTO accounts VALUES(?,?,?,0)",(email,ROLE,site))
    if not db.execute("SELECT 1 FROM accounts WHERE email=? AND role=? AND facility=?",(email,ROLE,site)).fetchone():
        raise ValueError("Email or hospital already assigned.")
    db.execute("INSERT OR REPLACE INTO reviewers VALUES(?,?,?)",(email,site,int(enabled)))
    if not enabled:
        for row in db.execute("SELECT id FROM disputes WHERE reviewer=? AND status='Open'",(email,)):
            log(db,row[0],"operator","Reviewer disabled",reviewer=email)
        db.execute("UPDATE disputes SET status='Closed' WHERE reviewer=? AND status='Open'",(email,))

def log(db,cid,actor,action,**details):
    db.execute("INSERT INTO case_log(cid,actor,action,details) VALUES(?,?,?,?)",
               (cid,actor,action,json.dumps(details,sort_keys=True)))

def directory(db):
    return {r[0]:dict(name=r[1],reviewer=r[2]) for r in db.execute("""SELECT f.id,f.name,v.email
        FROM facilities f JOIN reviewers v ON v.facility=f.id JOIN accounts a ON a.email=v.email
        WHERE v.enabled=1 AND f.kind='Hospital' AND a.facility=f.id AND a.role=?""",(ROLE,))}

def require(db,user):
    _,email,role,site,_=user
    if role!=ROLE or directory(db).get(site,{}).get("reviewer")!=email:
        raise HTTPException(403,"A verified hospital reviewer is required.")
    return email

def guardian(db,mid,email):
    m=db.execute("SELECT * FROM merges WHERE id=? AND state='Merged' AND (sender=? OR recipient=?)",(mid,email,email)).fetchone()
    if not m:raise HTTPException(404,"Merged profile unavailable.")
    return m

def state(db,d,m,plan=None):
    if d["status"] in ("Closed","Final","Superseded"):return d["status"]
    if not m or m["state"]!="Merged":return "Superseded"
    if d["status"]=="Open" and d["expires"]<=time.time():return "Expired"
    if plan is None:plan=merges.reversal_plan(db,m,m["sender"])
    if d["version"]!=plan["version"]:return "Superseded"
    return d["status"]

def family_info(db,m):
    d=db.execute("SELECT * FROM disputes WHERE mid=? ORDER BY id DESC LIMIT 1",(m["id"],)).fetchone()
    if not d:return None
    status=state(db,d,m)
    name=db.execute("SELECT name FROM facilities WHERE id=?",(d["facility"],)).fetchone()[0]
    return dict(id=d["id"],deadline=d["deadline"],status=status,hospital=name,expires=d["expires"],reason=d["reason"],
                note=d["note"],advice=d["advice"],suggestions=json.loads(d["recommendations"] or "{}"),
                selected=json.loads(d["selected"]),version=d["version"])

def parse(value,kind):
    try:
        obj=json.loads(value)
    except (ValueError,RecursionError):
        raise HTTPException(422,"Invalid review information.")
    if not isinstance(obj,kind):raise HTTPException(422,"Check the review details.")
    return obj

def open_case(db,email,mid,site,version,reason,note,selected,escalate=False):
    m=guardian(db,mid,email)
    plan=merges.reversal_plan(db,m,email)
    if plan["revision"]==0 or plan["version"]!=version:
        raise HTTPException(409,"Review the current reversal proposal first.")
    if reason=="No response" and not plan.get("mine"):
        raise HTTPException(409,"Only the guardian waiting for a response can report non-response.")
    prior=family_info(db,m)
    if prior and prior["status"]=="Open":raise HTTPException(409,"A review is already open.")
    target=directory(db).get(site)
    if not target:raise HTTPException(422,"Choose a verified hospital.")
    keys=parse(selected,list)
    allowed={i["key"] for i in plan["items"]}
    if (allowed and not keys) or any(not isinstance(k,str) or k not in allowed for k in keys) or len(set(keys))!=len(keys):
        raise HTTPException(422,"Select the disputed items only.")
    if not note.strip():raise HTTPException(422,"Describe the disagreement.")
    if escalate:
        if reason!="No response" or not plan.get("mine") or set(keys)!=allowed:
            raise HTTPException(422,"Final review needs a waiting proposal and all items.")
        if plan["legacy"]:raise HTTPException(409,"Older merges require both guardians.")
        if contested(db,m,email):raise HTTPException(409,"An objection was recorded. Both guardians must agree.")
    now=int(time.time())
    cid=db.execute("""INSERT INTO disputes(mid,revision,version,facility,reviewer,requester,reason,note,selected,opened,expires,status)
        VALUES(?,?,?,?,?,?,?,?,?,?,?,'Open')""",(mid,plan["revision"],version,site,target["reviewer"],email,
        reason,note.strip(),json.dumps(keys),now,now+WINDOW+(WAIT if escalate else 0))).lastrowid
    log(db,cid,email,"Sharing consent and request",hospital=site,reviewer=target["reviewer"],reason=reason,
        note=note.strip(),revision=plan["revision"],version=version,selected=keys,expires=now+WINDOW+(WAIT if escalate else 0))
    if escalate:
        deadline=now+WAIT
        db.execute("UPDATE disputes SET deadline=? WHERE id=?",(deadline,cid))
        recipient=m["recipient"] if email==m["sender"] else m["sender"]
        log(db,cid,"system","In-app notice posted",recipient=recipient,posted=now,deadline=deadline,
            proposal=plan["proposal"],profiles=[m["a"],m["b"]],policy="14 days then 7 days for a hospital decision")
        merges.event(db,m,email,f"Case #{cid}: final review notice posted. Respond in Family within 14 days.")
    merges.event(db,m,email,f"Hospital review #{cid} requested at {target['name']}")
    return cid

def close(db,email,mid,cid):
    m=guardian(db,mid,email)
    if not db.execute("UPDATE disputes SET status='Closed' WHERE id=? AND mid=? AND status='Open'",(cid,mid)).rowcount:
        raise HTTPException(409,"Review no longer open.")
    log(db,cid,email,"Hospital review withdrawn")
    merges.event(db,m,email,f"Hospital review #{cid} withdrawn")

def case(db,user,cid):
    email=require(db,user)
    d=db.execute("SELECT * FROM disputes WHERE id=? AND reviewer=? AND facility=? AND status='Open'",(cid,email,user[3])).fetchone()
    if not d:raise HTTPException(404,"Review unavailable.")
    m=db.execute("SELECT * FROM merges WHERE id=? AND state='Merged'",(d["mid"],)).fetchone()
    plan=merges.reversal_plan(db,m,email) if m else None
    if state(db,d,m,plan)!="Open":raise HTTPException(409,"This review expired or the chart changed.")
    keys=json.loads(d["selected"])
    items=[dict(i,proposed=plan.get("proposal",{}).get(i["key"])) for i in plan["items"] if i["key"] in keys]
    return d,m,items

def queue(db,user):
    email=require(db,user)
    results=[]
    for d in db.execute("SELECT * FROM disputes WHERE reviewer=? AND facility=? AND status='Open' ORDER BY id",(email,user[3])):
        m=db.execute("SELECT * FROM merges WHERE id=?",(d["mid"],)).fetchone()
        if state(db,d,m)=="Open":
            results.append(dict(id=d["id"],reason=d["reason"],deadline=d["deadline"],expires=d["expires"],count=len(json.loads(d["selected"]))))
    return results

def review(db,user,cid):
    d,m,items=case(db,user,cid)
    for item in items:
        if "id" in item:
            item["decisions"]=[dict(r) for r in db.execute("SELECT note,facility,at FROM decisions WHERE record=? ORDER BY rowid",(item["id"],))]
    merges.event(db,m,user[1],f"Hospital review #{cid} opened")
    profiles=[{k:p[k] for k in ("id","name","dob")} for p in json.loads(m["summary"])["people"]]
    return dict(id=cid,deadline=d["deadline"],serverTime=int(time.time()),items=items,people=profiles,note=d["note"],reason=d["reason"],expires=d["expires"])

def recommend(db,user,cid,advice,recommendations):
    d,m,items=case(db,user,cid)
    suggestions=parse(recommendations,dict)
    if not advice.strip() or set(suggestions)!={i["key"] for i in items} or any(
            v is not None and (type(v) is not int or v not in (m["a"],m["b"])) for v in suggestions.values()):
        raise HTTPException(422,"Provide a rationale and review each disputed item.")
    db.execute("UPDATE disputes SET status='Reviewed',advice=?,recommendations=? WHERE id=?",
               (advice.strip(),json.dumps(suggestions),cid))
    log(db,cid,user[1],"Recommendation issued",advice=advice,suggestions=suggestions)
    merges.event(db,m,user[1],f"Hospital review #{cid} recommendation issued")

def contested(db,m,requester):
    other=m["recipient"] if requester==m["sender"] else m["sender"]
    return db.execute("""SELECT 1 FROM merge_events WHERE mid=? AND actor=? AND
        (action LIKE 'Reversal proposal % declined' OR action LIKE 'Hospital review % withdrawn'
         OR action LIKE 'Reversal proposal % approved by first guardian')""",(m["id"],other)).fetchone()

def finalize(db,user,cid,assignments,evidence,rationale,outreach,confirmed):
    d,m,items=case(db,user,cid)
    deadline=d["deadline"]
    if d["reason"]!="No response" or not deadline or time.time()<deadline:
        raise HTTPException(409,"Final decision unavailable. The full notice period must pass.")
    plan=merges.reversal_plan(db,m,d["requester"])
    if (not plan.get("mine") or plan["legacy"] or contested(db,m,d["requester"]) or
        len(items)!=len(plan["items"]) or deadline<d["opened"]+WAIT):
        raise HTTPException(409,"This case needs both guardians' approval.")
    choices=parse(assignments,dict)
    refs=parse(evidence,dict)
    keys={i["key"] for i in items}
    if (not confirmed or set(choices)!=keys or set(refs)!=keys or
        any(type(v) is not int or v not in (m["a"],m["b"]) for v in choices.values()) or
        any(not isinstance(v,str) or not 12<=len(v.strip())<=1000 for v in refs.values()) or
        len(rationale.strip())<30 or len(outreach.strip())<15):
        raise HTTPException(422,"Document contact attempts, identity evidence, rationale and a source for every assignment.")
    if not db.execute("SELECT 1 FROM case_log WHERE cid=? AND actor=? AND action='Merge activity' AND details=?",
                      (cid,user[1],f"Hospital review #{cid} opened")).fetchone():
        raise HTTPException(409,"Open the evidence before making a decision.")
    for item in items:
        if item.get("mime") and not db.execute("SELECT 1 FROM case_log WHERE cid=? AND actor=? AND details=?",
                (cid,user[1],f"Hospital review #{cid} viewed attachment #{item['id']}")).fetchone():
            raise HTTPException(409,"Open each supporting attachment before finalizing.")
    grants=[dict(r) for r in db.execute("SELECT * FROM access WHERE patient IN (?,?)",(m["a"],m["b"]))]
    merges.separate(db,m,plan,choices,user[1])
    db.execute("DELETE FROM access WHERE patient IN (?,?)",(m["a"],m["b"]))
    db.execute("UPDATE disputes SET status='Final',advice=?,recommendations=? WHERE id=?",
               (rationale.strip(),json.dumps(choices),cid))
    log(db,cid,user[1],"Final hospital decision",hospital=d["facility"],deadline=deadline,decided=int(time.time()),
        plan=plan["version"],proposal=plan["proposal"],assignments=choices,sources=refs,items=items,
        outreach=outreach.strip(),rationale=rationale.strip(),revokedGrants=grants,attested=True,
        originalRecords=[dict(r) for r in db.execute("SELECT id,patient,digest FROM records WHERE patient IN (?,?)",(m["a"],m["b"]))],
        orders=[dict(r) for r in db.execute("SELECT id,patient,record FROM lab_orders WHERE patient IN (?,?)",(m["a"],m["b"]))])
    merges.event(db,m,user[1],f"Case #{cid}: {user[4]} separated the charts after non-response. Clinic access ended.")
    return m["a"],m["b"]

def audit(db,user,cid=None):
    email=require(db,user)
    if cid is None:
        rows=[]
        for row in db.execute("SELECT * FROM disputes WHERE facility=? AND reviewer=? ORDER BY id DESC",(user[3],email)):
            m=db.execute("SELECT * FROM merges WHERE id=?",(row["mid"],)).fetchone()
            rows.append(dict(id=row["id"],opened=row["opened"],deadline=row["deadline"],expires=row["expires"],status=state(db,row,m)))
        return rows
    d=db.execute("SELECT * FROM disputes WHERE id=? AND facility=? AND reviewer=?",(cid,user[3],email)).fetchone()
    if not d:raise HTTPException(404,"Case unavailable.")
    log(db,cid,email,"Audit log opened")
    return dict(case=cid,entries=[dict(r) for r in db.execute("SELECT * FROM case_log WHERE cid=? ORDER BY id",(cid,))])

if __name__=="__main__":
    import argparse
    from records import database,setup as init
    parser=argparse.ArgumentParser(description="Local demo operator. Verify staff independently before granting access.")
    parser.add_argument("action",choices=["enable","disable","list"])
    parser.add_argument("site",nargs="?")
    parser.add_argument("email",nargs="?")
    args=parser.parse_args()
    init()
    with database() as db:
        if args.action=="list":
            for row in db.execute("SELECT id,name FROM facilities WHERE kind='Hospital'"):print(*row)
        elif args.email and args.site:provision(db,args.site,args.email,args.action=="enable")
        else:parser.error("Provide hospital ID and admin email.")
