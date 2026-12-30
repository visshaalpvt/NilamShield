import unittest
from pathlib import Path
from playwright.sync_api import sync_playwright
from test_intake import Flow
ALL={'/dashboard','/intake','/','/admin'}
SEES={'c':ALL-{'/admin'},'r':{'/dashboard','/'},'m':ALL}
class Roles(unittest.TestCase):
    start,call=Flow.start,Flow.call
    def test_navigation_values_and_hindi(s):
        s.start();out=Path(__file__).parent/'demo'
        with sync_playwright() as p:
            b=p.chromium.launch()
            def page(who,path,lang):
                c=b.new_context(viewport={'width':1000,'height':800});c.add_init_script(f"localStorage.lang='{lang}'")
                c.add_cookies([dict(name='sid',value=s.who[who][0],url=s.url)]);g=c.new_page();g.goto(s.url+path);g.wait_for_timeout(900);return g
            for who,want in SEES.items():
                g=page(who,'/dashboard','en');s.assertEqual({a.get_attribute('href') for a in g.locator('aside a').all() if a.is_visible()},want,who)
            g=page('a','/dashboard','en');s.assertEqual(g.url,s.url+'/admin')
            for lang in('ta','hi'):
                g=page('c','/intake',lang)
                got=g.eval_on_selector_all('select[name=Holder_Type] option','o=>o.map(x=>x.value)');s.assertEqual(got,['Owner','Tenant','Sharecropper'])
                s.assertIn('Land record',g.eval_on_selector_all('select[name=type] option','o=>o.map(x=>x.value)'))
                s.assertNotIn('Owner',g.locator('select[name=Holder_Type]').inner_text())
            s.call('/api/assign',dict(case='NS-1001',name='c'),None,'m')
            for name,path in(('intake','/intake'),('findings','/'),('replay','/replay?case=NS-1001')):
                page('r' if name=='findings' else 'c',path,'hi').screenshot(path=out/f'hi_{name}.png')
            anon=b.new_page()
            for path in ALL|{'/replay'}: anon.goto(s.url+path);s.assertEqual(anon.locator('input[type=password]').count(),1,path)
            b.close()
if __name__=='__main__': unittest.main()
