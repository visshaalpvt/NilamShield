"""Read-only case summaries. The caller supplies only what the user may see."""
import json
def build(q,cases,evidence,fields,findings,gaps,alerts):
    farmers={i:json.loads(d) for i,d in q.execute('select id,data from farmer')};owner=dict(q.execute('select id,farmer_id from kase'))
    out=[]
    for c in cases:
        cid=c['Case_ID'];ev=[e for e in evidence if e['Case_ID']==cid];fl={f['Field_ID']:f for f in fields if f['Case_ID']==cid}
        found=[]
        for x in findings:
            if x['Case_ID']!=cid and x['A'] not in fl: continue
            h=q.execute('select who,status,comment,at from decision where k=? order by id',[x['Key']]).fetchall()
            kind=lambda i:(lambda m:'voice' if m.startswith('Voice') else 'ocr' if m.startswith(('tesseract','docx')) else 'other')(fl[i]['Method'] if i in fl else '')
            found.append(dict(x,Kind_A=kind(x['A']),Kind_B=kind(x['B']),History=h,State='Superseded' if x['Stale'] else h[-1][1] if h else 'Awaiting review'))
        pending=q.execute("select count(*) from suggestion s join evidence e on e.id=s.evidence_id where e.case_id=? and s.status='pending'",[cid]).fetchone()[0]
        missing=[g['Description'] for g in gaps if g['Case_ID']==cid]
        todo=([('t_confirm',pending)] if pending else [])+[('t_review',x['Rule_Code']) for x in found if x['State']=='Awaiting review']
        todo+=[('t_more',x['Rule_Code']) for x in found if x['State']=='More evidence requested']
        todo+=[('t_field' if m.startswith('Missing field') else 't_doc',m.split(': ',1)[1]) for m in missing]
        if cid in alerts: todo.append(('t_alert',''))
        unresolved=sum(x['State'] in('Awaiting review','More evidence requested') for x in found)
        stage='confirm' if pending else 'findings' if unresolved else 'miss' if missing else 'ready'
        out.append(dict(Case_ID=cid,Farmer=farmers[owner[cid]]['Full_Name'],Stage=stage,Missing=len(missing),Pending=pending,Open=unresolved,Follow_Up=todo,Findings=found,
          Evidence=[{k:e.get(k) for k in('Evidence_ID','Doc_Type','Source_Label','SHA256','File','Transcript','Recogniser')} for e in ev],
          Corrections=[h for i in fl for h in q.execute('select field_id,old,new,who,reason,at from history where field_id=?',[i])]))
    return out
