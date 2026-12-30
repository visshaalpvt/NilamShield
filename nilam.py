"""NilamShield core. Run: python nilam.py [eval]"""
import csv,json,re,sqlite3,sys,itertools as it
from pathlib import Path
from http.server import BaseHTTPRequestHandler as H,ThreadingHTTPServer
from urllib.parse import unquote,urlsplit,parse_qs
import intake
ROOT=Path(__file__).parent
def load(n): return list(csv.DictReader(open(ROOT/'data'/f'{n}.csv',encoding='utf-8-sig')))
RULES={'Survey_No':'R01','Subdivision':'R02','Crop':'R03','Season':'R04','Cultivator_Name':'R08'}
REQUIRED=['Survey_No','Crop','Season','Farmer_Name','Assessment_Date']
DOCS=['Cultivation record','Land record','Assessment record','Photo']
def value(f): return (f.get('Corrected_Value') or f.get('Original_Value') or '').strip()
def norm(name,v):
    v=' '.join(v.split()).casefold()
    if name in('Survey_No','Subdivision'): return re.sub(r'[\s.\-]','',v).lstrip('0')
    if name=='Crop': return {'rice':'paddy','nel':'paddy'}.get(v,v)
    if name.endswith('_Name'): return ' '.join(sorted(v.replace('.',' ').split()))
    return v
def run(cases,evidence,fields,seasons):
    """Deterministic R01-R09. Returns (findings, gaps). Never picks a correct source."""
    finds,gaps={},[]
    def add(rule,a,b,why):
        k='|'.join([rule,a['Field_ID'],b['Field_ID'],value(a),value(b)])
        finds[k]=dict(Key=k,Case_ID=a['Case_ID'],Rule_Code=rule,A=a['Field_ID'],B=b['Field_ID'],
          Value_A=value(a),Source_A={n:a.get(n) for n in('Evidence_ID','Page_No','Snippet')},Source_B={n:b.get(n) for n in('Evidence_ID','Page_No','Snippet')},Value_B=value(b),Why=why,Method='rule',Action='Check both original records.')
    by={}
    for f in fields:
        if value(f): by.setdefault(f['Case_ID'],{}).setdefault(f['Field_Name'],[]).append(f)
    season={s['Season_Name'].casefold():(int(s['Start_Month']),int(s['End_Month'])) for s in seasons}
    for c in cases:
        cid=c['Case_ID'];d=by.get(cid,{})
        for name,rule in RULES.items():
            for a,b in it.combinations(d.get(name,[]),2):
                if a['Evidence_ID']!=b['Evidence_ID'] and norm(name,value(a))!=norm(name,value(b)):
                    add(rule,a,b,f'{name} differs between {a["Source_Type"]} and {b["Source_Type"]}.')
        for a in d.get('Assessment_Date',[]):
            for b in d.get('Season',[])[:1]:  # first (intake) season
                if value(b).casefold() in season:
                    s,e=season[value(b).casefold()];m=int(value(a)[5:7])
                    if not(s<=m<=e if s<=e else m>=s or m<=e): add('R05',a,b,'Assessment month is outside the recorded season.')
        gaps+=[dict(Case_ID=cid,Description=f'Missing field: {n}') for n in REQUIRED if n not in d]
        have={x['Doc_Type'] for x in evidence if x['Case_ID']==cid}
        gaps+=[dict(Case_ID=cid,Description=f'Missing document: {n}') for n in DOCS if n not in have]
    def dupkey(cid):
        d=by.get(cid,{});n=['Survey_No','Subdivision','Crop','Season']
        if all(x in d for x in n): return tuple(norm(x,value(d[x][0])) for x in n)
    seen={}
    for c in cases:
        k=dupkey(c['Case_ID'])
        if not k: continue
        if k in seen: add('R07',seen[k],by[c['Case_ID']]['Survey_No'][0],'Another case has the same survey, subdivision, crop and season.')
        else: seen[k]=by[c['Case_ID']]['Survey_No'][0]
    return list(finds.values()),gaps
DB=ROOT/'nilam.db';STORE=ROOT/'store'
def db(path=None):
    q=sqlite3.connect(path or DB)
    q.executescript('''create table if not exists finding(k text primary key,case_id text,data text);
    create table if not exists decision(id integer primary key,k text,who text,status text,comment text,at text default current_timestamp);
    create table if not exists audit(id integer primary key,event text,at text default current_timestamp);''')
    q.execute('pragma recursive_triggers=on')
    for t in('decision','audit','finding'):
        for op in('update','delete'):
            q.execute(f"create trigger if not exists {t}_{op} before {op} on {t} begin select raise(abort,'add-only');end")
    q.executescript(intake.SCHEMA)
    return q
STATUS=('Verified discrepancy','False alarm','More evidence requested')
def decide(q,k,who,status,comment):
    if status not in STATUS or not who.strip() or not q.execute('select 1 from finding where k=?',[k]).fetchone(): raise ValueError('Name, finding and decision are required')
    if status!=STATUS[0] and not comment.strip(): raise ValueError('Add a comment for this decision')
    with q:
        q.execute('insert into decision(k,who,status,comment) values(?,?,?,?)',(k,who,status,comment))
        q.execute('insert into audit(event) values(?)',[f'Decision by {who}: {status} on {k}'])
def analyse():
    q=db();intake.seed(q,load);cases,ev,fl=intake.records(q)
    f,g=run(cases,ev,fl,load('season_map'))
    with q:
        live={x['Key'] for x in f}
        for k, in q.execute('select k from finding').fetchall():
            e='Finding superseded '+k
            if k not in live and not q.execute('select 1 from audit where event=?',[e]).fetchone(): intake.log(q,e)
        for x in f:
            if q.execute('insert or ignore into finding values(?,?,?)',(x['Key'],x['Case_ID'],json.dumps(x))).rowcount:
                q.execute('insert into audit(event) values(?)',['Finding created '+x['Key']])
    return f,g,ev,fl
if __name__=='__main__':
    if sys.argv[1:]==['eval']:
        f,g,*_=analyse()
        for n,rows,cols in(('findings',f,['Case_ID','Rule_Code']),('gaps',g,['Case_ID','Description'])):
            w=csv.DictWriter(open(ROOT/f'{n}.csv','w',newline='',encoding='utf-8'),cols,extrasaction='ignore');w.writeheader();w.writerows(rows)
    else:
        import auth,getpass;auth.core=sys.modules[__name__];q=auth.db()
        if sys.argv[1:]==['create-admin']:
            if q.execute("select 1 from user where role='admin'").fetchone(): sys.exit('An admin already exists')
            auth.create_user(q,input('Admin name: '),getpass.getpass('Password (12+ characters): '),'admin');sys.exit()
        print('http://127.0.0.1:8000');auth.ThreadingHTTPServer(('127.0.0.1',8000),auth.Web).serve_forever()
