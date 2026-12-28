"""Local, synthetic-only classroom demonstration."""
import hashlib, json, logging
from labs import TESTS, Review, extract, chart_labs
import orders
import comparison
import evidence as overview
import emergency
import knowledge
import secrets
import time
from datetime import date
from typing import Literal
from fastapi import FastAPI, HTTPException, Request, Response, Form, UploadFile
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware
from records import pdf_pages, database, setup, kinds, evidence

app = FastAPI()
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1","localhost","testserver"])
import dashboard
setup()
dashboard.seed()
sessions, codes = {}, {}
import providers, family, merges, disputes

def current(req):
    session=sessions.get(req.cookies.get("session"))
    if not session or session[0]<=time.time():
        raise HTTPException(401,"Sign in again.")
    return session

def identity(request):
    return current(request)[1]

def actor(req):
    return current(req)[2]

def workplace(req):
    return current(req)[3]

def organisation(req):
    return current(req)[4]

IMAGES=["Chest X-ray","Bone X-ray","CT","MRI","Ultrasound"]
ALLOWED={"Personal":["Allergy","Medication","Other","Lab report",*IMAGES],
         "Doctor":["Condition","Allergy","Procedure","Medication","Other"],
         "Clinic":["Procedure",*IMAGES],"Lab":["Lab report"]}
Role = Literal["Family","Clinic"]

@app.middleware("http")
async def local(request, call_next):
    if request.method == "POST" and request.headers.get("X-Demo") != "1":
        return Response(status_code=403)
    result = await call_next(request)
    result.headers["Cache-Control"]="no-store"
    result.headers["X-Content-Type-Options"]="nosniff"
    return result

@app.get("/api/directory")
def directory(request:Request):
    current(request)
    with database() as db:
        return providers.directory(db)

@app.get("/api/examples")
def examples():
    with database() as db:
        return [dict(r) for r in db.execute("""
            SELECT a.email,a.role,f.name AS facility FROM accounts a
            LEFT JOIN memberships m ON m.rowid=(
                SELECT min(rowid) FROM memberships WHERE doctor=a.email AND status='Active')
            LEFT JOIN facilities f ON f.id=coalesce(a.facility,m.facility)
            WHERE a.example=1 AND (a.role='Personal' OR EXISTS (SELECT 1 FROM accounts seed WHERE seed.facility=f.id AND seed.example=1)) ORDER BY a.rowid""")]

def challenge(response,email,registration=None):
    token=secrets.token_urlsafe()
    otp=f"{secrets.randbelow(1000000):06d}"
    codes[token]=(otp,time.time()+120,email,registration)
    response.set_cookie("challenge",token,httponly=True,samesite="strict")
    return {"demoCode":otp}

@app.post("/api/register")
def register(response:Response,email:str=Form(),kind:Literal["Hospital","Clinic","Lab"]=Form(),
             name:str=Form(max_length=80),location:str=Form(max_length=60)):
    email=providers.address(email)
    with database() as db:
        providers.register(db,email,kind,name,location)
    return challenge(response,email,(kind,name,location))

@app.post("/api/code")
def code(response:Response,email:str=Form()):
    return challenge(response,providers.address(email))

def issue(request,response,info,expiry):
    old=request.cookies.get("session")
    if old:
        overview.reset(session=old)
        sessions.pop(old,None)
    token=secrets.token_urlsafe()
    site=info["site"]
    label=info["facilities"][site]["name"] if site else "Family" if info["actor"]=="Personal" else ""
    sessions[token]=(expiry,info["email"],info["actor"],site,label)
    response.set_cookie("session",token,httponly=True,samesite="strict",max_age=max(1,int(expiry-time.time())))
    return info

@app.post("/api/login")
def login(request:Request,response:Response,otp:str=Form()):
    value,expiry,email,registration=codes.pop(request.cookies.get("challenge"),("",0,"",None))
    if expiry<=time.time() or otp!=value:
        raise HTTPException(401,"Invalid or expired code. Request another code.")
    with database() as db:
        db.execute("BEGIN IMMEDIATE")
        if registration:providers.register(db,email,*registration,save=True)
        account=db.execute("SELECT role,facility FROM accounts WHERE email=?",(email,)).fetchone()
        role,site=account if account else ("Setup",None)
        if role=="Doctor":
            active=db.execute("SELECT facility FROM memberships WHERE doctor=? AND status='Active'",(email,)).fetchall()
            site=active[0][0] if len(active)==1 else None
        info=providers.workspace(db,email,role,site)
        if role=="Personal":
            info["profile"]=db.execute("SELECT min(id) FROM patients WHERE owner=?",(email,)).fetchone()[0]
    return issue(request,response,info,time.time()+3600)

@app.get("/api/workplaces")
def workplaces(request:Request):
    _,email,role,site,_=current(request)
    with database() as db:
        if role=="Doctor" and not providers.active(db,email,site):site=None
        return providers.workspace(db,email,role,site)

