import unittest,io,wave,json
from urllib.parse import urlencode
from playwright.sync_api import sync_playwright,expect
from test_intake import Flow
from test_ocr import picture
import voice,auth,nilam
def wav():
    b=io.BytesIO()
    with wave.open(b,'wb') as w: w.setnchannels(1);w.setsampwidth(2);w.setframerate(16000);w.writeframes(b'\0\0'*1600)
    return b.getvalue()
class Voice(unittest.TestCase):
    start,call,ok=Flow.start,Flow.call,Flow.ok
    def setUp(s):
        voice.MODE='fake';s.addCleanup(setattr,voice,'MODE','off');s.start()
        s.f=s.ok('/api/farmer',dict(Full_Name='Voice Test',Preferred_Language='Tamil',Village='V',Taluk='T',District='D'))['id'];s.ok('/api/consent',dict(Farmer_ID=s.f,given='yes'))
    def draft(s):
        c=s.ok('/api/voice_consent',dict(Farmer_ID=s.f,agreed=True))['id']
        return s.ok('/api/voice?'+urlencode(dict(Farmer_ID=s.f,consent=c)),None,wav())['id']
    def count(s): return auth.db().execute('select count(*) from kase where farmer_id=?',[s.f]).fetchone()[0]
    def test_server_rules(s):
        q='/api/voice?'+urlencode(dict(Farmer_ID=s.f,consent='nope'))
        for who,code in(('anon',401),('r',403),('o',403)): s.assertEqual(s.call(q,blob=wav(),who=who)[0],code)
        s.assertEqual(s.call(q,blob=wav())[0],400)
        s.assertEqual(s.ok('/api/voice_consent',dict(Farmer_ID=s.f,agreed=False))['id'],'')
        d=s.draft();s.assertEqual(d['fields']['Survey_No'],'125')
        body=dict(d['fields'],Farmer_ID=s.f,Holder_Type='Owner',Survey_No='126',Transcript='forged',voice_draft=d['draft'])
        s.assertEqual(s.call('/api/case',body)[0],400);s.assertEqual(s.call('/api/case',dict(body,confirmed='yes',voice_draft='bad'))[0],400);s.assertEqual(s.count(),0)
        cid=s.ok('/api/case',dict(body,confirmed='yes'))['id'];got=s.ok('/api/case?id='+cid)
        f={x['Field_Name']:x for x in got['fields']}
        s.assertEqual((f['Survey_No']['Original_Value'],f['Survey_No']['Corrected_Value'],len(got['history'])),('125','126',1))
        s.assertTrue(f['Crop']['Method'].startswith('Voice'));s.assertEqual(f['Farmer_Name']['Method'],'Manual')
        e=got['evidence'][0];s.assertEqual((e['Input_Method'],e['Recogniser']),('voice','fake'));s.assertNotIn('forged',json.dumps(got))
        s.assertNotIn('forged',auth.db().execute('select data from kase where id=?',[cid]).fetchone()[0])
        s.assertFalse(nilam.STORE.exists())
        s.assertEqual(s.call('/api/case',dict(body,confirmed='yes',Survey_No='127'))[0],400)  # one use
    def test_expiry_and_off_switch(s):
        d=s.draft();voice.drafts[d['draft']]['at']-=voice.TTL+1
        s.assertEqual(s.call('/api/case',dict(d['fields'],Farmer_ID=s.f,Holder_Type='Owner',voice_draft=d['draft'],confirmed='yes'))[0],400)
        voice.MODE='off';s.assertEqual(s.call('/api/voice_consent',dict(Farmer_ID=s.f,agreed=True))[0],400)
        s.ok('/api/case',dict(Farmer_ID=s.f,Holder_Type='Owner',Survey_No='5',Subdivision='1',Area_Acres='1',Crop='Paddy',Season='Samba',Damage_Type='Flood'))
    def test_browser(s):
        with sync_playwright() as p:
            b=p.chromium.launch(args=['--use-fake-ui-for-media-stream','--use-fake-device-for-media-stream'])
            c=b.new_context(permissions=['microphone']);c.add_cookies([dict(name='sid',value=s.who['c'][0],url=s.url)]);g=c.new_page();sent=[];g.on('request',lambda r:sent.append(r.url));g.add_init_script("window.mic=0;const f=navigator.mediaDevices.getUserMedia.bind(navigator.mediaDevices);navigator.mediaDevices.getUserMedia=a=>(window.mic++,f(a))");g.goto(s.url+'/intake')
            form=g.locator('form[data-k=case]');form.locator('[name=Farmer_ID]').fill(s.f)
            g.click('#vs');expect(g.locator('body')).to_contain_text('Audio is discarded');g.click('#vn');expect(g.locator('#vs')).to_be_visible()
            s.assertEqual((g.evaluate('window.mic'),[u for u in sent if '/api/voice?' in u]),(0,[]))
            g.click('#vs');g.click('#vy');g.wait_for_timeout(700);g.click('#vx');expect(g.locator('#vt')).to_contain_text('Survey number 125')
            form.locator('[name=Holder_Type]').select_option('Owner');save=form.locator('button:text-is("Create case")')
            save.click();expect(g.locator('#m')).to_contain_text('Confirm');s.assertEqual(s.count(),0)
            form.locator('[name=confirmed]').check();save.click();expect(g.locator('#m')).to_contain_text('Saved');expect(g.locator('#vs')).to_be_visible();s.assertEqual(s.count(),1);b.close()
    def test_switched_off(s):
        voice.MODE='off';errors=[]
        with sync_playwright() as p:
            b=p.chromium.launch();c=b.new_context();c.add_cookies([dict(name='sid',value=s.who['c'][0],url=s.url)]);g=c.new_page();g.on('pageerror',lambda e:errors.append(str(e)))
            g.goto(s.url+'/intake');g.wait_for_timeout(700);s.assertEqual((g.locator('#vs').count(),g.locator('form[data-k=case]').count(),errors),(0,1,[]));b.close()
    def test_screens(s):
        out=nilam.ROOT/'demo';out.mkdir(exist_ok=True)
        with sync_playwright() as p:
            b=p.chromium.launch(args=['--use-fake-ui-for-media-stream','--use-fake-device-for-media-stream'])
            def page(who,path,lang):
                c=b.new_context(permissions=['microphone'],viewport={'width':900,'height':800});c.add_init_script(f"localStorage.lang='{lang}'")
                c.add_cookies([dict(name='sid',value=s.who[who][0],url=s.url)]);g=c.new_page();g.goto(s.url+path);g.wait_for_timeout(900);return g
            for lang in('ta','hi'):
                g=page('c','/intake',lang);g.locator('form[data-k=case] [name=Farmer_ID]').fill(s.f);g.click('#vs');g.wait_for_timeout(200)
                g.locator('#vy').locator('..').screenshot(path=out/f'voice_consent_{lang}.png');g.click('#vy');g.wait_for_timeout(700);g.click('#vx');g.wait_for_selector('#vt')
                g.locator('#vt').locator('..').screenshot(path=out/f'voice_draft_{lang}.png')
            d=s.draft();cid=s.ok('/api/case',dict(d['fields'],Farmer_ID=s.f,Holder_Type='Owner',voice_draft=d['draft'],confirmed='yes'))['id']
            ev=s.ok('/api/upload?'+urlencode(dict(case=cid,type='Land record',name='l',label='t')),None,picture('PNG','Survey No: 152/4C'))['id'];s.ok('/api/extract',dict(Evidence_ID=ev))
            for x in s.ok('/api/case?id='+cid)['suggestions']: s.ok('/api/review',dict(Suggestion_ID=x['Suggestion_ID'],decision='accept',value=x['Value']))
            g=page('r','/dashboard','ta');g.locator(f'button:text-is("{cid}")').click();expect(g.locator('#s')).to_contain_text('(OCR)');g.locator('#s').screenshot(path=out/'voice_summary_ta.png')
            g.click('#s a[href^="/#"]');expect(g.locator('#s h2')).to_contain_text(cid);g.locator('#s').screenshot(path=out/'voice_finding_ta.png');b.close()
if __name__=='__main__': unittest.main()
