import tempfile
import unittest
from pathlib import Path
from fastapi.testclient import TestClient
import records
from main import app

class Providers(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.addCleanup(setattr,records,"DB",records.DB)
        records.DB=Path(temp.name)/"providers.db"
        records.setup()

    def login(self,email,kind=None):
        c=TestClient(app,headers={"X-Demo":"1"})
        args=dict(email=email)
        if kind:args.update(kind=kind,name="West "+kind,location="Pune")
        code=c.post("/api/register" if kind else "/api/code",data=args).json()["demoCode"]
        r=c.post("/api/login",data={"otp":code})
        self.assertEqual(r.status_code,200,r.text)
        return c,r.json()["site"]

    def change(self,c,action,target,status=200):
        r=c.post("/api/workplaces",data=dict(action=action,target=target))
        self.assertEqual(r.status_code,status,r.text)

    def test_memberships_and_orders(self):
        a,x=self.login("admin@west.example","Hospital")
        b,y=self.login("admin@branch.example","Clinic")
        lab,z=self.login("sample@blood.example","Lab")
        family,_=self.login("mira@example.com")
        email="j@medical.example"
        self.change(lab,"invite",email,403)
        self.change(a,"invite",email)
        self.change(b,"invite",email)
        self.change(b,"invite",email,409)
        d,_=self.login(email)
        self.change(d,"switch",x,403)
        for k in [x,y]:self.change(d,"accept",k)
        records.setup()
        d,site=self.login(email)
        self.assertIsNone(site)
        chart=lambda:d.get("/api/1/Clinic/chart")
        share=lambda k,allow=True:family.post("/api/1/share",data=dict(facility=k,allow=allow))
        self.assertEqual(share(z).status_code,422)
        self.assertEqual(share(x).status_code,200)
        self.assertEqual(chart().status_code,403)
        self.change(d,"switch",x)
        order=lambda:d.post("/api/1/orders",data=dict(destination=z,tests=["HbA1c"])).json()["id"]
        oid=order()
        self.assertEqual(chart().json()["facility"],"West Hospital / Pune")
        self.change(d,"switch",y)
        self.assertEqual(chart().status_code,403)
        share(y)
        self.assertEqual(chart().json()["orders"],[])
        self.assertEqual(d.post("/api/1/orders/"+oid+"/cancel").status_code,403)
        second=order()
        r=d.post("/api/1/Clinic/add",data=dict(kind="Condition",title="Synthetic",day="2026-12-01",author="Doctor"))
        self.assertEqual(r.status_code,200,r.text)
        self.assertIn("Doctor / West Clinic / Pune",[v["source"] for v in chart().json()["rows"]])
        share(x,False)
        inbox=lab.get("/api/1/lab-inbox").json()["orders"]
        self.assertEqual([i["id"] for i in inbox],[second])
        self.change(b,"remove",email)
        self.assertEqual(chart().status_code,403)
        self.change(d,"switch",y,403)
        self.change(d,"switch",x)
        share(x)
        self.assertEqual(chart().status_code,200)

    def test_registration_checks(self):
        a,x=self.login("admin@example.com","Hospital")
        for email,name in [("new@example.com"," west   HOSPITAL "),("Admin@example.com","Central")]:
            r=a.post("/api/register",data=dict(email=email,kind="Clinic",name=name,location="pune"))
            self.assertEqual(r.status_code,409)
        self.change(a,"invite","mira@example.com",409)
        self.change(a,"invite","j@example.com")
        d,_=self.login("j@example.com")
        self.change(d,"decline",x)
        self.change(d,"accept",x,409)
        self.assertEqual(a.get("/api/workplaces").json()["members"],[])


    def test_legacy_order_migration(self):
        with records.database() as db:
            db.execute("ALTER TABLE lab_orders DROP COLUMN issuer")
            db.execute("""INSERT INTO lab_orders(id,patient,tests,doctor,lab,created,due,state)
                       VALUES('old',1,'[]','doctor@city.example','lab@river.example',1,4102444800,'Open')""")
        records.setup()
        records.setup()
        lab,_=self.login("lab@river.example")
        self.assertEqual(lab.get("/api/1/lab-inbox").json()["orders"][0]["issuer"],"City Hospital")