@app.post("/api/workplaces")
def manage(request:Request,response:Response,action:str=Form(),target:str=Form(max_length=254)):
    expiry,email,role,site,_=current(request)
    with database() as db:
        db.execute("BEGIN IMMEDIATE")
        if action=="switch":
            if role!="Doctor" or not providers.active(db,email,target):
                raise HTTPException(403,"Choose an active workplace.")
            site=target
        else:
            providers.change(db,email,role,site,action,target)
            if role=="Doctor" and not providers.active(db,email,site):site=None
        info=providers.workspace(db,email,role,site)
    return issue(request,response,info,expiry) if action=="switch" else info

@app.post("/api/logout")
def logout(request:Request,response:Response):
    overview.reset(session=request.cookies.get("session"))
    sessions.pop(request.cookies.get("session"),None)
    response.delete_cookie("session")
    return True



def check(req,db,pid,role,*,intake=False):
    who=actor(req)
    if who in ("Lab",disputes.ROLE) or (role=="Family")!=(who=="Personal") or (not intake and who=="Clinic"):
        raise HTTPException(403,"This account does not have access to that action.")
    if who=="Setup":raise HTTPException(403,"Complete your profile first.")
    if role=="Family":family.allowed(db,identity(req),pid)
    site=workplace(req)
    if who=="Doctor" and not providers.active(db,identity(req),site):
        raise HTTPException(403,"Select an active workplace before opening a profile.")
    grant=db.execute("SELECT max(expires) FROM access WHERE patient=? AND (? IS NULL OR facility=?)",(pid,site,site)).fetchone()
    until=grant[0] if grant and grant[0] and grant[0]>time.time() else 0
    if role=="Clinic" and not until:
        raise HTTPException(403,"No active access. Check the CarePass ID and ask the family to approve your facility.")
    return until

def audit(db,pid,event):
    db.execute("INSERT INTO history(patient,event) VALUES(?,?)",(pid,event))

@app.post("/api/family/profile")
def create_profile(request:Request,response:Response,name:str=Form(max_length=100),dob:date=Form(),
        gender:Literal["Female","Male","Other","Prefer not to say"]=Form(),
        blood:Literal["Unknown","A+","A-","B+","B-","AB+","AB-","O+","O-"]=Form("Unknown"),
        contact:str=Form("",max_length=120),location:str=Form("",max_length=240),
        relation:Literal["Self","Child","Dependent"]=Form("Self"),guardian:bool=Form(False),reviewed:str=Form("",max_length=1000)):
    expiry,email,role,_,_=current(request)
    if relation=="Self" and role!="Setup":raise HTTPException(403,"Sign in with a new patient email first.")
    if relation!="Self" and (role!="Personal" or not guardian):
        raise HTTPException(403,"Confirm that you manage this dependent and they have no existing account.")
    with database() as db:
        db.execute("BEGIN IMMEDIATE")
        pid=family.create(db,email,name,dob,gender,blood,contact,location,relation,reviewed)
        audit(db,pid,"Patient registered" if relation=="Self" else "Guardian created dependent profile")
        if reviewed and relation!="Self":audit(db,pid,"Guardian confirmed a distinct dependent after a possible match")
        info=providers.workspace(db,email,"Personal",None)
        info["profile"]=pid
    return issue(request,response,info,expiry) if relation=="Self" else info

@app.get("/api/family")
def family_state(request:Request):
    email=identity(request)
    with database() as db:
        return dict(home=family.own(db,email),people=family.profiles(db,email),links=family.links(db,email),merges=merges.pending(db,email))

@app.post("/api/family/merge")
def start_merge(request:Request,patient:int=Form(gt=0),email:str=Form("",max_length=254),qr_target:int|None=Form(None,gt=0)):
    with database() as db:
        db.execute("BEGIN IMMEDIATE")
        return {"id":merges.request(db,identity(request),patient,email,qr_target)}

@app.post("/api/family/merge/{mid}")
def update_merge(request:Request,mid:int,action:Literal["pair","approve","review","reverse","withdraw","cancel"]=Form(),
                 child:int=Form(0),version:str=Form("",max_length=64),assignments:str=Form("{}")):
    with database() as db:
        db.execute("BEGIN IMMEDIATE")
        if action=="review":
            email=identity(request)
            m=db.execute("SELECT * FROM merges WHERE id=? AND state='Merged' AND (sender=? OR recipient=?)",
                         (mid,email,email)).fetchone()
            if not m:raise HTTPException(404,"Merged profile unavailable.")
            plan=merges.reversal_plan(db,m,email)
            plan["hospitals"]={k:v["name"] for k,v in disputes.directory(db).items()}
            return plan
        changed=merges.change(db,identity(request),mid,action,child,version,assignments)
    if changed:
        for pid in changed:overview.reset(pid=pid)
        return {"open":changed[0] if action=="approve" else None,"changed":True}
    return {"changed":False}

