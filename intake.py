"""Intake and evidence. Every function validates, writes and audits in one transaction."""
import csv,re,json,uuid,hashlib,datetime,io,zipfile
FIELDS=['Farmer_Name','Survey_No','Subdivision','Crop','Season','Cultivator_Name','Assessment_Date','Area_Acres']
TYPES=['Cultivation record','Land record','Assessment record','Receipt','Application','Photo','Field note']
SCHEMA='''
create table if not exists farmer(id text primary key,data text,consent int,consent_date text);
create table if not exists kase(id text primary key,farmer_id text references farmer,data text,dupkey text unique);
create table if not exists evidence(id text primary key,case_id text references kase,data text,sha text,unique(case_id,sha));
create table if not exists field(id text primary key,evidence_id text references evidence,name text,original text not null,corrected text,page int,bbox text,snippet text,method text);
create table if not exists history(id integer primary key,field_id text,old text,new text,who text,reason text,at text default current_timestamp);
create table if not exists external_id(entity text,internal_id text,system text,external_id text,primary key(entity,internal_id,system),unique(system,entity,external_id));
create trigger if not exists original_fixed before update of original,evidence_id,name on field begin select raise(abort,'original is immutable');end;
create trigger if not exists field_keep before delete on field begin select raise(abort,'fields are kept');end;
create trigger if not exists evidence_fixed before update on evidence begin select raise(abort,'evidence is immutable');end;
create trigger if not exists evidence_keep before delete on evidence begin select raise(abort,'evidence is kept');end;
create trigger if not exists history_u before update on history begin select raise(abort,'add-only');end;
create trigger if not exists history_d before delete on history begin select raise(abort,'add-only');end;
'''
HEADERS=set('farmer name survey no number subdivision crop season cultivator assessment date area acres damage type field details particulars'.split())
def is_header(v):
    words=re.findall(r'[a-z]+',str(v).lower());return bool(words) and all(w in HEADERS for w in words) and not re.search(r'\d',str(v))
def known_crop(v):
    from pathlib import Path
    return str(v).strip().casefold() in (Path(__file__).parent/'data/crops.txt').read_text(encoding='utf-8').split()
def new(p): return f'{p}-{uuid.uuid4().hex[:10]}'
def need(d,*k):
    for x in k:
        if not str(d.get(x,'')).strip(): raise ValueError(f'{x} is required')
    return [str(d[x]).strip() for x in k]
def log(q,e): q.execute('insert into audit(event) values(?)',[e])
def row(q,sql,*a):
    r=q.execute(sql,a).fetchone()
    if not r: raise ValueError('Record not found')
    return r
def consented(q,fid):
    if not row(q,'select consent from farmer where id=?',fid)[0]: raise ValueError('Farmer consent is required')
def case_consent(q,cid): consented(q,row(q,'select farmer_id from kase where id=?',cid)[0])
def farmer(q,d):
    need(d,'Full_Name','Village','Taluk','District','Preferred_Language','by');i=new('FM')
    with q:
        q.execute('insert into farmer values(?,?,0,null)',(i,json.dumps(d)));log(q,f'Farmer {i} registered by {d["by"]}')
    return i
def consent(q,d):
    fid,by=need(d,'Farmer_ID','by');on=d.get('given') in(True,'yes');row(q,'select 1 from farmer where id=?',fid)
    with q:
        q.execute('update farmer set consent=?,consent_date=? where id=?',(on,datetime.date.today().isoformat(),fid))
        log(q,f'Consent {"given" if on else "withdrawn"} for {fid}, recorded by {by}')
    return fid
def check(name,v):
    if name=='Crop' and is_header(v): raise ValueError('That is a column heading, not a crop')
    if name=='Assessment_Date': datetime.date.fromisoformat(v)
    if name=='Survey_No' and not re.fullmatch(r'\d{1,5}',v): raise ValueError('Survey_No must be 1 to 5 digits')
    if name=='Area_Acres' and not 0<float(v)<10000: raise ValueError('Area must be above 0')
def add_field(q,ev,name,value,page=1,snippet='',bbox=None,method='Manual',fid=None):
    i=fid or new('XF')
    q.execute('insert into field values(?,?,?,?,null,?,?,?,?)',(i,ev,name,value,page,json.dumps(bbox),snippet,method));return i
