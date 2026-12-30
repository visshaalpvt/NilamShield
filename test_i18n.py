import unittest
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
from test_intake import Flow
ROOT=Path(__file__).parent
class Lang(unittest.TestCase):
    start=Flow.start
    def test_languages_and_layout(s):
        rows=[l.split('\t') for l in (ROOT/'static/i18n.tsv').read_text(encoding='utf-8').splitlines()]
        s.assertEqual([r for r in rows if len(r)!=4 or not all(r)],[])
        s.start();(ROOT/'demo').mkdir(exist_ok=True)
        with sync_playwright() as p:
            b=p.chromium.launch();g=b.new_page(viewport={'width':1280,'height':800});g.goto(s.url)
            g.fill('[name=name]','r');g.fill('[name=password]','test-password-123');g.locator('form button').click();expect(g.locator('text=Sign out')).to_be_visible()
            g.goto(s.url+'/dashboard');expect(g.locator('#rows tr').first).to_be_visible()
            for code,word in(('en','Total cases'),('ta','மொத்த வழக்குகள்'),('hi','कुल मामले')):
                g.select_option('#lang',code);expect(g.locator('#k')).to_contain_text(word);g.screenshot(path=ROOT/f'demo/{code}.png')
            g.select_option('#lang','en');n=g.locator('#rows tr:visible').count();g.fill('#finder','NS-1010');expect(g.locator('#rows tr:visible')).to_have_count(1);g.fill('#finder','');expect(g.locator('#rows tr:visible')).to_have_count(n);g.select_option('#lang','hi')
            g.reload();expect(g.locator('#k')).to_contain_text('कुल मामले')
            g.set_viewport_size({'width':390,'height':780});g.select_option('#lang','ta')
            s.assertLessEqual(g.evaluate('document.documentElement.scrollWidth'),390);g.screenshot(path=ROOT/'demo/mobile_ta.png');b.close()
if __name__=='__main__': unittest.main()
