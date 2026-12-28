import tempfile, unittest, json
from pathlib import Path
import records
from main import app
from fastapi.testclient import TestClient

class FamilyTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.addCleanup(setattr,records,"DB",records.DB)
        records.DB=Path(t.name)/"new.db"
        records.setup()
        self.details=dict(name="First Patient",dob="1999-01-02",blood="Unknown",gender="Female")
        self.a,info=self.login("first@example.com")
        self.assertEqual(info["actor"],"Setup")
        self.assertEqual(self.a.get("/api/1/Family/chart").status_code,403)
        self.pid=self.a.post("/api/family/profile",data=self.details).json()["profile"]

    def login(self,email):
        c=TestClient(app,headers={"X-Demo":"1"})
        code=c.post("/api/code",data=dict(email=email)).json()["demoCode"]
        return c,c.post("/api/login",data=dict(otp=code)).json()

    def test_registration(self):
        self.assertEqual(self.a.post("/api/family/profile",data=self.details).status_code,403)
        self.assertEqual(self.a.get("/api/1/Family/chart").status_code,404)
        self.assertEqual(self.a.get("/api/1/Family/file/1").status_code,404)
        self.assertEqual(self.a.get(f"/api/{self.pid}/Family/chart").json()["rows"],[])
        details=dict(self.details,name="Child One",relation="Child",dob="2019-03-04")
        self.assertEqual(self.a.post("/api/family/profile",data=details).status_code,403)
        details["guardian"]=True
        child=self.a.post("/api/family/profile",data=details).json()["profile"]
        details["name"]="  CHILD   one "
        self.assertEqual(self.a.post("/api/family/profile",data=details).status_code,409)
        records.setup()
        c,info=self.login(" FIRST@EXAMPLE.COM ")
        self.assertEqual(info["profile"],self.pid)
        self.assertEqual(len(c.get("/api/family").json()["people"]),2)
        doc,_=self.login("doctor@city.example")
        self.assertEqual(doc.get(f"/api/{child}/Clinic/chart").status_code,403)
        c.post(f"/api/{child}/share",data=dict(allow=True,facility="city"))
        self.assertEqual(doc.get(f"/api/{child}/Clinic/chart").json()["people"][0]["name"],"Child One")
        self.assertEqual(doc.get(f"/api/{child}/emergency").json()["profile"]["id"],child)
        self.assertEqual(doc.get(f"/api/{self.pid}/Clinic/chart").status_code,403)

    def test_consent_and_isolation(self):
        b,_=self.login("mira@example.com")
        invite=lambda email:self.a.post("/api/family/link",data=dict(email=email,relation="Parent"))
        self.assertEqual(invite("first@example.com").status_code,409)
        self.assertEqual(invite("absent@example.com").status_code,404)
        self.assertEqual(invite("Mira@Example.com").status_code,200)
        self.assertEqual(invite("mira@example.com").status_code,409)
        self.assertEqual(self.a.get("/api/2/Family/chart").status_code,404)
        url="/api/family/link/"+str(b.get("/api/family").json()["links"][0]["id"])
        self.assertEqual(self.a.post(url,data=dict(action="accept")).status_code,403)
        self.assertEqual(b.post(url,data=dict(action="accept")).status_code,200)
        self.assertEqual(invite("mira@example.com").status_code,409)
        self.assertEqual(self.login("first@example.com")[1]["profile"],self.pid)
        self.assertTrue(self.a.get("/api/2/Family/chart").json()["readOnly"])
        self.assertEqual(self.a.get("/api/1/Family/chart").status_code,404)
        self.assertEqual(b.get(f"/api/{self.pid}/Family/chart").status_code,404)
        self.assertEqual(self.a.post("/api/2/share",data=dict(allow=True,facility="city")).status_code,403)
        self.assertEqual(self.a.post("/api/2/Family/add",data=dict(day="2026-01-01",title="note",kind="Other")).status_code,403)
        self.assertEqual(b.post(url,data=dict(action="unlink")).status_code,200)
        self.assertEqual(self.a.get("/api/2/Family/chart").status_code,404)
        with records.database() as db:
            self.assertEqual(db.execute("select count(*) from patients").fetchone()[0],3)


    def test_guardians(self):
        b,_=self.login("mira@example.com")
        c,_=self.login("third@example.com")
        c.post("/api/family/profile",data=dict(self.details,name="Third Parent"))
        invite=lambda client,pid,email:client.post("/api/family/guardian",data=dict(email=email,patient=pid))
        self.assertEqual(invite(b,2,"first@example.com").status_code,403)
        self.assertEqual(invite(b,1," FIRST@EXAMPLE.COM ").status_code,200)
        self.assertEqual(invite(b,1,"first@example.com").status_code,409)
        self.assertEqual(self.a.get("/api/1/Family/chart").status_code,404)
        item=self.a.get("/api/family").json()["links"][0]
        self.assertTrue(item["incoming"] and item["guardian"])
        url="/api/family/link/"+str(item["id"])
        for user in (b,c):
            self.assertEqual(user.post(url,data={"action":"accept"}).status_code,403)
        self.assertEqual(self.a.post(url,data={"action":"accept"}).status_code,200)
        records.setup()
        self.assertFalse(self.a.get("/api/1/Family/chart").json()["readOnly"])
        self.assertEqual(self.a.get("/api/2/Family/chart").status_code,404)
        self.assertEqual(invite(self.a,1,"third@example.com").status_code,403)
        self.assertEqual(self.a.post("/api/1/Family/add",data=dict(day="2026-01-01",title="Shared note",kind="Other")).status_code,200)
        self.assertEqual(self.a.post("/api/1/share",data=dict(allow=True,facility="city")).status_code,200)
        chart=b.get("/api/1/Family/chart").json()
        self.assertIn("Shared note",[r["title"] for r in chart["rows"]])
        self.assertIn("city",chart["grants"])
        self.assertEqual(b.post(url,data={"action":"unlink"}).status_code,200)
        self.assertEqual(self.a.get("/api/1/Family/chart").status_code,404)
        self.assertEqual(b.get("/api/1/Family/chart").status_code,200)
        self.assertEqual(self.a.post("/api/1/share",data=dict(allow=False,facility="city")).status_code,404)
        with records.database() as db:
            self.assertEqual(db.execute("SELECT count(*) FROM patients WHERE relation!='Self'").fetchone()[0],1)

    def test_namesakes(self):
        other,_=self.login("mira@example.com")
        details=dict(self.details,name=" ANANYA   rao ",dob="2018-03-09",relation="Child",guardian=True)
        url="/api/family/profile"
        child=self.a.post(url,data=details).json()["profile"]
        self.assertNotEqual(child,1)
        self.assertEqual(other.get(f"/api/{child}/Family/chart").status_code,404)
        self.assertEqual(self.a.get("/api/1/Family/chart").status_code,404)
        self.assertEqual(self.a.get(f"/api/{child}/Family/chart").json()["rows"],[])
        r=self.a.post(url,data=details)
        self.assertEqual(r.status_code,409)
        self.assertEqual(r.json()["detail"]["matches"],[child])
        self.assertEqual(self.a.post(url,data=dict(details,reviewed="1")).status_code,409)
        details["reviewed"]=str(child)
        second=self.a.post(url,data=details).json()["profile"]
        self.assertNotEqual(child,second)
        self.assertEqual(self.a.post(url,data=details).status_code,409)
        self.assertEqual(other.post("/api/family/guardian",data=dict(patient=1,email="first@example.com")).status_code,200)
        link=self.a.get("/api/family").json()["links"][0]
        self.assertEqual(link["childId"],1)
        self.assertEqual(self.a.post("/api/family/link/"+str(link["id"]),data=dict(action="accept")).status_code,200)
        ids={p["id"] for p in self.a.get("/api/family").json()["people"]}
        self.assertEqual(ids,{self.pid,1,child,second})

    def test_merge_reversal(self):
        b,_=self.login("mira@example.com")
        doctor,_=self.login("doctor@city.example")
        lab,_=self.login("lab@river.example")
        details=dict(self.details,name="Ananya Rao",dob="2018-03-09",blood="A+",relation="Child",guardian=True)
        a=self.a.post("/api/family/profile",data=details).json()["profile"]
        file=Path("public/examples/2025-01-10.pdf").read_bytes()
        for client,pid in [(self.a,a),(b,1)]:
            r=client.post(f"/api/{pid}/Family/add",data=dict(kind="Other",title="Copy",day="2025-01-10"),files={"file":("file.pdf",file)})
            self.assertEqual(r.status_code,200,r.text)
            client.post(f"/api/{pid}/share",data=dict(allow=True,facility="city"))
        oid=doctor.post("/api/1/orders",data={"destination":"river","tests":["Haemoglobin","HbA1c","Creatinine"]}).json()["id"]
        # Use a different attachment digest for the pending lab upload.
        with records.database() as db:
            db.execute("UPDATE records SET attachment=?,digest='shared' WHERE title='Copy'",(file+b"\n",))
            old=[r[0] for r in db.execute("SELECT id FROM records WHERE title='Copy' ORDER BY id")]
            db.execute("INSERT INTO decisions(record,note) VALUES(?,'Keep this note')",(old[1],))
        mid=self.a.post("/api/family/merge",data=dict(patient=a,email="mira@example.com")).json()["id"]
        def act(c,action,**args):
            return c.post(f"/api/family/merge/{mid}",data=dict(action=action,**args))
        self.assertEqual(act(doctor,"pair",child=1).status_code,404)
        self.assertEqual(act(self.a,"pair",child=1).status_code,409)
        self.assertEqual(act(b,"pair",child=2).status_code,403)
        self.assertEqual(act(b,"pair",child=1).status_code,200)
        preview=lambda:self.a.get("/api/family").json()["merges"][0]["preview"]
        v=preview()["version"]
        self.assertIn("blood",preview()["conflicts"])
        self.assertEqual(act(self.a,"approve",version=v).status_code,200)
        self.assertEqual(self.a.get("/api/1/Family/chart").status_code,404)
        b.post("/api/1/Family/add",data=dict(kind="Other",title="Late",day="2025-01-10"))
        self.assertEqual(act(b,"approve",version=v).status_code,409)
        v=preview()["version"]
        self.assertFalse(act(b,"approve",version=v).json()["changed"])
        self.assertTrue(act(self.a,"approve",version=v).json()["changed"])
        records.setup()
        chart=b.get("/api/1/Family/chart").json()
        self.assertEqual(chart["profile"],a)
        self.assertTrue(chart["conflict"])
        self.assertEqual(chart["grants"],{})
        self.assertEqual(doctor.get(f"/api/{a}/Clinic/chart").status_code,403)
        self.assertIn("Keep this note",[n["note"] for n in chart["notes"]])
        for rid in old:
            self.assertEqual(b.get(f"/api/{a}/Family/file/{rid}").content,file+b"\n")
        self.assertEqual(lab.get("/api/1/lab-inbox").json()["orders"][0]["id"],oid)
        r=lab.post("/api/1/Clinic/add",data=dict(title="test",author="Lab",kind="Lab report",day="2025-01-10",order_id=oid),files={"file":("sample.pdf",file)})
        self.assertEqual(r.status_code,200,r.text)
        self.assertEqual(act(doctor,"review").status_code,404)
        first=act(b,"review").json()
        self.assertEqual(len(first["items"]),1)
        self.assertEqual(first["items"][0]["order"],oid)
        self.assertEqual(act(b,"reverse").status_code,409)
        late={first["items"][0]["key"]:1}
        self.assertFalse(act(b,"reverse",version=first["version"],assignments=json.dumps(late)).json()["changed"])
        signed=act(self.a,"review").json()
        self.assertEqual(signed["proposal"],late)
        for title in ("For primary","For secondary"):
            r=b.post(f"/api/{a}/Family/add",data=dict(kind="Other",title=title,day="2024-01-01"))
            self.assertEqual(r.status_code,200,r.text)
        self.assertEqual(act(b,"reverse",version=first["version"]).status_code,409)
        self.a.post(f"/api/{a}/share",data=dict(allow=True,facility="city"))
        pending=doctor.post(f"/api/{a}/orders",data={"destination":"river","tests":["Haemoglobin"]}).json()["id"]
        self.assertEqual(act(self.a,"reverse",version=signed["version"],assignments=json.dumps(late)).status_code,409)
        plan=act(self.a,"review").json()
        self.assertNotIn("proposal",plan)
        self.assertEqual(len(plan["items"]),4)
        targets={i["key"]:(a if i["title"]=="For primary" or i.get("order")==oid else 1) for i in plan["items"]}
        for bad in ({},dict(targets,extra=1),{k:2 for k in targets}):
            self.assertEqual(act(b,"reverse",version=plan["version"],assignments=json.dumps(bad)).status_code,422)
        def vote(c,review,values):
            return act(c,"reverse",version=review["version"],assignments=json.dumps(values))
        self.assertFalse(vote(b,plan,targets).json()["changed"])
        mine=act(b,"review").json()
        self.assertTrue(mine["mine"])
        self.assertEqual(vote(b,mine,targets).status_code,409)
        self.assertEqual(vote(self.a,plan,targets).status_code,409)
        self.assertEqual(act(doctor,"reverse",version=mine["version"],assignments=json.dumps(targets)).status_code,404)
        self.assertEqual(act(b,"withdraw",version=mine["version"]).status_code,200)
        self.assertEqual(vote(self.a,mine,targets).status_code,409)
        draft=act(b,"review").json()
        self.assertNotIn("proposal",draft)
        self.assertFalse(vote(b,draft,targets).json()["changed"])
        requested=act(self.a,"review").json()
        self.assertFalse(requested["mine"])
        self.assertEqual(act(self.a,"withdraw",version=requested["version"]).status_code,200)
        wrong={k:a for k in targets}
        self.assertFalse(vote(b,act(b,"review").json(),wrong).json()["changed"])
        proposed=act(self.a,"review").json()
        self.assertFalse(vote(self.a,proposed,targets).json()["changed"])
        self.assertEqual(vote(b,proposed,wrong).status_code,409)
        self.assertEqual(doctor.get(f"/api/{a}/Clinic/chart").status_code,200)
        self.assertIn("mergeInfo",b.get("/api/1/Family/chart").json())
        records.setup()
        final=act(b,"review").json()
        self.assertEqual(final["proposal"],targets)
        self.assertTrue(vote(b,final,targets).json()["changed"])
        self.assertEqual(act(b,"reverse",version=plan["version"],assignments=json.dumps(targets)).status_code,409)
        for client,pid,title in [(b,1,"For secondary"),(self.a,a,"For primary")]:
            self.assertEqual([x["title"] for x in client.get(f"/api/{pid}/Family/chart").json()["rows"] if x["title"].startswith("For ")],[title])
        self.assertEqual(self.a.get("/api/1/Family/chart").status_code,404)
        self.assertEqual(b.get(f"/api/{a}/Family/chart").status_code,404)
        self.assertEqual(b.get("/api/1/Family/chart").json()["orders"][0]["id"],pending)
        self.assertEqual(lab.get("/api/1/lab-inbox").json()["orders"][0]["id"],pending)
        order=self.a.get(f"/api/{a}/Family/chart").json()["orders"][0]
        self.assertEqual(order["state"],"Submitted")
        self.assertEqual(self.a.get(f"/api/{a}/Family/file/{order['record']}").content,file)
        self.assertEqual(b.get(f"/api/1/Family/file/{order['record']}").status_code,404)
        with records.database() as db:
            self.assertEqual([tuple(r) for r in db.execute("SELECT patient,digest FROM records WHERE title='Copy' ORDER BY id")],[(a,"shared"),(1,"shared")])
            self.assertEqual(db.execute("SELECT blood FROM patients WHERE id=?",(a,)).fetchone()[0],"A+")
            self.assertEqual(db.execute("SELECT patient FROM records WHERE id=(SELECT record FROM lab_orders WHERE id=?)",(oid,)).fetchone()[0],a)

    def test_merge_qr_and_decline(self):
        other,_=self.login("mira@example.com")
        child=self.a.post("/api/family/profile",data=dict(self.details,relation="Child",name="Child",guardian=True)).json()["profile"]
        path="/api/family/merge"
        mid=self.a.post(path,data=dict(patient=child,qr_target=1)).json()["id"]
        url=f"{path}/{mid}"
        self.assertNotIn("mira@example.com",self.a.get("/api/family").text)
        self.assertEqual(other.post(url,data=dict(action="pair",child=2)).status_code,409)
        self.assertEqual(other.post(url,data=dict(action="pair",child=1)).status_code,200)
        item=self.a.get("/api/family").json()["merges"][0]
        self.assertIn("dob",item["preview"]["conflicts"])
        self.assertEqual(other.post(url,data=dict(action="approve",version=item["preview"]["version"])).status_code,409)
        self.assertEqual(other.post(url,data=dict(action="cancel")).status_code,200)
        self.assertEqual(self.a.get("/api/1/Family/chart").status_code,404)
        self.assertEqual(self.a.get("/api/family").json()["merges"],[])

    def test_empty_reversal_requires_two_guardians(self):
        other,_=self.login("mira@example.com")
        child=self.a.post("/api/family/profile",data=dict(self.details,relation="Child",name="Ananya Rao",dob="2018-03-09",guardian=True)).json()["profile"]
        path="/api/family/merge"
        mid=self.a.post(path,data=dict(patient=child,email="mira@example.com")).json()["id"]
        def act(c,action,**values):
            return c.post(f"{path}/{mid}",data=dict(action=action,**values))
        self.assertEqual(act(other,"pair",child=1).status_code,200)
        v=self.a.get("/api/family").json()["merges"][0]["preview"]["version"]
        act(self.a,"approve",version=v)
        self.assertTrue(act(other,"approve",version=v).json()["changed"])
        plan=act(self.a,"review").json()
        self.assertEqual(plan["items"],[])
        self.assertFalse(act(self.a,"reverse",version=plan["version"]).json()["changed"])
        revision=act(other,"review").json()["version"]
        same,_=self.login("FIRST@example.com")
        self.assertEqual(act(same,"reverse",version=revision).status_code,409)
        self.assertTrue(act(other,"reverse",version=revision).json()["changed"])

    def test_dispute_limits(self):
        import disputes
        other,_=self.login("mira@example.com")
        admin,_=self.login("admin@city.example")
        intake,_=self.login("clinic@city.example")
        outsider,_=self.login("doctor@city.example")
        child=self.a.post("/api/family/profile",data=dict(self.details,relation="Child",name="Ananya Rao",dob="2018-03-09",guardian=True)).json()["profile"]
        mid=self.a.post("/api/family/merge",data=dict(patient=child,email="mira@example.com")).json()["id"]
        def act(client,action,**fields):
            return client.post(f"/api/family/merge/{mid}",data=dict(action=action,**fields))
        act(other,"pair",child=1)
        v=self.a.get("/api/family").json()["merges"][0]["preview"]["version"]
        act(self.a,"approve",version=v)
        act(other,"approve",version=v)
        self.a.post(f"/api/{child}/share",data=dict(allow=True,facility="city"))
        self.assertEqual(admin.get(f"/api/{child}/Clinic/chart").status_code,403)
        self.assertEqual(intake.get("/api/disputes").status_code,403)
        self.assertEqual(outsider.get("/api/disputes").status_code,403)
        file=Path("public/examples/2025-01-10.pdf").read_bytes()
        self.a.post(f"/api/{child}/Family/add",data=dict(kind="Other",title="selected",day="2025-01-10"),files={"file":("sample.pdf",file)})
        self.a.post(f"/api/{child}/Family/add",data=dict(kind="Other",title="excluded",day="2025-01-11"))
        plan=act(self.a,"review").json()
        keys=[i["key"] for i in plan["items"]]
        act(self.a,"reverse",version=plan["version"],assignments=json.dumps(dict.fromkeys(keys,child)))
        plan=act(self.a,"review").json()
        path=f"/api/family/dispute/{mid}"
        req=dict(reason="No response",version=plan["version"],site="city",note="Check source",selected=json.dumps(keys[:1]),consent=True)
        self.assertEqual(other.post(path,data=req).status_code,409)
        self.assertEqual(self.a.post(path,data=dict(req,site="lake")).status_code,422)
        self.assertEqual(self.a.post(path,data=dict(req,consent=False)).status_code,422)
        self.assertEqual(self.a.post(path,data=dict(req,selected='["fake"]')).status_code,422)
        cid=self.a.post(path,data=req).json()["id"]
        self.assertEqual(self.a.post(path,data=req).status_code,409)
        url=f"/api/disputes/{cid}"
        case=admin.get(url).json()
        self.assertEqual([i["key"] for i in case["items"]],keys[:1])
        self.assertEqual(admin.get(url+"/file/"+str(case["items"][0]["id"])).content,file)
        self.assertEqual(admin.get(url+"/file/1").status_code,404)
        self.assertEqual(self.a.get(url).status_code,403)
        self.assertEqual(act(admin,"reverse",version=plan["version"]).status_code,404)
        answer=dict(advice="Verify source",recommendations=json.dumps({keys[0]:1}))
        self.assertEqual(admin.post(url+"/recommend",data=answer).status_code,200)
        self.assertEqual(admin.get(url).status_code,404)
        for guardian in (self.a,other):
            item=guardian.get("/api/family").json()["merges"][0]
            self.assertEqual(item["dispute"]["suggestions"][keys[0]],1)
            self.assertEqual(item["state"],"Merged")
        act(other,"withdraw",version=plan["version"])
        req.update(reason="Disagreement",version=act(other,"review").json()["version"])
        cid=self.a.post(path,data=req).json()["id"]
        with records.database() as db:db.execute("UPDATE disputes SET expires=1")
        self.assertEqual(admin.get(f"/api/disputes/{cid}").status_code,409)
        cid=self.a.post(path,data=req).json()["id"]
        self.assertEqual(other.post(f"{path}/{cid}/close").status_code,200)
        self.assertEqual(admin.get(f"/api/disputes/{cid}").status_code,404)
        cid=self.a.post(path,data=req).json()["id"]
        with records.database() as db:disputes.provision(db,"city","admin@city.example",False)
        self.assertEqual(admin.get(f"/api/disputes/{cid}").status_code,403)

    def final_case(self):
        other,_=self.login("mira@example.com")
        admin,_=self.login("admin@city.example")
        child=self.a.post("/api/family/profile",data=dict(self.details,relation="Child",name="Ananya Rao",dob="2018-03-09",guardian=True)).json()["profile"]
        mid=self.a.post("/api/family/merge",data=dict(patient=child,email="mira@example.com")).json()["id"]
        path=f"/api/family/merge/{mid}"
        other.post(path,data=dict(action="pair",child=1))
        v=self.a.get("/api/family").json()["merges"][0]["preview"]["version"]
        for client in (self.a,other):client.post(path,data=dict(action="approve",version=v))
        file=Path("public/examples/2025-01-10.pdf").read_bytes()
        self.a.post(f"/api/{child}/Family/add",data=dict(kind="Other",title="New note",day="2025-01-10"),files={"file":("test.pdf",file)})
        plan=self.a.post(path,data=dict(action="review")).json()
        item=plan["items"][0]
        self.a.post(path,data=dict(action="reverse",version=plan["version"],assignments=json.dumps({item["key"]:child})))
        plan=self.a.post(path,data=dict(action="review")).json()
        request=dict(reason="No response",version=plan["version"],site="city",note="Check source",selected=json.dumps([item["key"]]),consent=True,escalate=True)
        cid=self.a.post(f"/api/family/dispute/{mid}",data=request).json()["id"]
        url=f"/api/disputes/{cid}"
        d=admin.get(url).json()
        payload=dict(assignments=json.dumps({item["key"]:1}),confirmed=True,outreach="Synthetic call log 34 and notice 59",
                     rationale="IDs checked against the encounter register, reference 88",evidence=json.dumps({item["key"]:"Page 1, visit 88, second child"}))
        return admin,other,url,d,payload,child,path,plan

    def test_final_notice(self):
        from unittest.mock import patch
        import disputes,sqlite3
        admin,other,url,d,payload,child,path,plan=self.final_case()
        final=url+"/final"
        self.assertEqual(d["expires"]-d["deadline"],7*86400)
        self.assertEqual(other.get("/api/family").json()["merges"][0]["dispute"]["deadline"],d["deadline"])
        with patch.object(disputes,"time") as clock:
            clock.time.return_value=d["deadline"]-1
            self.assertEqual(admin.post(final,data=payload).status_code,409)
            clock.time.return_value=d["deadline"]
            self.assertEqual(other.post(final,data=payload).status_code,403)
            self.assertEqual(admin.post(final,data=dict(payload,evidence="{}")).status_code,422)
            self.assertEqual(admin.post(final,data=payload).status_code,409)
            rid=d["items"][0]["id"]
            self.assertEqual(admin.get(url+f"/file/{rid}").status_code,200)
            self.assertEqual(admin.post(final,data=payload).status_code,200)
            self.assertEqual(admin.post(final,data=payload).status_code,404)
        self.assertEqual(self.a.get("/api/1/Family/chart").status_code,404)
        self.assertEqual(other.get(f"/api/1/Family/file/{rid}").status_code,200)
        trail="/api/disputes/audit?cid="+str(d["id"])
        self.assertEqual(other.get(trail).status_code,403)
        log=admin.get(trail).json()["entries"]
        self.assertIn("Final hospital decision",[e["action"] for e in log])
        self.assertIn("In-app notice posted",[e["action"] for e in log])
        with records.database() as db:
            with self.assertRaises(sqlite3.IntegrityError):db.execute("DELETE FROM case_log")

    def test_final_objection(self):
        from unittest.mock import patch
        import disputes
        admin,other,url,d,payload,child,path,plan=self.final_case()
        admin.get(url+"/file/"+str(d["items"][0]["id"]))
        other.post(path,data=dict(action="withdraw",version=plan["version"]))
        with patch.object(disputes,"time") as clock:
            clock.time.return_value=d["deadline"]+10
            self.assertNotEqual(admin.post(url+"/final",data=payload).status_code,200)
        self.assertIn("mergeInfo",other.get("/api/1/Family/chart").json())