def case(q,d):
    import voice
    draft_id,confirmed=d.get('voice_draft'),d.get('confirmed')
    d={k:d[k] for k in('Farmer_ID','Holder_Type','Survey_No','Subdivision','Area_Acres','Crop','Season','Damage_Type','Period_From','Period_To','Coordinator','by') if k in d}
    if draft_id is not None and confirmed!='yes': raise ValueError('Confirm the voice values with the farmer before saving')
    fid,holder,sn,sub,area,crop,season,damage,by=need(d,'Farmer_ID','Holder_Type','Survey_No','Subdivision','Area_Acres','Crop','Season','Damage_Type','by')
    from nilam import norm,load
    consented(q,fid);check('Survey_No',sn);check('Area_Acres',area)
    if holder not in('Owner','Tenant','Sharecropper'): raise ValueError('Unknown holder type')
    if season not in [s['Season_Name'] for s in load('season_map')]: raise ValueError('Unknown season')
    a,b=d.get('Period_From',''),d.get('Period_To','')
    if a and b and datetime.date.fromisoformat(a)>datetime.date.fromisoformat(b): raise ValueError('Period is reversed')
    key='|'.join([fid,norm('Survey_No',sn),norm('Subdivision',sub),norm('Crop',crop),season])
    def parcel(f,c):
        n,_,x=str(c['Survey_No']).partition('/')  # imported cases hold 'survey/subdivision'
        return f,norm('Survey_No',n),norm('Subdivision',x or c.get('Subdivision','')),norm('Crop',c['Crop']),c['Season']
    if any(parcel(f,json.loads(x))==parcel(fid,d) for f,x in q.execute('select farmer_id,data from kase')): raise ValueError('Duplicate case for this farmer, parcel, crop and season')
    i,ev=new('NS'),new('EV');name=json.loads(row(q,'select data from farmer where id=?',fid)[0])['Full_Name']
    v=voice.claim(voice.drafts,draft_id,by,fid) if draft_id is not None else None  # one use
    meta=dict(Doc_Type='Cultivation record',Source_Label='Coordinator intake',File='',Uploaded_By=by)
    if v: meta.update(Source_Label='Coordinator intake (voice)',Input_Method='voice',Recogniser=v['recogniser'],Language=v['language'],Transcript=v['transcript'],Voice_Draft=v['fields'])
    heard=v['fields'] if v else {}
    with q:
        q.execute('insert into kase values(?,?,?,?)',(i,fid,json.dumps(d),key))
        q.execute('insert into evidence values(?,?,?,null)',(ev,i,json.dumps(meta)))
        for n,v in list(zip(['Farmer_Name','Survey_No','Subdivision','Crop','Season'],[name,sn,sub,crop,season])): 
            if n not in heard: add_field(q,ev,n,v,snippet=f'{n}: {v}');continue
            f=add_field(q,ev,n,heard[n],snippet='',method=f"Voice ({meta['Recogniser']}), confirmed")
            if v!=heard[n]:
                q.execute('update field set corrected=? where id=?',(v,f));q.execute('insert into history(field_id,old,new,who,reason) values(?,?,?,?,?)',(f,heard[n],v,by,'Corrected at voice confirmation'))
        if meta.get('Input_Method'): log(q,f'Confirmed voice draft used for case {i} by {by}')
        log(q,f'Case {i} created by {by}')
    return i
def sniff(b):
    if b.startswith(b'%PDF-'): return 'application/pdf',None
    if b.startswith(b'\x89PNG\r\n\x1a\n'): return 'image/png',1
    if b.startswith(b'\xff\xd8\xff'): return 'image/jpeg',1
    if b.startswith(b'PK') and zipfile.is_zipfile(io.BytesIO(b)) and 'word/document.xml' in zipfile.ZipFile(io.BytesIO(b)).namelist():
        return 'application/vnd.openxmlformats-officedocument.wordprocessingml.document',None
    raise ValueError('Unsupported file. Use PDF, PNG, JPEG or DOCX')
