"""Hosted test entry point. Synthetic contracts plus the committed chemical receipt."""
import copy
import importlib.util
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
MODULE=ROOT/"rail/materials_research/chemical_system/compare_receipts.py"
spec=importlib.util.spec_from_file_location("materials_compare_review",MODULE)
m=importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
class TestMaterialsContract(unittest.TestCase):
    def folds(self):
        return [{"fold":i,"heldout":2,"support":1,"fallback":1} for i in range(5)]
    def test_valid_folds(self):
        m.validate_folds(self.folds(),10)
    def test_malformed_folds(self):
        for field,value in [("fold",3),("fold",False),("heldout",True),("heldout",2.0),("support",-1),("fallback",0)]:
            with self.subTest(field=field,value=value):
                rows=self.folds();rows[4][field]=value
                with self.assertRaises(ValueError):m.validate_folds(rows,10)
        with self.assertRaises(ValueError):m.validate_folds(self.folds(),9)
    def test_valid_graph(self):
        m.validate_graph([{"id":"dataset"},{"id":"fold"}],[{"from":"dataset","to":"fold","type":"contains"}],2,1)
    def test_malformed_graphs(self):
        a=[{"id":"dataset"},{"id":"fold"}]
        b={"from":"dataset","to":"fold","type":"contains"}
        cases=[([{"id":"dataset"},{"id":"dataset"}],[b],2,1),
               (a,[{**b,"to":"unknown"}],2,1),
               (a,[{**b,"to":"dataset"}],2,1),
               (a,[b,b],2,2),
               (a,[{**b,"type":""}],2,1),
               (a,[b],2,2)]
        for nodes,edges,n,e in cases:
            with self.subTest(nodes=nodes,edges=edges,n=n,e=e):
                with self.assertRaises(ValueError):m.validate_graph(nodes,edges,n,e)
    def test_exact_chemical_receipt(self):
        receipt=m.read(MODULE.parent/"RECEIPT.json",m.NEW)
        y=receipt["result"]
        row=m.row("Chemical system",y,y["mae"]["global"],y["mae"]["space_group"],y["mae"]["shuffled_space_group"],False)
        self.assertEqual((row["rows"],row["support"],row["fallback"]),(1056,932,124))
        self.assertEqual(row["improvement_percent"],"6.06")
        self.assertEqual(receipt["authority"],"NONE")
    def test_exact_chemical_malformed_count(self):
        r=m.read(MODULE.parent/"RECEIPT.json",m.NEW)["result"]
        for key,value in [("fold",False),("train",812.0),("test",True)]:
            y=copy.deepcopy(r);y["folds"][0][key]=value
            with self.subTest(key=key,value=value):
                with self.assertRaises(ValueError):m.row("Chemical system",y,y["mae"]["global"],y["mae"]["space_group"],y["mae"]["shuffled_space_group"],False)
if __name__=="__main__":
    unittest.main()
