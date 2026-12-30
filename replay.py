"""Source crops and review-priority flags. Originals are only read."""
import io,json,hashlib,tempfile,subprocess
from pathlib import Path
from PIL import Image,ImageDraw,ImageOps
import intake
def crop(q,store,sid):
    page,box,data,sha=intake.row(q,'select s.page,s.bbox,e.data,e.sha from suggestion s join evidence e on e.id=s.evidence_id where s.id=?',sid)
    box=json.loads(box)
    if not box: raise ValueError('No source box for this value')
    blob=(store/sha).read_bytes()
    if hashlib.sha256(blob).hexdigest()!=sha: raise ValueError('Integrity check failed')
    if json.loads(data)['Mime']=='application/pdf':
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'in';p.write_bytes(blob)
            try: subprocess.run(['pdftoppm','-r','200','-f',str(page),'-l',str(page),'-png','-singlefile',str(p),d+'/p'],check=True,timeout=60)
            except (OSError,subprocess.SubprocessError): raise ValueError('Source preview needs pdftoppm (Poppler). Open the original instead')
            blob=Path(d,'p.png').read_bytes()
    im=ImageOps.exif_transpose(Image.open(io.BytesIO(blob))).convert('RGB');W,H=im.size
    x,y,w,h=box[0]*W,box[1]*H,box[2]*W,box[3]*H;ImageDraw.Draw(im).rectangle((x-4,y-4,x+w+4,y+h+4),outline='red',width=3)
    m=max(w,h)*2;out=io.BytesIO();im.crop((int(max(0,x-m)),int(max(0,y-m)),int(min(W,x+w+m)),int(min(H,y+h+m)))).save(out,'PNG')
    return out.getvalue()
def flags(s,all_,confirmed,norm):
    """Reasons to look closely. Not a probability, and not a verdict."""
    out=[]
    if s['Confidence'] is not None and s['Confidence']<.8: out.append('Low OCR score')
    try: intake.check(s['Field'],s['Value'])
    except ValueError: out.append('Invalid format for this field')
    n=lambda v:norm(s['Field'],v)
    if any(x['Field']==s['Field'] and x['Evidence_ID']==s['Evidence_ID'] and n(x['Value'])!=n(s['Value']) for x in all_): out.append('This file gives two values')
    if any(f['Field_Name']==s['Field'] and f['Evidence_ID']!=s['Evidence_ID'] and n(f['Corrected_Value'] or f['Original_Value'])!=n(s['Value']) for f in confirmed): out.append('Differs from another record')
    if s['Field']=='Crop' and not intake.known_crop(s['Value']): out.append('Not in the known crop list')
    if s['Page'] is None: out.append('No source image')
    return out
