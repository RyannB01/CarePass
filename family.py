"""Patient profiles and directional, revocable family links."""
from datetime import date
import unicodedata
import merges
from fastapi import HTTPException
from providers import address

def setup(db, examples):
    db.execute("""CREATE TABLE IF NOT EXISTS patients(
        id INTEGER PRIMARY KEY AUTOINCREMENT, owner TEXT NOT NULL REFERENCES accounts(email),
        name TEXT NOT NULL, dob TEXT NOT NULL, gender TEXT NOT NULL, blood TEXT NOT NULL,
        relation TEXT NOT NULL, contact TEXT DEFAULT '', address TEXT DEFAULT '')""")
    db.execute("CREATE UNIQUE INDEX IF NOT EXISTS patient_self ON patients(owner) WHERE relation='Self'")
    db.execute("""CREATE TABLE IF NOT EXISTS family_links(
        id INTEGER PRIMARY KEY AUTOINCREMENT, viewer TEXT NOT NULL REFERENCES accounts(email),
        patient INTEGER NOT NULL REFERENCES patients(id), relation TEXT NOT NULL,
        status TEXT NOT NULL CHECK(status IN ('Pending','Active')), UNIQUE(viewer,patient))""")
    for p in examples:
        db.execute("""INSERT OR IGNORE INTO patients(id,owner,name,dob,gender,blood,relation)
            VALUES(:id,'mira@example.com',:name,:dob,:gender,:blood,:relation)""",p)

def own(db,email):
    r=db.execute("SELECT id FROM patients WHERE owner=? AND relation='Self'",(email,)).fetchone()
    if not r:raise HTTPException(403,"A patient account is required.")
    return r[0]

def patient(db,pid):
    row=db.execute("SELECT id,name,dob,gender,blood,relation,contact FROM patients WHERE id=?",(pid,)).fetchone()
    if not row:raise HTTPException(404,"Unknown profile.")
    return dict(row)

def allowed(db,email,pid,write=False):
    m=merges.active(db,pid)
    if m:
        if pid==m["a"] and email in (m["sender"],m["recipient"]):return True
        raise HTTPException(404,"Profile unavailable.")
    row=db.execute("""SELECT p.owner,p.relation FROM patients p LEFT JOIN family_links l
        ON l.patient=p.id AND l.viewer=? AND l.status='Active'
        WHERE p.id=? AND (p.owner=? OR l.id IS NOT NULL)""",(email,pid,email)).fetchone()
    if not row:raise HTTPException(404,"Profile unavailable.")
    # Only guardian invitations can target a dependent. Adult links target Self.
    manage=row["owner"]==email or row["relation"]!="Self"
    if write and not manage:raise HTTPException(403,"This profile is read-only.")
    return manage

def profiles(db,email):
    rows=[dict(r) for r in db.execute("""SELECT p.id,p.name,p.dob,p.gender,p.blood,
        coalesce(l.relation,p.relation) AS relation,p.owner<>? AS linked,
        (p.relation<>'Self' AND l.id IS NULL) AS canInvite
        FROM patients p LEFT JOIN family_links l ON l.patient=p.id AND l.viewer=? AND l.status='Active'
        WHERE p.owner=? OR l.id IS NOT NULL ORDER BY p.id""",(email,email,email))]
    for p in rows:
        m=merges.active(db,p["id"])
        if not m:continue
        if p["id"]==m["b"]:
            p.update(patient(db,m["a"]))
            p.pop("contact",None)
            p["linked"]=1
        p.update(canInvite=0,merged=m["id"])
    return rows

def links(db,email):
    own(db,email)
    items=[]
    for row in db.execute("""SELECT l.id,l.patient,l.status,l.viewer,l.relation,p.owner,p.name,p.relation AS kind
        FROM family_links l JOIN patients p ON p.id=l.patient
        WHERE l.viewer=? OR p.owner=? ORDER BY l.id DESC""",(email,email)):
        guardian=row["kind"]!="Self"
        recipient=row["viewer"]==email
        items.append(dict(id=row["id"],status=row["status"],relation=row["relation"],
            incoming=recipient if guardian else not recipient,
            email=row["owner"] if recipient else row["viewer"],
            guardian=guardian,childId=row["patient"] if guardian else None,child=row["name"] if guardian else None))
    return items

