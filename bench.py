"""Field-level OCR benchmark on GENERATED stand-in pages (or real ones in data/documents). Not real-world accuracy."""
import csv,random,tempfile,collections
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont,ImageFilter
import ocr,nilam
LABEL={v:k for k,v in ocr.LABELS.items() if k not in('name of farmer','survey number')}
def page(fields,kind):
    im=Image.new('L',(1240,900),255);d=ImageDraw.Draw(im);font=ImageFont.load_default(34)
    for i,(n,v) in enumerate(fields):
        y=60+80*i;label=LABEL[n].title();v=v or '______'
        if kind=='table':
            for x in(60,520): d.rectangle((x,y,x+460,y+80),outline=0)
            d.text((80,y+20),label,0,font);d.text((540,y+20),v,0,font)
        else: d.text((80,y+20),f'{label}: {v}',0,font)
    if kind.startswith('rotated'): im=im.rotate(int(kind[7:]),expand=True,fillcolor=255)
    if kind=='low_quality': im=im.resize((620,450)).filter(ImageFilter.GaussianBlur(.8))
    if kind=='noisy':
        r=random.Random(1)
        for _ in range(25000): im.putpixel((r.randrange(1240),r.randrange(900)),r.randrange(160))
    return im
def bench(limit=20):
    docs={}
    for f in nilam.load('extracted_fields'):
        if f['Source_Type']!='Cultivation': docs.setdefault(f['Evidence_ID'],[]).append((f['Field_Name'],f['Original_Value']))
    files={e['Evidence_ID']:nilam.ROOT/'data'/e['File'] for e in nilam.load('evidence') if e['File']}
    sample=list(docs.items())[:limit];real=all(files[e].is_file() for e,_ in sample)
    kinds=['actual'] if real else ['clean','rotated3','rotated90','rotated180','rotated270','low_quality','noisy','table','missing_value']
    with tempfile.TemporaryDirectory() as t:
        for kind in kinds:
            c=collections.Counter()
            for ev,fields in sample:
                if kind=='missing_value': fields=[(n,'' if n=='Crop' else v) for n,v in fields]
                if real: p=files[ev]
                else: p=Path(t)/'p.png';page(fields,kind).save(p)
                got={}
                for n,v,box,snip,conf in ocr.read(p)[0]:
                    truth=dict(fields).get(n)
                    if n not in got or v!=truth: got[n]=(v,conf)  # any wrong suggestion counts as wrong
                for n,v in fields:
                    if not v: continue
                    c['expected']+=1
                    if n not in got: c['missed']+=1
                    elif got[n][0]==v: c['correct']+=1
                    else: c['wrong']+=1;c['wrong_conf80']+=got[n][1]>=.8
                c['invented']+=len(set(got)-{n for n,v in fields if v})
            print(f"{kind:14}"+' '.join(f'{k}={c[k]}' for k in('expected','correct','wrong','wrong_conf80','missed','invented')))
if __name__=='__main__': bench()
