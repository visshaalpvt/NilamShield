import unittest,json
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
from test_intake import Flow
from test_ocr import OCR
import ocr,intake,auth
ROOT=Path(__file__).parent;FIX=(ROOT/'fixtures/bilingual_standin.png').read_bytes()
def line(*w,conf=.95): return [(n,v) for n,v,*_ in ocr.parse([(t,(x,0,x+.009*len(t),.02),conf) for t,x in w])]
class Parser(unittest.TestCase):
    def test_lines(s):
        for words,want in(
          ((('Crop:',0),('Paddy',.08)),[('Crop','Paddy')]),
          ((('பயிர்',0),('Crop:',.1),('Paddy',.18)),[('Crop','Paddy')]),
          ((('uuwig',0),('/',.07),('Crop',.09),('Paddy',.5)),[('Crop','Paddy')]),
          ((('Crop',0),('Area',.3),('Damage',.6)),[]),
          ((('Crop',0),('Paddy',.3),('2.5',.6)),[('Crop','Paddy')]),
          ((('Paddy',0),('2.5',.3),('60%',.6)),[]),
          ((('Previous',0),('crop:',.09),('Maize',.16)),[]),
          ((('Crop',0),('damage',.045)),[])): s.assertEqual(line(*words),want,words)
    def test_joined_value_keeps_its_box(s):
        c=next(ocr.parse([('Crop:Paddy',(.1,.1,.2,.02),.9)]));s.assertEqual((c[1],c[4]),('Paddy',.9));s.assertTrue(c[2])
    def test_header_is_never_a_crop(s):
        for v in('Area Damage','Area','Season','Survey No'):
            with s.assertRaises(ValueError): intake.check('Crop',v)
class Fixed(unittest.TestCase):
    start,call,ok,case,up=Flow.start,Flow.call,Flow.ok,OCR.case,OCR.up
    def test_bilingual_form(s):
        s.start();cid=s.case('c','A B');ev=s.up(cid,FIX);s.ok('/api/extract',dict(Evidence_ID=ev))
        got=s.ok('/api/case?id='+cid)['suggestions'];v={(x['Field'],x['Value']) for x in got}
        s.assertNotIn('Area Damage',[x['Value'] for x in got])
        s.assertEqual(v,{('Farmer_Name','Ravi Kumar'),('Survey_No','462'),('Subdivision','2B'),('Crop','Paddy'),('Season','Kuruvai'),('Assessment_Date','2026-08-12')})
        s.assertTrue(all(x['Box'] and x['Snippet'] for x in got))
    def test_unknown_and_low_confidence_need_typing(s):
        s.start();cid=s.case('c','A B');ev=s.up(cid,FIX);q=auth.db()
        for i,(val,conf) in enumerate((('Quinoa',.97),('Paddy',.4))):
            with q: q.execute("insert into suggestion(id,evidence_id,name,value,page,bbox,snippet,engine,confidence) values(?,?,'Crop',?,1,'[0,0,0.1,0.1]','x','t',?)",(f'SG-{i}',ev,val,conf))
            s.assertEqual(s.call('/api/review',dict(Suggestion_ID=f'SG-{i}',decision='accept',value=''))[0],400,val)
            s.ok('/api/review',dict(Suggestion_ID=f'SG-{i}',decision='accept',value=val))
    def test_conflicting_readings_need_typing(s):
        s.start();cid=s.case('c','A B');ev=s.up(cid,FIX);q=auth.db()
        for i,val in enumerate(('462','482')):
            with q: q.execute("insert into suggestion(id,evidence_id,name,value,page,bbox,snippet,engine,confidence) values(?,?,'Survey_No',?,1,'null','x','t',.99)",(f'SG-{i}',ev,val))
        s.assertEqual(s.call('/api/review',dict(Suggestion_ID='SG-0',decision='accept',value=''))[0],400)
        s.ok('/api/review',dict(Suggestion_ID='SG-0',decision='accept',value='462'))
    def test_replay_navigation(s):
        s.start();cid=s.case('c','A B');ev=s.up(cid,FIX);s.ok('/api/extract',dict(Evidence_ID=ev));(ROOT/'demo').mkdir(exist_ok=True)
        s.assertEqual(s.call('/api/case?id=NS-none',who='r')[0],404);s.assertEqual(s.call('/api/case?id='+cid,who='o')[0],403)
        with sync_playwright() as p:
            b=p.chromium.launch()
            def page(who,path):
                c=b.new_context(viewport={'width':1200,'height':850});c.add_cookies([dict(name='sid',value=s.who[who][0],url=s.url)]);g=c.new_page();g.goto(s.url+path);return g
            g=page('c','/dashboard');g.locator('#rows a').first.click();expect(g.locator('article')).to_have_count(6);g.screenshot(path=ROOT/'demo/fix_replay.png')
            for who,path,word in(('c','/replay?case='+ev,'evidence ID'),('c','/replay?case=','starts with NS-'),('r','/replay?case=NS-none','Case not found'),('o','/replay?case='+cid,'available to you')):
                g=page(who,path);expect(g.locator('#m')).to_contain_text(word);s.assertEqual(g.locator('article').count(),0)
            g=page('c','/intake');g.fill('#c',ev);g.click('text=Check OCR values for the case below');expect(g.locator('#m')).to_contain_text('evidence ID');g.screenshot(path=ROOT/'demo/fix_intake_id.png')
            g=page('c','/replay?case='+cid);g.locator('article',has_text='Kuruvai').locator('[data-d=accept]').first.click();expect(g.locator('#m')).to_have_text('Saved');b.close()
        s.assertEqual(auth.db().execute("select name,original from field where method like 'tesseract%'").fetchall(),[('Season','Kuruvai')])
if __name__=='__main__': unittest.main()
