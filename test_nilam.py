import unittest,sqlite3,nilam
class T(unittest.TestCase):
    def test_normalize(self):
        self.assertEqual(nilam.norm('Crop','Rice'),'paddy')
        self.assertEqual(nilam.norm('Cultivator_Name','RAVI  T'),nilam.norm('Cultivator_Name','T. Ravi'))
    def test_correction_keeps_original(self):
        f={'Original_Value':'1','Corrected_Value':'2'};self.assertEqual((nilam.value(f),f['Original_Value']),('2','1'))
    def test_review_is_add_only(self):
        q=nilam.db(':memory:');q.execute("insert into finding values('k','c','{}')")
        with self.assertRaises(ValueError): nilam.decide(q,'k','a','False alarm','')
        nilam.decide(q,'k','a','False alarm','same parcel')
        with self.assertRaises(sqlite3.DatabaseError): q.execute('delete from decision')
unittest.main()