@app.post("/api/family/dispute/{mid}")
def raise_dispute(request:Request,mid:int,site:str=Form(),version:str=Form(max_length=64),
                  reason:Literal["Disagreement","No response"]=Form(),note:str=Form(max_length=1000),
                  selected:str=Form(),consent:bool=Form(False),escalate:bool=Form(False)):
    if not consent:raise HTTPException(422,"Confirm the limited sharing request.")
    with database() as db:
        db.execute("BEGIN IMMEDIATE")
        return {"id":disputes.open_case(db,identity(request),mid,site,version,reason,note,selected,escalate)}

@app.post("/api/family/dispute/{mid}/{cid}/close")
def withdraw_dispute(request:Request,mid:int,cid:int):
    with database() as db:
        db.execute("BEGIN IMMEDIATE")
        disputes.close(db,identity(request),mid,cid)
        return True

@app.get("/api/disputes")
def dispute_queue(request:Request):
    with database() as db:return disputes.queue(db,current(request))

@app.get("/api/disputes/audit")
def admin_history(request:Request,cid:int|None=None):
    with database() as db:
        db.execute("BEGIN IMMEDIATE")
        return disputes.audit(db,current(request),cid)

@app.post("/api/disputes/{cid}/final")
def final_decision(request:Request,cid:int,assignments:str=Form(),evidence:str=Form(),
                   rationale:str=Form(max_length=1500),outreach:str=Form(max_length=1000),confirmed:bool=Form(False)):
    with database() as db:
        db.execute("BEGIN IMMEDIATE")
        user=current(request)
        disputes.require(db,user)
        try:
            changed=disputes.finalize(db,user,cid,assignments,evidence,rationale,outreach,confirmed)
        except HTTPException as exc:
            if db.execute("SELECT 1 FROM disputes WHERE id=? AND reviewer=?",(cid,user[1])).fetchone():
                disputes.log(db,cid,user[1],"Final decision rejected",reason=exc.detail)
                db.commit()
            raise
    for pid in changed:overview.reset(pid=pid)
    return True

@app.get("/api/disputes/{cid}")
def inspect_dispute(request:Request,cid:int):
    with database() as db:
        db.execute("BEGIN IMMEDIATE")
        return disputes.review(db,current(request),cid)

@app.get("/api/disputes/{cid}/file/{rid}")
def dispute_file(request:Request,cid:int,rid:int):
    with database() as db:
        db.execute("BEGIN IMMEDIATE")
        d,m,items=disputes.case(db,current(request),cid)
        if not any(i.get("id")==rid for i in items):raise HTTPException(404,"Attachment unavailable.")
        row=db.execute("SELECT attachment,mime FROM records WHERE id=? AND patient=?",(rid,m["a"])).fetchone()
        if not row or not row[0]:raise HTTPException(404,"Attachment unavailable.")
        merges.event(db,m,identity(request),f"Hospital review #{cid} viewed attachment #{rid}")
        return Response(row[0],media_type=row[1],headers={"Content-Disposition":"inline"})

@app.post("/api/disputes/{cid}/recommend")
def mediate(request:Request,cid:int,advice:str=Form(max_length=1500),recommendations:str=Form()):
    with database() as db:
        db.execute("BEGIN IMMEDIATE")
        disputes.recommend(db,current(request),cid,advice,recommendations)
        return True

@app.post("/api/family/guardian")
def invite_guardian(request:Request,patient:int=Form(gt=0),email:str=Form(max_length=254)):
    with database() as db:
        db.execute("BEGIN IMMEDIATE")
        event=family.invite_guardian(db,identity(request),patient,email)
        audit(db,patient,event)
        return True

@app.post("/api/family/link")
def link_request(request:Request,email:str=Form(max_length=254),
                 relation:Literal["Parent","Spouse","Child","Sibling","Other"]=Form()):
    with database() as db:
        db.execute("BEGIN IMMEDIATE")
        pid,event=family.request_link(db,identity(request),email,relation)
        audit(db,pid,event)
        return True

@app.post("/api/family/link/{lid}")
def update_link(request:Request,lid:int,action:Literal["accept","decline","cancel","unlink"]=Form()):
    with database() as db:
        db.execute("BEGIN IMMEDIATE")
        pid,event=family.change(db,identity(request),lid,action)
        audit(db,pid,event)
        return True

@app.post("/api/{pid}/share")
def share(pid:int,request:Request,allow:bool=Form(),facility:str=Form()):
    with database() as db:
        check(request,db,pid,"Family")
        family.allowed(db,identity(request),pid,write=True)
        info=providers.directory(db).get(facility)
        if not info or "Doctor" not in info["roles"]:raise HTTPException(422,"Choose a hospital or clinic.")
        name=info["name"]

        if not allow:
            cancelled=db.execute("UPDATE lab_orders SET state='Cancelled' WHERE patient=? AND state='Open' AND due>? AND issuer=?",(pid,time.time(),facility)).rowcount
            if cancelled:audit(db,pid,f"Family cancelled {cancelled} open lab order(s)")
        db.execute("REPLACE INTO access(patient,facility,expires) VALUES (?,?,?)",(pid,facility,int(time.time())+900 if allow else 0))
        overview.reset(pid=pid)
        audit(db,pid,f"Family granted 15 minutes to {name}" if allow else f"Family revoked access for {name}")

