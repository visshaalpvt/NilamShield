import tempfile,ocr,unittest,io,zipfile,json,auth
from urllib.parse import urlencode
from PIL import Image,ImageDraw,ImageFont
from test_intake import Flow
def picture(fmt,*lines):
    im=Image.new('RGB',(1000,400),'white');d=ImageDraw.Draw(im)
    for i,t in enumerate(lines): d.text((60,50+80*i),t,'black',ImageFont.load_default(40))
    b=io.BytesIO();im.save(b,fmt);return b.getvalue()
from pathlib import Path
class OCR(unittest.TestCase):
    start,call,ok=Flow.start,Flow.call,Flow.ok
    def case(s,who,name):
        f=s.ok('/api/farmer',dict(Full_Name=name,Preferred_Language='Tamil',Village='V',Taluk='T',District='D'),None,who)['id']
        s.ok('/api/consent',dict(Farmer_ID=f,given='yes'),None,who)
        return s.ok('/api/case',dict(Farmer_ID=f,Holder_Type='Owner',Survey_No='999',Subdivision='1A',Area_Acres='2',Crop='Paddy',Season='Kuruvai',Damage_Type='Flood'),None,who)['id']
    def up(s,cid,blob,who='c'): return s.ok('/api/upload?'+urlencode(dict(case=cid,type='Land record',name='f',label='t')),None,blob,who)['id']
    def test_suggest_then_confirm(s):
        s.start();cid=s.case('c','A B');mine=lambda:s.ok('/api/case?id='+cid)
        docx=io.BytesIO()
        with zipfile.ZipFile(docx,'w') as z: z.writestr('word/document.xml','<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:p><w:t>Crop: Paddy</w:t></w:p></w:document>')
        for blob in(picture('PNG','Survey No: 998/1A'),picture('PDF','Crop: Paddy'),docx.getvalue()):
            ev=s.up(cid,blob);s.ok('/api/extract',dict(Evidence_ID=ev))
        got=mine()['suggestions'];s.assertEqual(sorted(x['Value'] for x in got),['1A','998','Paddy','Paddy'])
        s.assertEqual(s.ok('/api/data')['findings'],[])
        sid=next(x for x in got if x['Field']=='Survey_No')['Suggestion_ID'];d=dict(Suggestion_ID=sid,decision='accept',value='997')
        s.assertEqual(s.call('/api/review',d,who='o')[0],403);s.assertEqual(s.call('/api/review',d,who='r')[0],403)
        s.ok('/api/review',d);s.assertEqual(s.call('/api/review',d)[0],400)
        f=next(x for x in mine()['fields'] if x['Method'].startswith('tesseract'))
        q=auth.db();sg=q.execute('select evidence_id,page,snippet,bbox,field_id from suggestion where id=?',[sid]).fetchone()
        s.assertEqual(sg,(f['Evidence_ID'],f['Page_No'],f['Snippet'],json.dumps([f['Bbox_'+k] for k in 'XYWH']),f['Field_ID']))
        s.assertTrue(q.execute('select 1 from audit where event=?',[f'Suggestion {sid} accept by c']).fetchone())
        s.assertEqual((f['Original_Value'],f['Corrected_Value']),('998','997'));s.assertGreater(f['Bbox_W'],0)
        s.assertEqual([x['Rule_Code'] for x in s.ok('/api/data')['findings']],['R01'])
    def test_duplicate_across_coordinators(s):
        s.start();a=s.case('c','One');b=s.case('o','Two')
        see=lambda w:[x['Rule_Code'] for x in s.ok('/api/data',None,None,w)['findings'] if x['Case_ID'] in(a,b)]
        s.assertEqual((see('c'),see('o'),see('r')),([],[],['R07']))
        s.assertEqual(s.call('/api/case?id='+b)[0],403)
        alerts=lambda w:s.ok('/api/data',None,None,w)['alerts']
        s.assertEqual((alerts('c'),alerts('o'),alerts('r')),([a],[b],[]))
        s.assertNotIn(b,json.dumps(s.ok('/api/data')))
        s.ok('/api/assign',dict(case=b,name='c'),None,'m');s.assertEqual((see('c'),see('o')),(['R07'],[]))
class Guards(unittest.TestCase):
    def test_blank_and_prose_give_nothing(s):
        line=lambda *w:list(ocr.parse([(t,(x,0,x+.05,.02),.9) for t,x in w]))
        s.assertEqual(line(('Season:',0),('______',.06)),[])
        s.assertEqual(line(('Crop',0),('damage',.06)),[])
        s.assertEqual(line(('Crop',0),('Paddy',.4))[0][:2],('Crop','Paddy'))
class Replay(unittest.TestCase):
    start,call,ok,case,up=Flow.start,Flow.call,Flow.ok,OCR.case,OCR.up
    def test_turned_pages_keep_their_source(s):
        s.start();cid=s.case('c','A B')
        for angle in(90,180,270):
            im=Image.open(io.BytesIO(picture('PNG','Survey No: 998','Crop: Paddy','Season: Kuruvai'))).rotate(angle,expand=True,fillcolor='white')
            b=io.BytesIO();im.save(b,'PNG');ev=s.up(cid,b.getvalue());s.ok('/api/extract',dict(Evidence_ID=ev))
            x=next(x for x in s.ok('/api/case?id='+cid)['suggestions'] if x['Evidence_ID']==ev and x['Field']=='Survey_No')
            s.assertEqual((x['Value'],x['Box']),('998',True))
            box=json.loads(auth.db().execute('select bbox from suggestion where id=?',[x['Suggestion_ID']]).fetchone()[0])
            W,H=im.size;cut=im.crop((int(box[0]*W)-8,int(box[1]*H)-8,int((box[0]+box[2])*W)+8,int((box[1]+box[3])*H)+8)).rotate(-angle,expand=True,fillcolor='white')
            tmp=str(Path(tempfile.gettempdir())/'cut.png');cut.save(tmp);s.assertIn('998',ocr.run('tesseract',tmp,'stdout','--psm','7'))
        path='/api/crop?id='+x['Suggestion_ID']
        s.assertEqual(s.call(path)[1][:4],b'\x89PNG');s.assertEqual(s.call(path,who='o')[0],403);s.assertEqual(s.call(path,who='anon')[0],401)
if __name__=='__main__': unittest.main()
