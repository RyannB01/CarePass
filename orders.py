"""Order state and test matching. No chart access is implied by an order."""
import json, time, secrets
from fastapi import HTTPException
from labs import TESTS

WINDOW=7*86400

def create(db,pid,tests,doctor,lab,issuer):
    if not tests or len(set(tests))!=len(tests) or any(t not in TESTS for t in tests):
        raise HTTPException(422,"Choose one or more supported tests.")
    now=int(time.time())
    names=[t for t in TESTS if t in tests]
    encoded=json.dumps(names)
    if db.execute("SELECT 1 FROM lab_orders WHERE patient=? AND tests=? AND doctor=? AND lab=? AND issuer=? AND state='Open' AND due>?",(pid,encoded,doctor,lab,issuer,now)).fetchone():
        raise HTTPException(409,"An order for these tests is already open.")
    oid=secrets.token_hex(12)
    db.execute("INSERT INTO lab_orders(id,patient,tests,doctor,lab,created,due,state,issuer) VALUES(?,?,?,?,?,?,?,'Open',?)",
               (oid,pid,encoded,doctor,lab,now,now+WINDOW,issuer))
    return oid

def list_for(db,pid,lab=None,doctor=None,issuer=None):
    rows=db.execute("SELECT o.*,f.name AS issuing,l.name AS destination FROM lab_orders o LEFT JOIN facilities f ON o.issuer=f.id LEFT JOIN accounts a ON o.lab=a.email LEFT JOIN facilities l ON a.facility=l.id WHERE o.patient=? ORDER BY o.created DESC,o.rowid DESC",(pid,))
    result=[]
    for r in rows:
        state="Expired" if r["state"]=="Open" and r["due"]<=time.time() else r["state"]
        if doctor and (r["doctor"]!=doctor or r["issuer"]!=issuer):continue
        if lab and (r['lab']!=lab or state!="Open"):continue
        result.append(dict(issuer=r["issuing"],destination=r["destination"],id=r["id"],tests=json.loads(r["tests"]),created=r["created"],due=r["due"],state=state,record=r["record"]))
    return result

def require(db,pid,oid,lab):
    r=db.execute("SELECT tests FROM lab_orders WHERE patient=? AND id=? AND lab=? AND state='Open' AND due>?",(pid,oid,lab,time.time())).fetchone()
    if not r:raise HTTPException(403,"This order is unavailable, closed or expired.")
    return json.loads(r[0])

def validate(names,results):
    found=[v['name'] for v in results]
    if sorted(found)!=sorted(names):
        raise HTTPException(422,"The report must contain exactly the ordered tests, once each. Check the file and make sure every row is legible.")