def grant_key(request,db,pid,role="Clinic"):
    return overview.scope(pid,request.cookies.get("session"),check(request,db,pid,role))

def recheck(request,db,pid,key):
    if key!=grant_key(request,db,pid):
        raise HTTPException(403,"Consent changed. Reopen the chart.")

@app.get("/api/{pid}/emergency")
def emergency_view(pid:int,request:Request,highlights:bool=False):
    with database() as db:
        key=grant_key(request,db,pid)
        brief=emergency.compose(overview.build(db,key),family.patient(db,pid))
        if highlights:
            result=emergency.handoff(brief)
            recheck(request,db,pid,key)
            current=emergency.compose(overview.build(db,key),family.patient(db,pid))
            if emergency.candidates(brief)!=emergency.candidates(current):
                raise HTTPException(409,"Sources changed. Refresh the summary.")
            return result
        recheck(request,db,pid,key)
        audit(db,pid,"Clinic opened emergency summary")
        return brief

@app.get("/api/{pid}/evidence")
def evidence_view(pid:int,request:Request):
    with database() as db:
        key=grant_key(request,db,pid)
        result=overview.build(db,key)
        recheck(request,db,pid,key)
        audit(db,pid,"Clinic opened combined evidence")
        return result

@app.post("/api/{pid}/orders")
def order_tests(pid:int,request:Request,tests:list[str]=Form(),destination:str=Form()):
    with database() as db:
        db.execute("BEGIN IMMEDIATE")
        check(request,db,pid,"Clinic")
        lab=db.execute("SELECT email FROM accounts WHERE role='Lab' AND facility=?",(destination,)).fetchone()
        if not lab:raise HTTPException(422,"Choose a registered lab.")
        oid=orders.create(db,pid,tests,identity(request),lab[0],workplace(request))
        name=providers.directory(db)[destination]["name"]
        audit(db,pid,f"{organisation(request)} doctor ordered {', '.join(tests)} for {name} / {oid[:8]}")

        return {"id":oid}

@app.post("/api/{pid}/orders/{oid}/cancel")
def cancel_order(pid:int,oid:str,request:Request):
    with database() as db:
        db.execute("BEGIN IMMEDIATE")
        who=actor(request)
        check(request,db,pid,"Family" if who=="Personal" else "Clinic")
        if who=="Personal":family.allowed(db,identity(request),pid,write=True)
        if who=="Doctor" and not db.execute("SELECT 1 FROM lab_orders WHERE id=? AND patient=? AND doctor=? AND issuer=?",(oid,pid,identity(request),workplace(request))).fetchone():
            raise HTTPException(403,"Only the ordering doctor or family may cancel.")
        if not db.execute("UPDATE lab_orders SET state='Cancelled' WHERE id=? AND patient=? AND state='Open' AND due>?",(oid,pid,time.time())).rowcount:
            raise HTTPException(409,"This order is no longer open.")
        audit(db,pid,f"{who} cancelled lab order {oid[:8]}")
        return True

def lab_identity(request):
    if actor(request)!="Lab":raise HTTPException(403,"Lab account required.")
    return sessions[request.cookies["session"]][1]

@app.get("/api/{pid}/lab-inbox")
def lab_inbox(pid:int,request:Request):
    lab=lab_identity(request)
    with database() as db:
        original=pid
        pid=merges.canonical(db,pid)
        pending=orders.list_for(db,pid,lab)
        if original!=pid:
            mid=merges.active(db,pid)["id"]
            pending=[o for o in pending if db.execute("SELECT 1 FROM merge_orders WHERE mid=? AND oid=?",(mid,o["id"])).fetchone()]
        if pending:audit(db,pid,organisation(request)+" lab checked open orders")
        return dict(orders=pending,profile=pid if pending else original)

@app.get("/api/{pid}/access-status")
def access_status(pid:int,request:Request):
    with database() as db:
        return dict(actor=actor(request),facility=organisation(request),until=check(request,db,pid,"Clinic",intake=True))

