import unittest,json,auth
from test_intake import Flow
class Security(unittest.TestCase):
    start,call,ok=Flow.start,Flow.call,Flow.ok
    def test_access(s):
        s.start();q=auth.db()
        for path in('/api/data','/api/case?id=NS-1001','/documents/NS-1001_land.png','/api/config'):
            s.assertEqual(s.call(path,who='anon')[0],401,path)
        for who in('c','a'): s.assertEqual(s.call('/api/case?id=NS-1001',who=who)[0],403)
        s.assertEqual(s.ok('/api/data')['findings'],[])
        s.ok('/api/assign',dict(case='NS-1001',name='c'),None,'m')
        s.assertEqual(s.call('/api/case?id=NS-1001')[0],200)
        for who,path in(('o','/api/case?id=NS-1001'),('c','/api/case?id=NS-1002')): s.assertEqual(s.call(path,who=who)[0],403)
        for who,path,d in(('o','/api/correct',dict(Field_ID='XF-0001',value='1',reason='x')),('o','/api/field',dict(Evidence_ID='EV-0001')),
          ('c','/api/decide',dict(k='x')),('m','/api/decide',dict(k='x')),('r','/api/correct',{}),('m','/api/user',{})):
            s.assertEqual(s.call(path,d,who=who)[0],403,(who,path))
        s.assertEqual(s.call('/api/upload?case=NS-1001',blob=b'%PDF-',who='o')[0],403)
        s.assertEqual(s.call('/api/config',who='a')[0],200)
        tok,csrf=s.who['c'];s.who['bad']=(tok,'wrong')
        s.assertEqual(s.call('/api/farmer',{},who='bad')[0],403)
        s.ok('/api/logout',{});s.assertEqual(s.call('/api/data')[0],401)
        s.ok('/api/disable',dict(name='r'),None,'a');s.assertEqual(s.call('/api/data',who='r')[0],401)
    def test_passwords_and_lockout(s):
        s.start();q=auth.db()
        s.assertTrue(q.execute("select hash from user where name='c'").fetchone()[0].startswith('$argon2id$'))
        for _ in range(5):
            with s.assertRaises(ValueError): auth.login(q,'c','wrong')
        with s.assertRaises(ValueError): auth.login(q,'c','test-password-123')
if __name__=='__main__': unittest.main()
