import unittest,subprocess,sys,os,json,urllib.request as U
from urllib.parse import urlencode
from pathlib import Path
from test_intake import Flow
from test_ocr import picture
class Reset(unittest.TestCase):
    call,ok=Flow.call,Flow.ok
    def once(s):
        p=subprocess.Popen([sys.executable,'-W','ignore','demo_env.py','--reset'],stdout=subprocess.PIPE,text=True,env=dict(os.environ,DEMO_PORT='8765'),cwd=Path(__file__).parent)
        try:
            pw=dict(p.stdout.readline().split() for _ in range(2));s.url=p.stdout.readline().strip();s.who={}
            import time;time.sleep(1)
            for key,name in(('c','coordinator'),('r','reviewer')):
                r=U.urlopen(U.Request(s.url+'/api/login',json.dumps(dict(name=name,password=pw[name])).encode(),{'Content-Type':'application/json'}));tok=r.headers['Set-Cookie'].split(';')[0][4:]
                s.who[key]=(tok,'');s.who[key]=(tok,s.ok('/api/me',None,None,key)['csrf'])
            before=len(s.ok('/api/summary',None,None,'r'))
            f=s.ok('/api/farmer',dict(Full_Name='Demo',Preferred_Language='Tamil',Village='V',Taluk='T',District='D'))['id'];s.ok('/api/consent',dict(Farmer_ID=f,given='yes'))
            cid=s.ok('/api/case',dict(Farmer_ID=f,Holder_Type='Owner',Survey_No='125',Subdivision='4C',Area_Acres='2',Crop='Paddy',Season='Kuruvai',Damage_Type='Flood'))['id']
            ev=s.ok('/api/upload?'+urlencode(dict(case=cid,type='Land record',name='l',label='t')),None,picture('PNG','Survey No: 152/4C'))['id'];s.ok('/api/extract',dict(Evidence_ID=ev))
            for x in s.ok('/api/case?id='+cid)['suggestions']: s.ok('/api/review',dict(Suggestion_ID=x['Suggestion_ID'],decision='accept',value=x['Value']))
            c=next(c for c in s.ok('/api/summary') if c['Case_ID']==cid)
            return before,[(x['Rule_Code'],x['Value_A'],x['Value_B']) for x in c['Findings']],c['Missing'],pw['coordinator']
        finally: p.terminate();p.wait();p.stdout.close()
    def test_reset_reproduces(s):
        a,b=s.once(),s.once()
        s.assertEqual(a[:3],(50,[('R01','125','152')],3));s.assertEqual(a[:3],b[:3]);s.assertNotEqual(a[3],b[3])
if __name__=='__main__': unittest.main()