@app.get("/api/{pid}/{role}/chart")
def chart(pid:int,role:Role,request:Request):
    with database() as db:
        pid=merges.canonical(db,pid)
        until=check(request,db,pid,role,intake=True)
        who=actor(request)
        merged=merges.active(db,pid)
        meta=dict(profile=pid,facilities=providers.directory(db),actor=who,facility=organisation(request),kinds=ALLOWED[who],until=until,uploadOnly=who in ("Clinic","Lab"))
        if role=="Family":
            if family.allowed(db,identity(request),pid):
                meta["details"]=dict(db.execute("SELECT contact,address FROM patients WHERE id=?",(pid,)).fetchone())
            meta.update(merges=merges.pending(db,identity(request)),readOnly="details" not in meta,links=family.links(db,identity(request)),
                        home=family.own(db,identity(request)))
        if meta["uploadOnly"]:
            patient=family.patient(db,pid)
            audit(db,pid,organisation(request)+" opened upload form")
            return dict(**meta,people=[dict(id=pid,name=patient["name"],dob=patient["dob"])])
        if merged:
            meta["mergeInfo"]=json.loads(merged["summary"])
        rows=db.execute("""SELECT id,kind,title,day,source,verified,mime,site,side,view,uploaded_at,page_count FROM records
            LEFT JOIN projections ON projections.record=records.id
            WHERE patient=? ORDER BY day DESC,id DESC""",(pid,)).fetchall()
        audit(db,pid,("Linked family member" if meta.get("readOnly") else organisation(request))+" opened chart")
        events=db.execute("SELECT at,event FROM history WHERE patient IN (?,?) ORDER BY rowid DESC LIMIT 50",(pid,merged["b"] if merged else pid)).fetchall()
        if merged:
            origins={r[0] for r in db.execute("SELECT rid FROM merge_records WHERE mid=? UNION SELECT record FROM lab_orders WHERE id IN (SELECT oid FROM merge_orders WHERE mid=?)",(merged["id"],merged["id"]))}
            groups={rid:"duplicate-"+str(ids[0]) for ids in meta["mergeInfo"]["duplicates"] for rid in ids}
            rows=[dict(r,origin=merged["b"] if r["id"] in origins else pid,sameEntry=groups.get(r["id"])) for r in rows]
        notes=db.execute("""SELECT record,note,at,facility,marker IS NOT NULL AS sample FROM decisions
            JOIN records ON records.id=record WHERE patient=? ORDER BY decisions.rowid DESC""",(pid,)).fetchall()
        grants={r[0]:r[1] for r in db.execute("SELECT facility,expires FROM access WHERE patient=? AND expires>?",(pid,time.time()))} if who=="Personal" else {}
        return dict(grants=grants,orders=orders.list_for(db,pid,issuer=workplace(request),doctor=identity(request) if who=="Doctor" else None),notes=notes,people=family.profiles(db,identity(request)) if role=="Family" else [family.patient(db,pid)],rows=rows,**meta,
                    labs=chart_labs(db,pid),units={k:v[1] for k,v in TESTS.items()},events=events,conflict=evidence(rows))

@app.post("/api/{pid}/{role}/add")
def add(pid:int,role:Role,request:Request,title:str=Form(max_length=200),day:date=Form(),
        kind:str=Form(),author:str=Form(""),order_id:str=Form("",max_length=24),file:UploadFile|None=None,site:str=Form(""),side:str=Form(""),view:str=Form("")):
    who=actor(request)
    ordered=who=="Lab"
    if ordered and order_id:
        with database() as db:
            alias=merges.active(db,pid)
            if alias and pid==alias["b"] and db.execute("SELECT 1 FROM merge_orders WHERE mid=? AND oid=?",(alias["id"],order_id)).fetchone():
                pid=alias["a"]
    if ordered and (role!="Clinic" or not order_id or kind!="Lab report"):
        raise HTTPException(403,"Choose an open doctor order to submit a report.")
    if not ordered and order_id:
        raise HTTPException(403,"Only the assigned lab can fulfil an order.")
    def permission(db):
        if ordered:return orders.require(db,pid,order_id,lab_identity(request))
        if who=="Personal":family.allowed(db,identity(request),pid,write=True)
        return check(request,db,pid,role,intake=True)
    with database() as db:
        initial=permission(db)
        merge_at_start=merges.active(db,pid)
    if ordered:
        title=" / ".join(initial)
        if any((site,side,view)):raise HTTPException(422,"Lab reports cannot include scan metadata.")
    if (author and author!=who) or kind not in ALLOWED[who]:
        raise HTTPException(403,"This account cannot submit that type of record.")
    if kind in [*IMAGES,"Lab report"] and not (file and file.filename):
        raise HTTPException(422,"Attach the original scan or report.")
    if any((site,side,view)) and not comparison.valid_metadata(kind,site,side,view):
        raise HTTPException(422,"Check body region, side and projection.")
    if kind not in kinds or not title.strip() or day>date.today() or day<date(1900,1,1):
        raise HTTPException(400,"Check the date, category and description.")
    data=mime=None
    if file and file.filename:
        data=file.file.read(5_242_881)
        types={b"%PDF-":"application/pdf",b"\x89PNG\r\n\x1a\n":"image/png",b"\xff\xd8\xff":"image/jpeg"}
        mime=next((t for sig,t in types.items() if data.startswith(sig)),None)
        if not mime or len(data)>5_242_880:
            raise HTTPException(400,"Use a PDF, PNG or JPEG up to 5 MB.")
    lab=None
    if kind=="Lab report" and data:
        with database() as db:
            permission(db)
            if not ordered and db.execute("SELECT 1 FROM records WHERE patient=? AND digest=?",(pid,hashlib.sha256(data).hexdigest())).fetchone():
                raise HTTPException(409,"Duplicate report.")
        try:
            lab=extract(data,mime)
        except Exception:
            logging.exception("Lab extraction failed")
            raise HTTPException(422,"Unable to read the report. Try a clear image or an unlocked PDF of up to five pages.")
    if ordered:orders.validate(initial,lab["results"])
    digest=hashlib.sha256(data or f"{day}|{kind}|{title.strip().casefold()}".encode()).hexdigest()
    with database() as db:
        db.execute("BEGIN IMMEDIATE")
        current=permission(db)
        if merge_at_start!=merges.active(db,pid):
            raise HTTPException(409,"Profile changed during upload. Check the correct child and try again.")
        if role=="Clinic" and current!=initial:
            raise HTTPException(403,"Access changed during upload. Reopen the patient profile.")
        result=db.execute("""INSERT OR IGNORE INTO records(patient,kind,title,day,source,verified,digest,attachment,mime,uploaded_at,page_count)
            VALUES(?,?,?,?,?,0,?,?,?,CURRENT_TIMESTAMP,?)""",(pid,kind,title.strip(),str(day),"Personal (self-reported)" if who=="Personal" else who+" / "+organisation(request),digest,data,mime,pdf_pages(data) if mime=="application/pdf" else 1))
        if not result.rowcount:
            if ordered:raise HTTPException(409,"Report could not be filed. Contact the ordering facility.")
            raise HTTPException(409,"Duplicate record or attachment for this profile.")
        if site:
            db.execute("INSERT INTO projections VALUES (?,?,?,?)",(result.lastrowid,site,side,view))
        if lab is not None:
            db.execute("INSERT INTO labs VALUES (?,?)",(result.lastrowid,json.dumps(lab)))
        if ordered:
            if not db.execute("UPDATE lab_orders SET state='Submitted',record=? WHERE id=? AND patient=? AND state='Open' AND due>?",(result.lastrowid,order_id,pid,time.time())).rowcount:
                raise HTTPException(409,"Order closed during upload.")
            audit(db,pid,f"{organisation(request)} lab submitted order {order_id[:8]} as record #{result.lastrowid} for review")
        else:
            audit(db,pid,f"{who} / {organisation(request)} added record #{result.lastrowid}")

