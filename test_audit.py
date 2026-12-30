import unittest,sqlite3,nilam,intake
class Audit(unittest.TestCase):
    def test_same_document_is_not_two_sources(s):
        f=[dict(Field_ID=i,Evidence_ID='e',Case_ID='c',Source_Type='Land',Field_Name='Crop',Original_Value=v,Page_No=1,Snippet=v) for i,v in(('1','Paddy'),('2','Maize'))]
        s.assertEqual(nilam.run([{'Case_ID':'c'}],[],f,[])[0],[])
    def test_snapshot_immutable(s):
        q=nilam.db(':memory:');q.execute("insert into finding values('k','c','{}')")
        for sql in("update finding set data='x'","delete from finding","insert or replace into finding values('k','c','x')"):
            with s.assertRaises(sqlite3.DatabaseError): q.execute(sql)
    def test_duplicate_of_imported_case(s):
        q=nilam.db(':memory:');intake.seed(q,nilam.load)
        d=dict(Farmer_ID='FM-0001',Holder_Type='Owner',Survey_No='112',Subdivision='4C',Area_Acres='2.1',Crop='Paddy',Season='Kuruvai',Damage_Type='Flood',by='t')
        with s.assertRaisesRegex(ValueError,'Duplicate'): intake.case(q,d)
unittest.main()
