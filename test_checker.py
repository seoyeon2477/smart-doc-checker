import unittest,tempfile
from pathlib import Path
from checker import *
class Tests(unittest.TestCase):
 def test_samples(self):
  r={x[0]:x[-1] for x in compare(extract(SAMPLE_A),extract(SAMPLE_B))};self.assertEqual(r['POD'],'불일치');self.assertEqual(r['HS CODE'],'일치');self.assertEqual(r['총중량(KG)'],'일치');self.assertEqual(r['BL 번호'],'확인 필요');self.assertEqual(r['컨테이너별 중량'],'일치')
 def test_excel(self):
  from openpyxl import Workbook
  with tempfile.TemporaryDirectory() as t:
   p=Path(t)/'sample.xlsx';w=Workbook();w.active.append(['INV NO','DEMO-001']);w.create_sheet('Totals').append(['GROSS WEIGHT',12000]);w.save(p);a=extract(read_document(p));self.assertEqual(a['INVOICE NO'],'DEMO-001');self.assertEqual(a['총중량(KG)'],'12000')
 def test_encrypted(self):
  with tempfile.TemporaryDirectory() as t:
   p=Path(t)/'x.xlsx';p.write_bytes(bytes.fromhex('D0CF11E0A1B11AE1'));self.assertRaises(ValueError,read_document,p)
 def test_conflict(self):self.assertEqual(extract('GWT: 1\nGWT: 2')['총중량(KG)'],'')
 def test_seal(self):self.assertNotEqual(normalize('SEAL NO','ABCU1234567=A'),normalize('SEAL NO','ABCU1234567=B'))
if __name__=='__main__':unittest.main()
