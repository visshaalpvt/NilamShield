"""OCR output is only a suggestion. Rules never read this table."""
import re,json,csv,io,subprocess,tempfile,zipfile,hashlib
from pathlib import Path
from xml.etree import ElementTree as ET
from PIL import Image,ImageOps
import intake
SCHEMA='''create table if not exists suggestion(id text primary key,evidence_id text,name text,value text,page int,bbox text,snippet text,engine text,confidence real,status text default 'pending',field_id text,decided_by text,decided_at text);
create trigger if not exists suggestion_fixed before update of evidence_id,name,value,page,bbox,snippet,engine,confidence on suggestion begin select raise(abort,'immutable');end;
create trigger if not exists suggestion_once before update on suggestion when old.status<>'pending' begin select raise(abort,'already reviewed');end;
create trigger if not exists suggestion_keep before delete on suggestion begin select raise(abort,'kept');end;'''
LABELS={'farmer name':'Farmer_Name','name of farmer':'Farmer_Name','survey no':'Survey_No','survey number':'Survey_No','subdivision':'Subdivision','crop':'Crop','season':'Season','cultivator name':'Cultivator_Name','assessment date':'Assessment_Date','area (acres)':'Area_Acres'}
def run(*a): return subprocess.run(a,capture_output=True,check=True,timeout=60).stdout.decode('utf-8','replace')
def image_lines(path,psm='6'):
    rows=list(csv.DictReader(io.StringIO(run('tesseract',str(path),'stdout','-l','eng','--psm',psm,'tsv')),delimiter='\t',quoting=csv.QUOTE_NONE))
    W,H=next((int(r['width']),int(r['height'])) for r in rows if r['level']=='1');lines={}
    for r in rows:
        if r['level']=='5' and r['text'].strip():
            x,y,w,h=(int(r[k]) for k in('left','top','width','height'))
            lines.setdefault((r['block_num'],r['par_num'],r['line_num']),[]).append((r['text'],(x/W,y/H,(x+w)/W,(y+h)/H),float(r['conf'])/100))
    return list(lines.values())
def read(path):
    """Returns (candidates, angle), merging layout modes 6 and 4. Turns the page only if upright gives nothing."""
    im=ImageOps.exif_transpose(Image.open(path)).convert('RGB');best=({},0);turned=str(path)+'.turn.png'
    for angle in(0,90,270,180):
        im.rotate(angle,expand=True).save(turned);found={}
        for psm in('6','4'):
            for words in image_lines(turned,psm):
                for c in parse(words):
                    key=(c[0],c[1].casefold())
                    if key not in found or (c[4] or 0)>(found[key][4] or 0): found[key]=c
        if len(found)>len(best[0]): best=(found,angle)
        if angle==0 and found: break
    return list(best[0].values()),best[1]
def unrotate(box,angle):
    """Box on the turned page back to the page as displayed."""
    if not box or not angle: return box
    u,v,w,h=box
    return {90:[1-v-h,u,h,w],180:[1-u-w,1-v-h,w,h],270:[v,1-u-w,h,w]}[angle]
def parse(words):
    """words: (text, box or None, confidence or None). Yields field, value, box, snippet, confidence.
    A label may follow other-language text, and needs a colon or a column gap after it."""
    words=[(w[0].strip('|[]'),*w[1:]) for w in words if w[0].strip('|[]')]
    text=' '.join(w[0] for w in words)
    wide=lambda i:bool(words[i][1] and words[i-1][1]) and words[i][1][0]-words[i-1][1][2]>2.5*(words[i-1][1][2]-words[i-1][1][0])/max(len(words[i-1][0]),1)
    for label in sorted(LABELS,key=len,reverse=True):
        pattern=r'(?<![A-Za-z])'+r'\.?\s*'.join(map(re.escape,label.split()))+r'(?![A-Za-z])'
        for m in re.finditer(pattern,text,re.I):
            before=text[:m.start()].rstrip()
            if before and before[-1] not in '/|:-' and before.isascii(): continue  # prose such as "Previous crop:"
            pos=start=0
            while start<len(words) and pos<m.end(): pos+=len(words[start][0])+1;start+=1
            colon=re.match(r'\s*\.?\s*:',text[m.end():])
            if start<len(words) and words[start][0]==':': start+=1
            elif not colon and not(start<len(words) and wide(start)): continue
            used=words[start:start+1]
            for i in range(start+1,len(words)):
                if wide(i): break  # next table cell
                used.append(words[i])
            inline=text[m.end():pos].lstrip(' .:')
            value=' '.join(([inline] if inline else [])+[w[0] for w in ([] if inline else used)]).strip()
            if inline: used=words[start-1:start]  # value glued to the label: keep that word as its source
            box=conf=None
            if used and used[0][1]:
                x0,y0=min(w[1][0] for w in used),min(w[1][1] for w in used)
                box=[x0,y0,max(w[1][2] for w in used)-x0,max(w[1][3] for w in used)-y0];conf=min(w[2] for w in used)
            name=LABELS[label];parts=[(name,value)]
            if name=='Survey_No' and '/' in value: parts=list(zip(['Survey_No','Subdivision'],[x.strip() for x in value.split('/',1)]))
            for n,v in parts:
                if any(c.isalnum() for c in v) and not intake.is_header(v): yield n,v,box,text,conf
            return
