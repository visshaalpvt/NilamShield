import unittest,tempfile,threading,json,sqlite3,urllib.request as U,urllib.error
from pathlib import Path
from urllib.parse import urlencode
import nilam,auth
class Flow(unittest.TestCase):
    def call(s,path,d=None,blob=None,who=None):
        t,c=s.who[who or ('r' if path=='/api/decide' else 'c')]
        body=blob if blob is not None else json.dumps(d).encode() if d is not None else None
        r=U.Request(s.url+path,body,{'Content-Type':'application/octet-stream' if blob is not None else 'application/json','Cookie':'sid='+t,'X-CSRF-Token':c})
        try:
            with U.urlopen(r) as x: return x.status,x.read()
        except urllib.error.HTTPError as e: return e.code,e.read()
    def ok(s,*a):
        code,b=s.call(*a);s.assertEqual(code,200,b);return json.loads(b)
    def start(s):
        t=Path(tempfile.mkdtemp());nilam.DB=t/'db';nilam.STORE=t/'store';auth.core=nilam;auth.Web.log_message=lambda *a:None
        srv=auth.ThreadingHTTPServer(('127.0.0.1',0),auth.Web);threading.Thread(target=srv.serve_forever,daemon=True).start();s.addCleanup(srv.server_close);s.addCleanup(srv.shutdown)
        s.url=f'http://127.0.0.1:{srv.server_port}';q=auth.db();s.who={}
        for k,role in dict(c='coordinator',o='coordinator',r='reviewer',m='manager',a='admin').items():
            auth.create_user(q,k,'test-password-123',role);tok=auth.login(q,k,'test-password-123');s.who[k]=(tok,auth.session(q,tok)['csrf'])
        s.who['anon']=('','')
    def test_workflow(s):
        s.start()
        fm=s.ok('/api/farmer',dict(Full_Name='Test Person',Preferred_Language='Tamil',Village='V',Taluk='T',District='D',by='c'))['id']
        c=dict(Farmer_ID=fm,Holder_Type='Owner',Survey_No='999',Subdivision='1A',Area_Acres='2',Crop='Paddy',Season='Kuruvai',Damage_Type='Flood',by='c')
        s.assertEqual(s.call('/api/case',c)[0],400)  # no consent
        s.ok('/api/consent',dict(Farmer_ID=fm,given='yes',by='c'));cid=s.ok('/api/case',c)['id']
        s.assertEqual(s.call('/api/case',c)[0],400)  # duplicate
        q='/api/upload?'+urlencode(dict(case=cid,type='Land record',name='../a.pdf',by='c',label='office'))
        blob=b'%PDF-1.4 test';ev=s.ok(q,None,blob)['id']
        s.assertEqual(s.call(q,None,blob)[0],400);s.assertEqual(s.call(q,None,b'MZ exe')[0],400)
        s.assertEqual(s.call('/file/'+ev)[1],blob)
        f=dict(Evidence_ID=ev,Field_Name='Survey_No',value='998',page='1',snippet='Survey 998',bbox='0.1,0.1,0.2,0.05',by='c')
        s.assertEqual(s.call('/api/field',dict(f,bbox='0.9,0,0.5,0.1'))[0],400)
        fid=s.ok('/api/field',f)['id']
        mine=lambda:[x for x in s.ok('/api/data')['findings'] if x['Case_ID']==cid and not x['Stale']]
        s.assertEqual([x['Rule_Code'] for x in mine()],['R01'])
        s.ok('/api/correct',dict(Field_ID=fid,value='999',reason='typo',by='c'));s.assertEqual(mine(),[])
        old=[x for x in s.ok('/api/data')['findings'] if x['Case_ID']==cid]
        s.assertEqual((old[0]['Value_B'],old[0]['Stale']),('998',True))
        s.assertEqual(s.call('/api/decide',dict(k=old[0]['Key'],who='r',status='Verified discrepancy',comment=''))[0],400)
        got=s.ok('/api/case?id='+cid);x=[x for x in got['fields'] if x['Field_ID']==fid][0]
        s.assertEqual((x['Original_Value'],x['Corrected_Value'],x['Bbox_X'],len(got['history'])),('998','999',.1,1))
        db=nilam.db()
        for sql in("update field set original='1'","delete from evidence","delete from history"):
            with s.assertRaises(sqlite3.DatabaseError): db.execute(sql)
            db.rollback()
        s.ok('/api/consent',dict(Farmer_ID=fm,given='no',by='c'));s.assertEqual(s.call('/api/field',f)[0],400)
if __name__=="__main__": unittest.main()
