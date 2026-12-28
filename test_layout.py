import unittest
import labs,layout

def rows(*lines):
    words=[]
    for n,line in enumerate(lines):
        for i,text in enumerate(line):
            words.append(f"5\t1\t1\t1\t{n}\t{i}\t{i*130}\t{50*n}\t40\t18\t97\t{text}")
    return layout.detect("\n".join(words[::-1]),labs.TESTS,labs.NUM)

class Tables(unittest.TestCase):
    def test_two_baselines(self):
        self.assertEqual(rows(['WBC','6','other'],['FIHGB','145','g/L','120-160']),['Haemoglobin 145 g/L 120-160'])
    def test_stray_hgb(self):
        self.assertEqual(rows(['FIHGB','145','g/L','120-160']),[])
    def test_wrong_unit(self):
        self.assertEqual(rows(['Glucose','145','g/L','120-160']),[])
    def test_never_assign_gender(self):
        self.assertEqual(rows(['Hb','15.4','gm/dl','M:','14-18']),['Haemoglobin 15.4 g/dL'])
    def test_same_pass_is_not_two_votes(self):
        row="Glucose 70 mg/dL"
        result=list(labs.reconcile(dict(text=row,alternates=[''],tables=[[row],[]]),1))
        self.assertTrue(result[0]['disputed'])
    def test_conflicting_layout(self):
        row="Glucose 70 mg/dL"
        result=list(labs.reconcile(dict(text=row,alternates=[row],tables=[['Glucose 7 mg/dL'],[]]),1))
        self.assertTrue(all(r['disputed'] for r in result))
    def test_consensus(self):
        row="Glucose 70 mg/dL"
        result=list(labs.reconcile(dict(text='',alternates=[''],tables=[[row],[row]]),1))
        self.assertEqual(result[0]['value'],'70')