def extract(q,store,ev):
    cid,data,sha=intake.row(q,'select case_id,data,sha from evidence where id=?',ev);intake.case_consent(q,cid)
    if not sha: raise ValueError('This record has no stored file')
    if q.execute('select 1 from suggestion where evidence_id=?',[ev]).fetchone(): raise ValueError('Already extracted')
    blob=(store/sha).read_bytes();mime=json.loads(data)['Mime']
    if hashlib.sha256(blob).hexdigest()!=sha: raise ValueError('Integrity check failed')
    found=[];engine='tesseract eng'
    try:
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'in';p.write_bytes(blob)
            if mime.startswith('image'): pages=[(1,read(p))]
            elif mime=='application/pdf':
                run('pdftoppm','-r','200','-l','10','-png',str(p),d+'/p')
                pages=[(n,read(f)) for n,f in enumerate(sorted(Path(d).glob('p-*.png')),1)]
            else:
                with zipfile.ZipFile(p) as z:
                    if z.getinfo('word/document.xml').file_size>5_000_000: raise ValueError('Document is too large')
                    root=ET.fromstring(z.read('word/document.xml'))
                W='{http://schemas.openxmlformats.org/wordprocessingml/2006/main}';engine='docx text'
                pages=[(None,(lambda ls:([c for words in ls for c in parse(words)],0))([[(''.join(t.text or '' for t in par.iter(W+'t')),None,None)] for par in root.iter(W+'p')]))]
    except (subprocess.SubprocessError,OSError,Image.DecompressionBombError,zipfile.BadZipFile,ET.ParseError): raise ValueError('Could not read this file. Enter the fields by hand')
    for page,(candidates,angle) in pages:
        found+=[(page,n,v,unrotate(box,angle),snip,conf) for n,v,box,snip,conf in candidates]
    with q:
        for page,n,v,box,snip,conf in found:
            q.execute('insert into suggestion(id,evidence_id,name,value,page,bbox,snippet,engine,confidence) values(?,?,?,?,?,?,?,?,?)',(intake.new('SG'),ev,n,v,page,json.dumps(box),snip,engine,conf))
        intake.log(q,f'Extraction on {ev}: {len(found)} suggestions')
    return f'{len(found)} suggestions'
def review(q,d):
    sid,decision,by=intake.need(d,'Suggestion_ID','decision','by')
    ev,name,value,page,box,snip,engine,status,cid=intake.row(q,'select s.evidence_id,s.name,s.value,s.page,s.bbox,s.snippet,s.engine,s.status,e.case_id from suggestion s join evidence e on e.id=s.evidence_id where s.id=?',sid)
    intake.case_consent(q,cid)
    if status!='pending' or decision not in('accept','reject'): raise ValueError('Already reviewed or unknown decision')
    final=str(d.get('value','')).strip() or value;fid=None
    rival=q.execute('select 1 from suggestion where evidence_id=? and name=? and value<>? collate nocase',(ev,name,value)).fetchone()
    if decision=='accept' and rival and not str(d.get('value','')).strip(): raise ValueError('Low confidence: check the page and type the value')
    if decision=='accept' and name=='Crop' and not intake.is_header(final) and not intake.known_crop(final) and not str(d.get('value','')).strip(): raise ValueError('Low confidence: check the page and type the value')
    conf=q.execute('select confidence from suggestion where id=?',[sid]).fetchone()[0]
    if decision=='accept' and conf is not None and conf<.8 and not str(d.get('value','')).strip(): raise ValueError('Low confidence: check the page and type the value')
    if decision=='accept': intake.check(name,final)
    with q:
        if decision=='accept':
            fid=intake.add_field(q,ev,name,value,page,snip,json.loads(box),engine+', confirmed')
            if final!=value:
                q.execute('update field set corrected=? where id=?',(final,fid));q.execute('insert into history(field_id,old,new,who,reason) values(?,?,?,?,?)',(fid,value,final,by,'Corrected at confirmation'))
        q.execute("update suggestion set status=?,field_id=?,decided_by=?,decided_at=current_timestamp where id=?",(decision,fid,by,sid))
        intake.log(q,f'Suggestion {sid} {decision} by {by}')
    return fid or sid
