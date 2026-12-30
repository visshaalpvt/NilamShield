import unittest
from playwright.sync_api import sync_playwright,expect
from test_intake import Flow
import auth
from test_ocr import OCR,picture
class Browser(unittest.TestCase):
    start,call,ok=Flow.start,Flow.call,Flow.ok
    def test_sign_in_and_out(s):
        s.start();errors=[]
        with sync_playwright() as p:
            b=p.chromium.launch();g=b.new_page();g.on('pageerror',lambda e:errors.append(str(e)));g.goto(s.url)
            def signin(pw):
                g.fill('[name=name]','c');g.fill('[name=password]',pw);g.click('text=Sign in >> nth=-1')
            signin('wrong');expect(g.locator('#m')).to_have_text('Sign-in failed')
            signin('test-password-123');expect(g.locator('text=Sign out')).to_be_visible()
            g.goto(s.url+'/intake');form=g.locator('form[data-k=farmer]')
            for n in('Full_Name','Preferred_Language','Village','Taluk','District'): form.locator(f'[name={n}]').fill('x')
            form.locator('button').click();expect(g.locator('#m')).to_contain_text('Saved: FM-')
            cid=OCR.case(s,'c','A B');OCR.up(s,cid,picture('PNG','Crop: Paddy'));ev=s.ok('/api/case?id='+cid)['evidence'][-1]['Evidence_ID'];s.ok('/api/extract',dict(Evidence_ID=ev))
            g.goto(s.url+'/replay?case='+cid);img=g.locator('article img');expect(img).to_be_visible();g.wait_for_function('document.querySelector("article img").naturalWidth>0')
            g.click('text=Accept');expect(g.locator('article')).to_contain_text('accepted')
            g.click('text=Sign out');expect(g.locator('[name=password]')).to_be_visible()
            g.goto(s.url+'/intake');expect(g.locator('[name=password]')).to_be_visible()
            b.close()
        s.assertEqual(errors,[])
if __name__=='__main__': unittest.main()
