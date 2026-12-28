"""Synthetic chart examples, separate from the X-ray teaching images."""
import json
import hashlib
from labs import Reading, pymupdf
from records import database, people

IMAGING = ("Chest X-ray","Bone X-ray","CT","MRI","Ultrasound")

def seed():
    with database() as db:
        db.execute("BEGIN IMMEDIATE")
        for p in people:
            pid=p["id"]
            def report(day,kind,title,body,note,values=None):
                # Keep stable seed identity while refreshing only untouched fictional records.
                legacy=day
                day={"2025-09-01":"2026-09-01","2025-11-12":"2026-11-12",
                     "2026-01-20":"2026-12-20","2026-01-15":"2026-12-18"}.get(day,day)
                marker=f"demo:{pid}:{kind}:{day}"
                if db.execute("SELECT 1 FROM decisions WHERE marker=?", (marker,)).fetchone():
                    return
                prior=db.execute("""SELECT r.id,r.day,r.source,r.title,r.uploaded_at FROM records r
                    JOIN decisions d ON d.record=r.id WHERE r.patient=? AND d.marker=?""",
                    (pid,f"demo:{pid}:{kind}:{legacy}")).fetchone()
                if prior and (prior[1:]!=(legacy,"Lake Clinic (sample)",title,None) or
                        db.execute("SELECT 1 FROM decisions WHERE record=? AND marker IS NULL",(prior[0],)).fetchone()):
                    return
                text=f"SYNTHETIC REPORT  /  Lake Clinic  /  CP-{pid:04d}\n{day}   {kind}\n\n{title}\n\n{body}"
                with pymupdf.open() as pdf:
                    pdf.new_page().insert_textbox((50,60,540,790),text,fontsize=12)
                    data=pdf.tobytes(no_new_id=True)
                if prior:
                    rid=prior[0]
                    db.execute("UPDATE records SET day=?,attachment=?,digest=? WHERE id=?",
                               (day,data,hashlib.sha256(data).hexdigest(),rid))
                    db.execute("UPDATE decisions SET at=?,marker=? WHERE record=? AND marker IS NOT NULL",
                               (day,marker,rid))
                    if values:
                        db.execute("UPDATE labs SET payload=? WHERE record=?",(json.dumps(dict(
                            lab="Lake Lab",pages=[dict(text=text,confidence=None)],results=values)),rid))
                    return
                rid=db.execute("""INSERT INTO records(patient,kind,title,day,source,verified,digest,attachment,mime)
                    VALUES(?,?,?,?,'Lake Clinic (sample)',1,?,?,'application/pdf')""",
                    (pid,kind,title,day,hashlib.sha256(data).hexdigest(),data)).lastrowid
                if values:
                    lab=dict(lab="Lake Lab",pages=[dict(text=text,confidence=None)],results=values)
                    db.execute("INSERT INTO labs VALUES (?,?)",(rid,json.dumps(lab)))
                db.execute("INSERT INTO decisions(record,note,at,marker) VALUES (?,?,?,?)",(rid,note,day,marker))

            for i,day in enumerate(["2025-09-01","2025-11-12","2026-01-20"]):
                hb=(["11.8","10.6","11.2"] if pid==1 else ["12.4","12.7","13.1"])[i]
                values=[Reading(name=name,value=v,unit=u,low=lo,high=hi,page=1).result()
                    for name,v,u,lo,hi in [
                    ("Haemoglobin",hb,"g/dL","11.5" if pid==1 else "12","15.5"),
                    ("Glucose",str(84+pid*3+i),"mg/dL","70","110")]]
                note=["Filed baseline values for comparison.","Reviewed the lower haemoglobin with the family and recorded a repeat test.",
                      "Reviewed the rise from 10.6 to 11.2 and kept the low flag open for follow-up."][i] if pid==1 else [
                      "Recorded baseline results.","Reviewed both results against the September panel.","Reviewed the trend and closed the lab review."][i]
                report(day,"Lab report","Blood panel","Lake Lab\n"+"\n".join(
                    "{name} {value} {unit} {low} - {high}".format(**v) for v in values),note,values)

            for day,kind,region,finding,note in [
                ("2025-02-10","CT","Sinuses","Mild mucosal thickening reported","Shared the report with ENT for review."),
                ("2025-03-12","MRI","Right knee","No ligament tear described","Documented the finding at the knee review."),
                ("2025-05-03","Ultrasound","Abdomen","No focal liver lesion described","Reviewed the report at the abdominal follow-up."),
                ("2025-08-16","Bone X-ray","Left wrist","No acute fracture reported","Recorded the wrist findings and arranged a symptom check."),
                ("2026-01-15","Chest X-ray","Frontal chest","No focal consolidation reported","Reviewed the chest report and documented it for comparison.")]:
                report(day,kind,region+" - "+finding,"Impression: "+finding+".\nReport only. No image attached.",note)
