"""Authentication, authorization and HTTP. Every route is denied unless allowed here."""
import os,json,time,secrets,hashlib,hmac
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from urllib.parse import urlsplit,parse_qs,unquote
from argon2 import PasswordHasher
from argon2.exceptions import VerificationError
import intake,ocr,replay,casefile,voice
core=None;PH=PasswordHasher();DUMMY=PH.hash('no such user')
ROLES=('coordinator','reviewer','manager','admin')
MAY={'farmer':('coordinator','manager'),**{a:('coordinator',) for a in('consent','case','upload','field','correct','extract','review','voice','voice_consent')},
 'decide':('reviewer',),'assign':('manager','admin'),'user':('admin',),'disable':('admin',)}
SCHEMA='''create table if not exists user(name text primary key,hash text,role text,active int default 1,fails int default 0,locked real default 0);
create table if not exists session(token text primary key,name text,csrf text,created real,seen real);
create table if not exists assignment(case_id text,name text,primary key(case_id,name));
create table if not exists farmer_owner(farmer_id text,name text,primary key(farmer_id,name));'''
class ThreadingHTTPServer(ThreadingHTTPServer):
    allow_reuse_address=os.name!='nt'
class Denied(Exception): pass
def db():
    q=core.db();q.executescript(SCHEMA+ocr.SCHEMA);return q
def digest(t): return hashlib.sha256(t.encode()).hexdigest()
def create_user(q,name,password,role):
    name=name.strip().lower()
    if not name or role not in ROLES or len(password)<12: raise ValueError('Need a name, a valid role and a password of 12+ characters')
    if q.execute('select 1 from user where name=?',[name]).fetchone(): raise ValueError('User exists')
    with q: q.execute('insert into user(name,hash,role) values(?,?,?)',(name,PH.hash(password),role));intake.log(q,f'User {name} created as {role}')
    return name
def login(q,name,password):
    name=str(name).strip().lower();r=q.execute('select hash,active,fails,locked from user where name=?',[name]).fetchone()
    try: good=PH.verify(r[0] if r else DUMMY,str(password))
    except VerificationError: good=False
    if not(r and r[1] and good and r[3]<time.time()):
        with q:
            if r: q.execute('update user set fails=fails+1,locked=case when fails>=4 then ? else locked end where name=?',(time.time()+900,name))
            intake.log(q,f'Login failed for {name[:40]!r}')
        raise ValueError('Sign-in failed')
    t=secrets.token_urlsafe(32)
    with q:
        q.execute('update user set fails=0,locked=0 where name=?',[name])
        q.execute('insert into session values(?,?,?,?,?)',(digest(t),name,secrets.token_urlsafe(32),time.time(),time.time()));intake.log(q,f'Login by {name}')
    return t
def session(q,token):
    r=q.execute('select u.name,u.role,s.csrf,s.created,s.seen from session s join user u on u.name=s.name where s.token=? and u.active=1',[digest(token)]).fetchone()
    now=time.time()
    if not r or now-r[3]>8*3600 or now-r[4]>1800: return None
    with q: q.execute('update session set seen=? where token=?',(now,digest(token)))
    return dict(name=r[0],role=r[1],csrf=r[2])
def one(q,sql,*a):
    r=q.execute(sql,a).fetchone();return r[0] if r else None
def sees(q,u,cid):
    if u['role'] in('reviewer','manager'): return True
    return u['role']=='coordinator' and bool(one(q,'select 1 from assignment where case_id=? and name=?',cid,u['name']))
def require(ok):
    if not ok: raise Denied()
def case_of(q,table,i):
    sql='select case_id from evidence where id=?' if table=='evidence' else 'select e.case_id from field f join evidence e on e.id=f.evidence_id where f.id=?'
    return one(q,sql,i)