@app.get("/api/{pid}/{role}/preview/{rid}/{page}")
def preview(pid:int,role:Role,rid:int,page:int,request:Request):
    from labs import render_page
    with database() as db:
        key=grant_key(request,db,pid,role)
        row=db.execute("SELECT attachment,mime FROM records WHERE id=? AND patient=? AND attachment IS NOT NULL",(rid,pid)).fetchone()
        if not row:
            raise HTTPException(404,"Report unavailable.")
        try:
            data=render_page(row[0],row[1],page)
        except (ValueError,RuntimeError,OSError,ZeroDivisionError):
            raise HTTPException(422,"Preview unavailable. Download the original.")
        if role=="Clinic": recheck(request,db,pid,key)
        else: check(request,db,pid,role)
        audit(db,pid,f"{role} previewed #{rid} page {page}")
        return Response(data,media_type="image/png")

@app.get("/api/{pid}/{role}/file/{rid}")
def download(pid:int,role:Role,rid:int,request:Request):
    with database() as db:
        check(request,db,pid,role)
        row=db.execute("SELECT attachment,mime FROM records WHERE id=? AND patient=?",(rid,pid)).fetchone()
        if not row or not row[1]:
            raise HTTPException(404)
        audit(db,pid,f"{role} downloaded #{rid}")
        ext=row[1].split("/")[1]
        return Response(row[0],media_type=row[1],headers={"Content-Disposition":f"attachment; filename=record-{rid}.{ext}"})

@app.post("/api/{pid}/verify/{rid}")
def verify(pid:int,rid:int,request:Request):
    with database() as db:
        check(request,db,pid,"Clinic")
        if not db.execute("UPDATE records SET verified=1 WHERE patient=? AND id=? AND verified=0 AND id NOT IN (SELECT record FROM labs)",(pid,rid)).rowcount:
            raise HTTPException(404,"No pending record found.")
        audit(db,pid,f"{organisation(request)} verified #{rid}")

@app.post("/api/{pid}/review/{rid}")
def review(pid:int,rid:int,request:Request,payload: str=Form(max_length=16000)):
    try:
        checked=Review.model_validate_json(payload)
    except ValueError:
        raise HTTPException(422,"Check numeric values, units and both range limits. Use decimal points.")
    with database() as db:
        check(request,db,pid,"Clinic")
        db.execute("BEGIN IMMEDIATE")
        record=next((r for r in chart_labs(db,pid) if r["id"]==rid and not r["verified"]),None)
        if not record:
            raise HTTPException(409,"Report unavailable or already reviewed.")
        if not checked.lab.strip() or any(r.page>len(record["pages"]) for r in checked.results):
            raise HTTPException(422,"Check laboratory name and page numbers.")
        order=db.execute("SELECT tests FROM lab_orders WHERE patient=? AND record=?",(pid,rid)).fetchone()
        if order:orders.validate(json.loads(order[0]),[r.result() for r in checked.results])
        updated=dict(pages=record["pages"],original=record["results"],lab=checked.lab.strip(),
                     results=[r.result() for r in checked.results])
        db.execute("UPDATE labs SET payload=? WHERE record=?",(json.dumps(updated),rid))
        db.execute("UPDATE records SET verified=1 WHERE id=?",(rid,))
        audit(db,pid,f"{organisation(request)} confirmed lab results #{rid}")

