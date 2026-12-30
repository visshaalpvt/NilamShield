import unittest
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
from test_intake import Flow
from test_ocr import picture
OUT=Path(__file__).parent/'demo'
class Demo(unittest.TestCase):
    start,call,ok=Flow.start,Flow.call,Flow.ok
    def test_english(s): s.journey('en',1000)
    def test_tamil_mobile(s): s.journey('ta',390)
    def journey(s,L,width):
        rows=[l.split('\t') for l in (OUT.parent/'static/i18n.tsv').read_text(encoding='utf-8').splitlines()];T={r[0]:r[{'en':1,'ta':2}[L]] for r in rows}
        s.start();OUT.mkdir(exist_ok=True);land=OUT/'land_record.png';land.write_bytes(picture('PNG','Survey No: 152/4C'))
        with sync_playwright() as p:
            b=p.chromium.launch()
            def signin(name):
                g=b.new_page(viewport={'width':width,'height':900});g.add_init_script(f"localStorage.lang='{L}'");g.goto(s.url);g.fill('[name=name]',name);g.fill('[name=password]','test-password-123')
                g.locator('form button').click();expect(g.locator('body>p button')).to_be_visible();return g
            g=signin('c');g.goto(s.url+'/intake')
            def send(kind,**v):
                f=g.locator(f'form[data-k={kind}]')
                for n,x in v.items():
                    el=f.locator(f'[name={n}]')
                    if n=='file': el.set_input_files(x)
                    elif el.evaluate('e=>e.tagName')=='SELECT': el.select_option(x)
                    else: el.fill(x)
                g.evaluate("m.textContent=''");f.locator('button').click();expect(g.locator('#m')).not_to_be_empty()
                t=g.locator('#m').inner_text();s.assertTrue(t.startswith(T['Saved']+': '),t);return t.split(': ',1)[1]
            fm=send('farmer',Full_Name='Demo Farmer',Preferred_Language='Tamil',Village='Demo',Taluk='Demo',District='Demo')
            send('consent',Farmer_ID=fm,given='yes')
            cid=send('case',Farmer_ID=fm,Survey_No='125',Subdivision='4C',Area_Acres='2',Crop='Paddy',Season='Kuruvai',Damage_Type='Flood')
            ev=send('upload',case=cid,type='Land record',label='Synthetic demo copy',file=str(land));send('extract',Evidence_ID=ev)
            g.goto(s.url+'/replay?case='+cid);expect(g.locator('article img').first).not_to_have_js_property('naturalWidth',0)
            while g.locator('button[data-d=accept]').count():
                n=g.locator('button[data-d=accept]').count();g.locator('button[data-d=accept]').first.click();expect(g.locator('button[data-d=accept]')).to_have_count(n-1)
            r=signin('r');r.goto(s.url+'/dashboard');r.locator(f'button:text-is("{cid}")').click();r.click('#s a[href^="/#"]');expect(r.locator('#s h2')).to_contain_text('R01')
            r.select_option('#st','Verified discrepancy');r.click('#s button');expect(r.locator('#msg')).to_contain_text(T['Verified discrepancy'])
            r.goto(s.url+'/dashboard');r.locator(f'button:text-is("{cid}")').click()
            expect(r.locator('#s')).to_contain_text(f"125 {T['and']} 152");expect(r.locator('#s')).to_contain_text(T['hand']);expect(r.locator('#s')).to_contain_text(T['t_doc'].replace('{x}',T['Photo']))
            r.locator('#s').screenshot(path=OUT/f'summary_{L}.png');b.close()
if __name__=='__main__': unittest.main()