def sees_finding(q,u,f): return all(sees(q,u,case_of(q,'field',f[x])) for x in 'AB')
def act(q,u,name,d,blob=None):
    require(u['role'] in MAY.get(name,()))
    d['by']=u['name']
    if name in('consent','case','voice','voice_consent'):
        fid=d.get('Farmer_ID')
        require(one(q,'select 1 from farmer_owner where farmer_id=? and name=?',fid,u['name']) or
          one(q,'select 1 from kase k join assignment a on a.case_id=k.id where k.farmer_id=? and a.name=?',fid,u['name']))
    if name=='voice_consent':
        intake.consented(q,d.get('Farmer_ID'));agreed=d.get('agreed') is True
        with q: intake.log(q,f'Voice consent {"given" if agreed else "refused"} for {d["Farmer_ID"]}, recorded by {u["name"]}')
        if not agreed: return ''
        voice.recogniser();return voice.consent(u['name'],d['Farmer_ID'])
    if name=='voice':
        intake.consented(q,d.get('Farmer_ID'));out=voice.transcribe(u['name'],d['Farmer_ID'],d.get('consent'),blob)
        with q: intake.log(q,f'Voice draft prepared for {d["Farmer_ID"]} by {u["name"]}; audio not stored')
        return out
    if name=='upload': require(sees(q,u,d.get('case')));return intake.upload(q,core.STORE,d,blob)
    if name=='field': require(sees(q,u,case_of(q,'evidence',d.get('Evidence_ID'))))
    if name=='correct': require(sees(q,u,case_of(q,'field',d.get('Field_ID'))))
    if name=='extract': require(sees(q,u,case_of(q,'evidence',d.get('Evidence_ID'))));return ocr.extract(q,core.STORE,d['Evidence_ID'])
    if name=='review':
        require(sees(q,u,one(q,'select e.case_id from suggestion s join evidence e on e.id=s.evidence_id where s.id=?',d.get('Suggestion_ID'))));return ocr.review(q,d)
    if name=='decide':
        live={x['Key'] for x in core.analyse()[0]}
        if d['k'] not in live: raise ValueError('This finding is superseded')
        core.decide(q,d['k'],u['name'],d['status'],d['comment']);return d['k']
    if name=='user': return create_user(q,d['name'],d['password'],d['role'])
    if name=='disable':
        with q:
            q.execute('update user set active=0 where name=?',[d['name']]);q.execute('delete from session where name=?',[d['name']]);intake.log(q,f'User {d["name"]} disabled by {u["name"]}')
        return d['name']
    if name=='assign':
        if not one(q,"select 1 from user where name=? and role='coordinator'",d['name']) or not one(q,'select 1 from kase where id=?',d['case']): raise ValueError('Need an existing case and coordinator')
        with q: q.execute('insert or ignore into assignment values(?,?)',(d['case'],d['name']));intake.log(q,f'{d["case"]} assigned to {d["name"]} by {u["name"]}')
        return d['case']
    i=getattr(intake,name)(q,d)
    with q:
        if name=='farmer' and u['role']=='coordinator': q.execute('insert into farmer_owner values(?,?)',(i,u['name']))
        if name=='case': q.execute('insert into assignment values(?,?)',(i,u['name']))
    return i
