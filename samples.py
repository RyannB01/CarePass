from labs import pymupdf, ROOT
samples=ROOT/"public"/"examples"
samples.mkdir(parents=True,exist_ok=True)
for month,hb,a1,c in [("01","12.6","5.4","0.8"),("04","12.1","5.6","0.9"),("07","11.4","5.9","1.0")]:
    with pymupdf.open() as doc:
        p=doc.new_page(width=520,height=290)
        lines=["DEMO LAB    /    Synthetic training report",f"Sample date  2025-{month}-10",
            f"Haemoglobin   {hb} g/dL   12.0 - 16.0",f"HbA1c   {a1} %   4.0 - 5.7",
            f"Creatinine   {c} mg/dL   0.6 - 1.2"]
        for i,line in enumerate(lines):
            p.insert_text((30,45+i*45),line,fontsize=18)
        if month=="07":
            p.get_pixmap(matrix=pymupdf.Matrix(3,3)).save(str(samples/"2025-07-10.png"))
        else:
            doc.save(str(samples/f"2025-{month}-10.pdf"))