@app.get("/api/{pid}/{role}/highlights")
def highlights(pid:int,role:Role,request:Request):
    with database() as db:
        key=grant_key(request,db,pid,role)
        brief=emergency.compose(overview.build(db,(pid,None,0,0)),family.patient(db,pid))
        result=emergency.handoff(brief)
        if role=="Clinic": recheck(request,db,pid,key)
        else: check(request,db,pid,role)
        return dict(ai=result["ai"],ids=[r["id"] for r in result["lines"]])

@app.post("/api/{pid}/decision/{rid}")
def decision(pid:int,rid:int,request:Request,note:str=Form(max_length=600)):
    with database() as db:
        db.execute("BEGIN IMMEDIATE")
        check(request,db,pid,"Clinic")
        rec=db.execute("SELECT kind,verified FROM records WHERE patient=? AND id=?",(pid,rid)).fetchone()
        if not rec or rec[0] not in dashboard.IMAGING+("Lab report",):
            raise HTTPException(404,"Report unavailable.")
        if not note.strip() or not rec[1]:
            raise HTTPException(422,"Verify the report and enter a decision first.")
        db.execute("INSERT INTO decisions(record,note,facility) VALUES (?,?,?)",(rid,note.strip(),organisation(request)))
        audit(db,pid,f"{organisation(request)} recorded decision for #{rid}")

@app.post("/api/{pid}/topics")
def find_topics(pid:int,request:Request,q:str=Form("",max_length=100)):
    return topics_for(pid,request,q,"Clinic")

@app.post("/api/{pid}/Family/topics")
def family_topics(pid:int,request:Request,q:str=Form("",max_length=100)):
    return topics_for(pid,request,q,"Family")

def topics_for(pid,request,q,role):
    with database() as db:
        check(request,db,pid,role)
        return dict(total=len(knowledge.TOPICS),date=knowledge.SNAPSHOT["date"],items=knowledge.search(q))

@app.post("/api/{pid}/ask")
def ask(pid:int,request:Request,q:str=Form(max_length=300),previous:str=Form("",max_length=160),
        refkey:str=Form("",max_length=160),section:Literal["overview","causes","symptoms"]=Form("overview")):
    return respond(pid,request,q,previous,refkey,section,"Clinic")

@app.post("/api/{pid}/Family/ask")
def family_ask(pid:int,request:Request,q:str=Form(max_length=300),previous:str=Form("",max_length=160),
        refkey:str=Form("",max_length=160),section:Literal["overview","causes","symptoms"]=Form("overview")):
    return respond(pid,request,q,previous,refkey,section,"Family")

def respond(pid,request,q,previous,refkey,section,role):
    from assistant import answer
    with database() as db:
        key=grant_key(request,db,pid,role) if role=="Clinic" else (pid,None,0,0)
        check(request,db,pid,role)
        if refkey and refkey not in knowledge.TOPICS:
            raise HTTPException(422,"Unknown reference.")
        if refkey:
            result=answer(db,pid,"reference",previous,refkey,section)
        elif emergency.requested(q):
            result=emergency.chat(emergency.compose(overview.build(db,key),family.patient(db,pid)))
        elif overview.requested(q):
            result=overview.response(overview.build(db,key))
        else:
            result=answer(db,pid,q,previous)
        if role=="Clinic": recheck(request,db,pid,key)
        else: check(request,db,pid,role)
        audit(db,pid,role+" searched chart")
        return result

@app.post("/api/{pid}/chest/{rid}")
def chest_analysis(pid:int,rid:int,request:Request,frontal:bool=Form(False)):
    import chest
    scope="Family" if not rid and actor(request)=="Personal" else "Clinic"
    with database() as db:
        key=grant_key(request,db,pid,scope)
        if rid:
            row=db.execute("""SELECT day,attachment FROM records WHERE patient=? AND id=?
                AND kind='Chest X-ray' AND mime IN ('image/png','image/jpeg')""",(pid,rid)).fetchone()
            if not row:
                raise HTTPException(404,"Select a PNG or JPEG chest record.")
            dob=date.fromisoformat(family.patient(db,pid)["dob"])
            scan_day=date.fromisoformat(row[0])
            if scan_day.year-dob.year-((scan_day.month,scan_day.day)<(dob.month,dob.day))<18:
                raise HTTPException(422,"This demo excludes paediatric images. Use the separate teaching example.")
            if not frontal:
                raise HTTPException(422,"Confirm an adult frontal view first.")
            image=row[1]
        else:
            image=(chest.ROOT/"public/examples/chest.png").read_bytes()
    try:
        result=chest.analyze(image)
    except ValueError as e:
        raise HTTPException(422,str(e))
    except (ImportError,RuntimeError,OSError):
        logging.exception("Chest model unavailable")
        raise HTTPException(503,"Model unavailable. Install requirements and run python chest.py.")
    with database() as db:
        check(request,db,pid,scope)
        if rid:
            recheck(request,db,pid,key)
            overview.remember(key,rid,result)
            audit(db,pid,f"Clinic ran chest model on #{rid}")
    return result