LOGIN='''<!doctype html><script src=/static/i18n.js defer></script><link rel=stylesheet href=/static/theme.css><style>body{max-width:360px;margin:15vh auto;padding:16px}input{display:block;width:100%;margin:8px 0}</style><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>Sign in to NilamShield</title><h1>Sign in</h1><form><input name=name placeholder=Name autocomplete=username> <input name=password type=password placeholder=Password autocomplete=current-password> <button>Sign in</button></form><p id=m></p><script>document.forms[0].onsubmit=async e=>{e.preventDefault();const r=await fetch('/api/login',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(Object.fromEntries(new FormData(e.target)))});r.ok?location.reload():m.textContent='Sign-in failed'}</script>'''
WRAP='''<link rel=stylesheet href=/static/theme.css><script>const _f=fetch;window.fetch=async(u,o={})=>{if(o.method=='POST')o.headers={...o.headers,'X-CSRF-Token':(await(await _f('/api/me')).json()).csrf};return _f(u,o)};_f('/api/me').then(r=>r.json()).then(u=>{if(u.role=='admin'&&location.pathname!='/admin')location='/admin';const h={admin:['/','/intake','/dashboard'],coordinator:['/admin'],reviewer:['/admin','/intake'],manager:[]}[u.role]||[];if(h.length)document.body.insertAdjacentHTML('beforeend','<style>'+h.map(p=>`a[href="${p}"]`)+'{display:none!important}</style>')})</script><aside><b>NilamShield</b><small data-t=tag>Every record matters.</small><a href=/dashboard><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M3 6h6l2 2h10v11H3z"/></svg><span data-t=cases>Cases</span></a><a href=/intake><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 4v16M4 12h16"/></svg><span data-t=intake>Intake</span></a><a href=/><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M11 4a7 7 0 1 0 0 14 7 7 0 0 0 0-14M16 16l5 5"/></svg><span data-t=review>Review findings</span></a><a href=/admin><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 4a4 4 0 1 0 0 8 4 4 0 0 0 0-8M4 21c1-7 15-7 16 0"/></svg><span data-t=admin>Administration</span></a></aside><script>document.querySelector(\'aside a[href="\'+location.pathname+\'"]\')?.setAttribute(\'aria-current\',\'page\')</script><p style=text-align:right><button onclick="fetch('/api/logout',{method:'POST',headers:{'Content-Type':'application/json'},body:'{}'}).then(()=>location='/')">Sign out</button></p>'''
ADMIN='''<title>Administration</title><h1>Administration</h1><p id=m></p>'''+''.join(f'<form data-k={k}><b>{k}</b> '+''.join(f'<input name={n} placeholder={n} type={"password" if n=="password" else "text"}> ' for n in f.split())+'<button>Save</button></form>' for k,f in(('user','name password role'),('disable','name'),('assign','case name')))+'''<script>document.onsubmit=async e=>{e.preventDefault();const r=await fetch('/api/'+e.target.dataset.k,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(Object.fromEntries(new FormData(e.target)))});m.textContent=r.ok?'Saved':(await r.json()).error}</script>'''
I18N='<script src=/static/i18n.js defer></script>'
class Web(BaseHTTPRequestHandler):
    timeout=30
    def send(s,body,kind='application/json',code=200,extra=()):
        if not isinstance(body,(str,bytes)): body=json.dumps(body)
        s.send_response(code)
        for h in(('Content-Type',kind),('X-Content-Type-Options','nosniff'),('Cache-Control','no-store'),('Referrer-Policy','no-referrer'),
          ('Content-Security-Policy',"default-src 'self';style-src-elem 'self' 'unsafe-inline';script-src 'self' 'unsafe-inline';style-src 'unsafe-inline';frame-ancestors 'none'"),*extra): s.send_header(*h)
        s.end_headers();s.wfile.write(body.encode() if isinstance(body,str) else body)
    def handle_request(s,post):
        u=None
        try:
            if s.headers.get('Host','').split(':')[0] not in('127.0.0.1','localhost'): raise Denied()
            url=urlsplit(s.path);p=url.path;args={k:v[0] for k,v in parse_qs(url.query).items()};q=db()
            c=SimpleCookie(s.headers.get('Cookie',''));token=c['sid'].value if 'sid' in c else '';u=session(q,token) if token else None
            if post:
                raw=p in('/api/upload','/api/voice');n=int(s.headers.get('Content-Length','-1'))
                if s.headers.get('Content-Type')!=('application/octet-stream' if raw else 'application/json'): raise Denied()
                if p!='/api/login':
                    if not u: return s.send({'error':'Sign in first'},code=401)
                    require(hmac.compare_digest(s.headers.get('X-CSRF-Token','').encode(),u['csrf'].encode()))
                if not 0<=n<=({'/api/upload':10_000_000,'/api/voice':2_000_000}.get(p,20_000)): raise ValueError('Request is too large')
                body=s.rfile.read(n);d=args if raw else json.loads(body)
                if p=='/api/login':
                    t=login(q,d.get('name',''),d.get('password',''))
                    return s.send({},extra=[('Set-Cookie',f'sid={t}; HttpOnly; SameSite=Strict; Path=/')])
                if p=='/api/logout':
                    with q: q.execute('delete from session where token=?',[digest(token)]);intake.log(q,f'Logout by {u["name"]}')
                    return s.send({},extra=[('Set-Cookie','sid=; Max-Age=0; Path=/')])
                intake.seed(q,core.load)
                return s.send({'id':act(q,u,p[5:],d,body)})
            if p=='/static/theme.css': return s.send((core.ROOT/'static/theme.css').read_bytes(),'text/css')
            if p=='/static/i18n.js': return s.send((core.ROOT/'static/i18n.js').read_bytes(),'text/javascript')
            if p=='/static/i18n':
                rows=[l.split('\t') for l in (core.ROOT/'static/i18n.tsv').read_text(encoding='utf-8').splitlines()]
                return s.send({lang:{r[0]:r[i] for r in rows} for i,lang in enumerate(('en','ta','hi'),1)})
            if not u:
                if p in('/','/intake','/admin','/dashboard','/replay'): return s.send(LOGIN,'text/html; charset=utf-8')
                return s.send({'error':'Sign in first'},code=401)
            if p=='/api/me': return s.send(u)
            if p=='/api/voice_status': return s.send({'enabled':voice.MODE=='fake' and u['role']=='coordinator'})
            if p=='/static/voice.js': return s.send((core.ROOT/'static/voice.js').read_bytes(),'text/javascript')
            if p in('/','/intake'): return s.send(I18N+WRAP+(core.ROOT/('ui.html' if p=='/' else 'intake.html')).read_text(encoding='utf-8').replace('<!doctype html>',''),'text/html; charset=utf-8')
            if p=='/admin': require(u['role'] in('admin','manager'));return s.send(I18N+WRAP+ADMIN,'text/html; charset=utf-8')
            if p=='/api/config': require(u['role']=='admin');return s.send((core.ROOT/'zoho_map.json').read_bytes())
            if u['role']=='admin' and p in('/dashboard','/replay'): return s.send('',code=302,extra=[('Location','/admin')])
            require(u['role']!='admin')
            intake.seed(q,core.load);cases,ev,fl=intake.records(q)
            if p in('/api/data','/api/summary'):
                f,g=core.analyse()[:2];live={x['Key'] for x in f}
                found=[dict(x,Stale=x['Key'] not in live) for x in(json.loads(r[0]) for r in q.execute('select data from finding')) if sees_finding(q,u,x)]
                keys={x['Key'] for x in found}
                alerts=set()
                for x in f:
                    if u['role']=='coordinator' and x['Rule_Code']=='R07' and not sees_finding(q,u,x) and one(q,'select status from decision where k=? order by id desc',x['Key'])!='False alarm':
                        alerts|={c for c in(case_of(q,'field',x[i]) for i in 'AB') if sees(q,u,c)}
                if p=='/api/summary':
                    return s.send(casefile.build(q,[c for c in cases if sees(q,u,c['Case_ID'])],ev,fl,found,g,alerts))
                return s.send(dict(alerts=sorted(alerts),findings=found,gaps=[x for x in g if sees(q,u,x['Case_ID'])],
                  evidence={e['Evidence_ID']:e for e in ev if sees(q,u,e['Case_ID'])},fields={x['Field_ID']:x for x in fl if sees(q,u,x['Case_ID'])},
                  decisions=[r for r in q.execute('select k,who,status,comment,at from decision order by id') if r[0] in keys]))
            if p=='/api/case':
                cid=args.get('id');require(sees(q,u,cid))
                if not one(q,'select 1 from kase where id=?',cid): return s.send({'error':'Case not found'},code=404)
                fl=[x for x in fl if x['Case_ID']==cid]
                sg=[dict(zip(('Suggestion_ID','Evidence_ID','Field','Value','Page','Snippet','Confidence','Status'),r)) for r in q.execute('select s.id,s.evidence_id,s.name,s.value,s.page,s.snippet,s.confidence,s.status from suggestion s join evidence e on e.id=s.evidence_id where e.case_id=?',[cid])]
                for x in sg: x['Box']=one(q,'select bbox from suggestion where id=?',x['Suggestion_ID'])!='null'
                for x in sg: x['Flags']=replay.flags(x,sg,fl,core.norm)
                return s.send(dict(evidence=[e for e in ev if e['Case_ID']==cid],fields=fl,suggestions=sg,history=[h for x in fl for h in q.execute('select * from history where field_id=?',[x['Field_ID']])]))
            if p=='/dashboard': return s.send(WRAP+(core.ROOT/'dash.html').read_text(encoding='utf-8').replace('<!doctype html>',''),'text/html; charset=utf-8')
            if p=='/replay': return s.send(I18N+WRAP+(core.ROOT/'replay.html').read_text(encoding='utf-8').replace('<!doctype html>',''),'text/html; charset=utf-8')
            if p=='/api/crop':
                eid=one(q,'select evidence_id from suggestion where id=?',args.get('id'));require(sees(q,u,case_of(q,'evidence',eid)))
                b=replay.crop(q,core.STORE,args['id'])
                with q: intake.log(q,f'Source crop {args["id"]} viewed by {u["name"]}')
                return s.send(b,'image/png')
            rel=unquote(p[1:]);e=next((e for e in ev if e['File']==rel and rel),None);require(e and sees(q,u,e['Case_ID']))
            if rel.startswith('file/'):
                b=(core.STORE/e['SHA256']).read_bytes();mime=e['Mime']
                if hashlib.sha256(b).hexdigest()!=e['SHA256']: return s.send({'error':'Integrity check failed'},code=500)
            else:
                path=(core.ROOT/'data'/rel).resolve();require(path.is_relative_to((core.ROOT/'data').resolve()) and path.is_file());b=path.read_bytes();mime='image/png'
            with q: intake.log(q,f'Evidence {e["Evidence_ID"]} downloaded by {u["name"]}')
            s.send(b,mime,extra=[('Content-Disposition','inline' if mime.startswith('image') else 'attachment')])
        except Denied:
            q=db()
            with q: intake.log(q,f'Denied {s.command} {s.path[:80]!r} for {u["name"] if u else "anonymous"}')
            s.send({'error':'Not found or not allowed'},code=403)
        except (ValueError,KeyError,TypeError) as e: s.send({'error':str(e)},code=400)
    def do_GET(s): s.handle_request(False)
    def do_POST(s): s.handle_request(True)
