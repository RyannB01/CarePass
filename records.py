import sqlite3
from contextlib import contextmanager
from pathlib import Path

DB = Path(__file__).with_name("demo.sqlite")
people = [
    dict(id=1, name="Ananya Rao", dob="2018-03-09", gender="Female", blood="O+", relation="Daughter"),
    dict(id=2, name="Mira Rao", dob="1991-08-21", gender="Female", blood="A+", relation="Self")
]
kinds = ["Allergy","Condition","Procedure","Medication","Lab report","Chest X-ray","Bone X-ray","CT","MRI","Ultrasound","Other"]

@contextmanager
def database():
    db = sqlite3.connect(DB)
    db.row_factory = sqlite3.Row
    try:
        with db:
            yield db
    finally:
        db.close()

def setup():
    with database() as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS decisions(record INTEGER, note TEXT, at TEXT DEFAULT CURRENT_TIMESTAMP, marker TEXT UNIQUE);
        CREATE TABLE IF NOT EXISTS projections(record INTEGER PRIMARY KEY,site TEXT,side TEXT,view TEXT);
        CREATE TABLE IF NOT EXISTS labs(record INTEGER PRIMARY KEY,payload TEXT);
        CREATE TABLE IF NOT EXISTS records(
          id INTEGER PRIMARY KEY, patient INTEGER, kind TEXT, title TEXT, day TEXT,
          source TEXT, verified INTEGER, digest TEXT, attachment BLOB, mime TEXT,
          UNIQUE(patient,digest));
        CREATE TABLE IF NOT EXISTS history(patient INTEGER, event TEXT, at TEXT DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE IF NOT EXISTS lab_orders(
          id TEXT PRIMARY KEY, patient INTEGER NOT NULL, tests TEXT NOT NULL, doctor TEXT NOT NULL,
          lab TEXT NOT NULL, created INTEGER NOT NULL, due INTEGER NOT NULL,
          state TEXT NOT NULL CHECK(state IN ('Open','Submitted','Cancelled')), record INTEGER UNIQUE);
        CREATE INDEX IF NOT EXISTS order_patient ON lab_orders(patient,state);
        CREATE TABLE IF NOT EXISTS access(patient INTEGER,facility TEXT,expires INTEGER,PRIMARY KEY(patient,facility));
        """)
        import providers
        providers.setup(db)
        import family
        family.setup(db,people)
        import merges
        merges.setup(db)
        import disputes
        disputes.setup(db)
        if "facility" not in {r["name"] for r in db.execute("PRAGMA table_info(access)")}:
            db.execute("ALTER TABLE access RENAME TO old_access")
            db.execute("CREATE TABLE access(patient INTEGER,facility TEXT,expires INTEGER,PRIMARY KEY(patient,facility))")
            db.execute("INSERT INTO access SELECT patient,'lake',expires FROM old_access")
            db.execute("DROP TABLE old_access")
        if "facility" not in {r["name"] for r in db.execute("PRAGMA table_info(decisions)")}:
            db.execute("ALTER TABLE decisions ADD COLUMN facility TEXT")
        if "page_count" not in {r["name"] for r in db.execute("PRAGMA table_info(records)")}:
            db.execute("ALTER TABLE records ADD COLUMN page_count INTEGER DEFAULT 1")
            for r in db.execute("SELECT id,attachment FROM records WHERE mime='application/pdf' AND kind!='Lab report'").fetchall():
                db.execute("UPDATE records SET page_count=? WHERE id=?",(pdf_pages(r[1]),r[0]))
        if "uploaded_at" not in {r["name"] for r in db.execute("PRAGMA table_info(records)")}:
            db.execute("ALTER TABLE records ADD COLUMN uploaded_at TEXT")
            db.execute("""UPDATE records SET uploaded_at=(
              SELECT MIN(at) FROM history WHERE history.patient=records.patient
              AND event IN ('Family added record #' || records.id,'Clinic added record #' || records.id)
            )""")
        if not db.execute("SELECT 1 FROM records LIMIT 1").fetchone():
            db.executemany("""INSERT INTO records(patient,kind,title,day,source,verified)
              VALUES(?,?,?,?,?,?)""", [
                (1,"Allergy","Penicillin · facial swelling","2023-08-14","Lake Clinic",1),
                (1,"Condition","Asthma","2022-02-05","Lake Clinic",1),
                (1,"Procedure","Appendectomy","2024-03-12","City Hospital",1),
                (1,"Condition","PMLE","2025-04-15","Lake Clinic",1),
                (1,"Allergy","No known allergies","2025-08-19","Family",0),
                (2,"Procedure","Dental check-up","2025-07-04","Lake Clinic",1)
            ])

def evidence(rows):
    negative = {"no known allergies","none","nka","no allergies"}
    allergy = [r for r in rows if r["kind"]=="Allergy"]
    states = {r["title"].strip().lower().rstrip(".") in negative for r in allergy}
    return len(states)>1



def pdf_pages(data):
    from labs import pymupdf
    try:
        with pymupdf.open(stream=data,filetype="pdf") as pdf:
            return len(pdf) if not pdf.needs_pass else 0
    except (ValueError,RuntimeError,OSError):
        return 0