def upload(q,store,d,blob):
    cid,typ,name,by,label=need(d,'case','type','name','by','label');case_consent(q,cid)
    if typ not in TYPES: raise ValueError('Unknown document type')
    if not 0<len(blob)<=10_000_000: raise ValueError('File must be 1 byte to 10 MB')
    mime,pages=sniff(blob);sha=hashlib.sha256(blob).hexdigest();i=new('EV')
    if q.execute('select 1 from evidence where case_id=? and sha=?',(cid,sha)).fetchone(): raise ValueError('This file is already on the case')
    store.mkdir(exist_ok=True);p=store/sha
    if not p.exists(): p.write_bytes(blob);p.chmod(0o444)
    meta=dict(Doc_Type=typ,File=f'file/{i}',Filename=name,Mime=mime,Page_Count=pages,Source_Label=label,Uploaded_By=by,
      Uploaded_At=datetime.datetime.now(datetime.timezone.utc).isoformat(),Processing_Status='Stored, not extracted')
    with q:
        q.execute('insert into evidence values(?,?,?,?)',(i,cid,json.dumps(meta),sha));log(q,f'Evidence {i} added to {cid} by {by}')
    return i
def field(q,d):
    ev,name,v,page,snip,by=need(d,'Evidence_ID','Field_Name','value','page','snippet','by')
    cid,data=row(q,'select case_id,data from evidence where id=?',ev);case_consent(q,cid)
    if name not in FIELDS: raise ValueError('Unknown field')
    check(name,v);page=int(page);count=json.loads(data).get('Page_Count')
    if page<1 or count and page>count: raise ValueError('Page is out of range')
    box=None
    if str(d.get('bbox','')).strip():
        box=[float(x) for x in str(d['bbox']).split(',')]
        if len(box)!=4 or not(all(0<=x<=1 for x in box) and box[2]>0 and box[3]>0 and box[0]+box[2]<=1 and box[1]+box[3]<=1): raise ValueError('Box must be x,y,w,h fractions inside the page')
    with q:
        i=add_field(q,ev,name,v,page,snip,box);log(q,f'Field {i} entered on {cid} by {by}')
    return i
def correct(q,d):
    fid,v,by,why=need(d,'Field_ID','value','by','reason')
    name,old,cid=row(q,'select f.name,coalesce(f.corrected,f.original),e.case_id from field f join evidence e on e.id=f.evidence_id where f.id=?',fid)
    case_consent(q,cid);check(name,v)
    with q:
        q.execute('update field set corrected=? where id=?',(v,fid))
        q.execute('insert into history(field_id,old,new,who,reason) values(?,?,?,?,?)',(fid,old,v,by,why));log(q,f'Field {fid} corrected by {by}')
    return fid
def records(q):
    cases=[dict(Case_ID=i) for i, in q.execute('select id from kase order by rowid')]
    ev=[dict(json.loads(d),Evidence_ID=i,Case_ID=c,SHA256=s) for i,c,d,s in q.execute('select * from evidence order by rowid')]
    by={e['Evidence_ID']:e for e in ev};fl=[]
    for i,e,n,o,c,p,b,s,m in q.execute('select * from field order by rowid'):
        x=dict(zip(['Bbox_X','Bbox_Y','Bbox_W','Bbox_H'],json.loads(b) or ['']*4))
        fl.append(dict(x,Field_ID=i,Evidence_ID=e,Case_ID=by[e]['Case_ID'],Source_Type=by[e]['Doc_Type'].split()[0],Field_Name=n,Original_Value=o,Corrected_Value=c or '',Page_No=p,Snippet=s,Method=m))
    return cases,ev,fl
def seed(q,load):
    """Import the synthetic CSVs once, keeping their IDs."""
    if q.execute('select 1 from farmer').fetchone(): return
    with q:
        for f in load('farmers'): q.execute('insert into farmer values(?,?,?,null)',(f['Farmer_Code'],json.dumps(f),f['Consent_Given']=='true'))
        for c in load('cases'): q.execute('insert into kase values(?,?,?,null)',(c['Case_ID'],c['Farmer_Code'],json.dumps(c)))
        for e in load('evidence'): q.execute('insert into evidence values(?,?,?,null)',(e['Evidence_ID'],e['Case_ID'],json.dumps(e)))
        for f in load('extracted_fields'):
            box=[float(f['Bbox_'+k]) for k in 'XYWH'] if f['Bbox_X'] else None
            add_field(q,f['Evidence_ID'],f['Field_Name'],f['Original_Value'],int(f['Page_No']),f['Snippet'],box,f['Method'],f['Field_ID'])
            if f['Corrected_Value']: q.execute('update field set corrected=? where id=?',(f['Corrected_Value'],f['Field_ID']))