def invite_guardian(db,email,pid,target):
    own(db,email)
    child=db.execute("SELECT relation FROM patients WHERE id=? AND owner=? AND relation<>'Self'",(pid,email)).fetchone()
    if not child or merges.active(db,pid):raise HTTPException(403,"Only the original guardian may invite another parent.")
    target=address(target)
    if target==email:raise HTTPException(409,"You already manage this profile.")
    if not db.execute("SELECT 1 FROM patients WHERE owner=? AND relation='Self'",(target,)).fetchone():
        raise HTTPException(404,"Ask the other parent to register a patient account first.")
    if not db.execute("""INSERT OR IGNORE INTO family_links(viewer,patient,relation,status)
            VALUES(?,?,?,'Pending')""",(target,pid,child[0])).rowcount:
        raise HTTPException(409,"This parent has already been invited or has access.")
    return "Co-guardian invited"

def clean(value):
    return " ".join(unicodedata.normalize("NFKC",value).split())

def possible_matches(db,email,name,dob):
    # Never disclose the presence of children in unrelated households.
    key=clean(name).casefold()
    return [p["id"] for p in profiles(db,email)
            if clean(p["name"]).casefold()==key and p["dob"]==dob]

def create(db,email,name,dob,gender,blood,contact,location,relation,reviewed=""):
    name=clean(name)
    if not name or not any(c.isalpha() for c in name) or not date(1900,1,1)<=dob<=date.today():
        raise HTTPException(422,"Enter a name and a valid date of birth.")
    if relation=="Self":
        if db.execute("SELECT 1 FROM accounts WHERE email=?",(email,)).fetchone():
            raise HTTPException(409,"This account already exists. Sign in again.")
        db.execute("INSERT INTO accounts(email,role) VALUES(?,'Personal')",(email,))
    else:
        own(db,email)
        # BEGIN IMMEDIATE serializes registrations. A retry after creation sees a new ID.
        matches=possible_matches(db,email,name,dob.isoformat())
        if matches and reviewed!=",".join(map(str,matches)):
            raise HTTPException(409,dict(code="review_dependent",matches=matches))
        if not matches and reviewed:
            raise HTTPException(409,"Your family profiles changed. Review the details again.")
    return db.execute("""INSERT INTO patients(owner,name,dob,gender,blood,relation,contact,address)
        VALUES(?,?,?,?,?,?,?,?)""",(email,name,dob.isoformat(),gender,blood,relation,clean(contact),clean(location))).lastrowid

def request_link(db,email,target,relation):
    own(db,email)
    target=address(target)
    if email==target:raise HTTPException(409,"This is your own account.")
    row=db.execute("SELECT id FROM patients WHERE owner=? AND relation='Self'",(target,)).fetchone()
    if not row:raise HTTPException(404,"No patient account found. Ask them to register first.")
    if not db.execute("""INSERT OR IGNORE INTO family_links(viewer,patient,relation,status)
        VALUES(?,?,?,'Pending')""",(email,row[0],relation)).rowcount:
        raise HTTPException(409,"This account is already linked or has a pending request.")
    return row[0],"Family access requested"

def change(db,email,lid,action):
    link=db.execute("SELECT * FROM family_links WHERE id=?",(lid,)).fetchone()
    if not link:raise HTTPException(404,"Request no longer available.")
    own(db,email)
    profile=db.execute("SELECT owner,relation FROM patients WHERE id=?",(link["patient"],)).fetchone()
    guardian=profile["relation"]!="Self"
    owner=profile["owner"]==email
    viewer=link["viewer"]==email
    valid=()
    if link["status"]=="Pending":
        approver=viewer if guardian else owner
        sender=owner if guardian else viewer
        if approver:valid=("accept","decline")
        elif sender:valid=("cancel",)
    elif owner or viewer:
        valid=("unlink",)
    if action not in valid:raise HTTPException(403,"This action is unavailable.")
    if action=="accept":
        # The invitation references an exact patient ID and cannot create a patient.
        db.execute("UPDATE family_links SET status='Active' WHERE id=?",(lid,))
    else:
        db.execute("DELETE FROM family_links WHERE id=?",(lid,))
    if guardian:
        return link["patient"],{"accept":"Co-guardian accepted","decline":"Co-guardian declined",
            "cancel":"Co-guardian invitation withdrawn","unlink":"Co-guardian access ended"}[action]
    return link["patient"],{"accept":"Family read access approved","decline":"Family request declined",
        "cancel":"Family request withdrawn","unlink":"Family read access ended"}[action]
