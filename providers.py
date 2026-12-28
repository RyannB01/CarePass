"""Persistent facility directory, staff accounts and bilateral workplace invitations."""
import json, re, secrets, unicodedata
from pathlib import Path
from fastapi import HTTPException

def setup(db):
    db.executescript("""
    CREATE TABLE IF NOT EXISTS facilities(
      id TEXT PRIMARY KEY, name TEXT NOT NULL, kind TEXT NOT NULL, location TEXT NOT NULL,
      canonical TEXT UNIQUE NOT NULL);
    CREATE TABLE IF NOT EXISTS accounts(
      email TEXT PRIMARY KEY, role TEXT NOT NULL, facility TEXT REFERENCES facilities(id),
      example INTEGER DEFAULT 0, UNIQUE(role,facility));
    CREATE TABLE IF NOT EXISTS memberships(
      doctor TEXT REFERENCES accounts(email), facility TEXT REFERENCES facilities(id),
      status TEXT CHECK(status IN ('Invited','Active')), PRIMARY KEY(doctor,facility));
    """)
    db.execute("BEGIN IMMEDIATE")
    if not db.execute("SELECT 1 FROM accounts").fetchone():
        db.execute("INSERT INTO accounts VALUES('mira@example.com','Personal',NULL,1)")
        examples=json.loads(Path(__file__).with_name('facilities.json').read_text(encoding='utf-8-sig'))
        for key,item in examples.items():
            kind=item["kind"]
            db.execute("INSERT INTO facilities VALUES(?,?,?,?,?)",(key,item["name"],kind,"",item["name"].casefold()))
            for role in item["roles"]:
                email=f"{role.lower()}@{key}.example"
                db.execute("INSERT INTO accounts VALUES(?,?,?,1)",(email,role,None if role=="Doctor" else key))
                if role=="Doctor":
                    db.execute("INSERT INTO memberships VALUES(?,?,'Active')",(email,key))
    if "issuer" not in {r[1] for r in db.execute("PRAGMA table_info(lab_orders)")}:
        db.execute("ALTER TABLE lab_orders ADD COLUMN issuer TEXT")
        db.execute("""UPDATE lab_orders SET issuer=(SELECT id FROM facilities
                    WHERE lab_orders.doctor='doctor@'||id||'.example')""")

def address(value):
    value=value.strip().lower()
    if len(value)>254 or not re.fullmatch(r"[a-z0-9_+.-]+@[a-z0-9.-]+\.[a-z]{2,}",value) or ".." in value:
        raise HTTPException(422,"Enter a valid email.")
    return value

def directory(db):
    items={}
    for r in db.execute("SELECT * FROM facilities ORDER BY name COLLATE NOCASE"):
        items[r["id"]]=dict(name=r["name"],kind=r["kind"],roles=[] if r["kind"]=="Lab" else ["Clinic","Doctor"])
    for r in db.execute("SELECT facility FROM accounts WHERE role='Lab'"):
        items[r[0]]["roles"].append("Lab")
    return items

def register(db,email,kind,name,location,save=False):
    name,location=[" ".join(unicodedata.normalize("NFKC",v).split()) for v in (name,location)]
    if not (2<=len(name)<=80 and 2<=len(location)<=60):
        raise HTTPException(422,"Enter the facility name and its city or branch.")
    label=f"{name} / {location}"
    if db.execute("SELECT 1 FROM accounts WHERE email=?",(email,)).fetchone():
        raise HTTPException(409,"That email already has an account. Sign in or use another work email.")
    if db.execute("SELECT 1 FROM facilities WHERE canonical IN (?,?)",(name.casefold(),label.casefold())).fetchone():
        raise HTTPException(409,"This facility and branch are already registered.")
    if save:
        key=secrets.token_hex(12)
        db.execute("INSERT INTO facilities VALUES(?,?,?,?,?)",(key,label,kind,location,label.casefold()))
        db.execute("INSERT INTO accounts(email,role,facility) VALUES(?,?,?)",(email,"Lab" if kind=="Lab" else "Clinic",key))

def active(db,email,site):
    return db.execute("SELECT 1 FROM memberships WHERE doctor=? AND facility=? AND status='Active'",(email,site)).fetchone()

def workspace(db,email,role,site):
    result=dict(actor=role,email=email,site=site,facilities=directory(db),members=[])
    if role=="Doctor":
        result["members"]=[dict(r) for r in db.execute("SELECT facility,status FROM memberships WHERE doctor=? ORDER BY facility",(email,))]
    elif role=="Clinic":
        result["members"]=[dict(r) for r in db.execute("SELECT doctor,status FROM memberships WHERE facility=? ORDER BY doctor",(site,))]
    return result

def change(db,email,role,site,action,target):
    if role=="Clinic" and action in ("invite","remove"):
        doctor=address(target)
        if action=="invite":
            db.execute("INSERT OR IGNORE INTO accounts(email,role) VALUES(?,'Doctor')",(doctor,))
            if not db.execute("SELECT 1 FROM accounts WHERE email=? AND role='Doctor'",(doctor,)).fetchone():
                raise HTTPException(409,"Use the doctor's individual email, separate from facility accounts.")
            if not db.execute("INSERT OR IGNORE INTO memberships VALUES(?,?,'Invited')",(doctor,site)).rowcount:
                raise HTTPException(409,"This doctor is already invited or active.")
        else:
            db.execute("DELETE FROM memberships WHERE doctor=? AND facility=?",(doctor,site))
    elif role=="Doctor" and action in ("accept","decline"):
        sql="UPDATE memberships SET status='Active'" if action=="accept" else "DELETE FROM memberships"
        if not db.execute(sql+" WHERE doctor=? AND facility=? AND status='Invited'",(email,target)).rowcount:
            raise HTTPException(409,"This invitation is no longer pending.")
    else:
        raise HTTPException(403,"This account cannot change that membership.")