@app.post("/api/{pid}/fracture/{rid}")
def fracture_analysis(pid:int,rid:int,request:Request,confirmed:bool=Form(False)):
    import fracture
    sample=rid in fracture.SAMPLES
    scope="Family" if sample and actor(request)=="Personal" else "Clinic"
    with database() as db:
        key=grant_key(request,db,pid,scope)
        if sample:
            image=(fracture.ROOT/"public"/"examples"/(fracture.SAMPLES[rid]+".jpg")).read_bytes()
        else:
            row=db.execute("""SELECT day,attachment FROM records WHERE patient=? AND id=?
                AND kind='Bone X-ray' AND mime IN ('image/png','image/jpeg')""",(pid,rid)).fetchone()
            if not row:
                raise HTTPException(404,"Select a PNG or JPEG bone record.")
            dob=date.fromisoformat(family.patient(db,pid)["dob"])
            scan=date.fromisoformat(row[0])
            if (scan.year-dob.year)-((scan.month,scan.day)<(dob.month,dob.day))<18:
                raise HTTPException(422,"Paediatric records are excluded. Use a separate teaching image.")
            if not confirmed:
                raise HTTPException(422,"Check the image and body region first.")
            image=row[1]
    try:
        result=fracture.analyze(image,teaching=True) if sample else fracture.analyze(image)
    except ValueError as exc:
        raise HTTPException(422,str(exc))
    except (ImportError,RuntimeError,OSError):
        logging.exception("Fracture model unavailable")
        raise HTTPException(503,"Install requirements and run python fracture.py before using this module.")
    with database() as db:
        check(request,db,pid,scope)
        if not sample:
            recheck(request,db,pid,key)
            overview.remember(key,rid,result)
            audit(db,pid,f"Clinic ran fracture screening on #{rid}")
    return result

@app.post("/api/{pid}/projection/{rid}")
def projection(pid:int,rid:int,request:Request,site:str=Form(),side:str=Form(),view:str=Form()):
    with database() as db:
        check(request,db,pid,"Clinic")
        row=db.execute("SELECT kind FROM records WHERE patient=? AND id=? AND mime IN ('image/jpeg','image/png')",(pid,rid)).fetchone()
        if not row:
            raise HTTPException(404,"Image unavailable.")
        if not comparison.valid_metadata(row[0],site,side,view):
            raise HTTPException(422,"Check region, side and projection.")
        if not db.execute("INSERT OR IGNORE INTO projections VALUES (?,?,?,?)",(rid,site,side,view)).rowcount:
            raise HTTPException(409,"Details already saved. Reopen the chart.")
        audit(db,pid,f"Clinic labelled #{rid} as {site} {side} {view}")
        return dict(site=site,side=side,view=view)

@app.post("/api/{pid}/compare")
def compare_images(pid:int,request:Request,kind:Literal["Chest X-ray","Bone X-ray"]=Form(),
                   previous:int=Form(0,ge=0),current:int=Form(0,ge=0),confirmed:bool=Form(False)):
    practice=previous==current==0
    scope="Family" if practice and actor(request)=="Personal" else "Clinic"
    with database() as db:
        key=grant_key(request,db,pid,scope)
        if not practice:
            if not confirmed or previous==current:
                raise HTTPException(422,"Confirm two distinct studies.")
            def get(rid):
                row=db.execute("""SELECT day,kind,site,side,view,attachment FROM records
                    LEFT JOIN projections ON record=id WHERE id=? AND patient=? AND kind=?
                    AND mime IN ('image/jpeg','image/png')""",(rid,pid,kind)).fetchone()
                if not row:
                    raise HTTPException(404,"Study unavailable for this profile and modality.")
                return row
            old,new=get(previous),get(current)
            dob=date.fromisoformat(family.patient(db,pid)['dob'])
    try:
        if practice:
            result=comparison.practice(kind)
        else:
            comparison.match(old,new,dob)
            result=comparison.compare(old["attachment"],new["attachment"],kind,old["site"])
    except ValueError as exc:
        raise HTTPException(422,str(exc))
    with database() as db:
        check(request,db,pid,scope)
        if not practice:
            recheck(request,db,pid,key)
            overview.remember(key,current,result,previous)
            audit(db,pid,f"Clinic compared #{previous} with #{current}")
    return result

app.mount("/",StaticFiles(directory="out",html=True,check_dir=False))
