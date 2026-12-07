import unittest
from checker import *
class Tests(unittest.TestCase):
    def test_sample(self):
        r={x[0]:x[-1] for x in compare(extract(SAMPLE_A),extract(SAMPLE_B))}
        self.assertEqual(r['POD'],'불일치');self.assertEqual(r['총중량(KG)'],'일치');self.assertEqual(r['포장 수량'],'불일치');self.assertEqual(r['HS CODE'],'확인 필요')
    def test_empty(self): self.assertTrue(all(r[-1]=='확인 필요' for r in compare({},{})))
    def test_same(self): self.assertTrue(all(r[-1]=='일치' for r in compare(extract(SAMPLE_A),extract(SAMPLE_A))))
    def test_unit(self): self.assertIsNone(normalize('총중량(KG)','12 LB'))
    def test_case(self): self.assertEqual(normalize('POL',' busan '),'BUSAN')
    def test_bad_number(self): self.assertIsNone(normalize('총중량(KG)','abc KG'))
if __name__=='__main__': unittest.main(verbosity=2)

