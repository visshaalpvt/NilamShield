"""Voice drafts for the existing case form. Memory only; audio is never written."""
import io,os,time,wave,secrets,threading
from .draft import extract
MODE=os.environ.get('NILAM_VOICE','off');TTL=600;LOCK=threading.Lock();consents={};drafts={}
class Fake:
    """Ignores the audio and returns a fixed Tamil-English sentence. For testing only."""
    name='fake'
    def transcribe(self,wav): return 'ta',"Survey number 125 subdivision 4C. நெல், குறுவை season. 2 acre. Flood damage.",None
def recogniser():
    if MODE!='fake': raise ValueError('Voice intake is not available. Please type the details.')
    return Fake()
def _put(store,user,**v):
    with LOCK:
        for k in [k for k,x in store.items() if time.time()-x['at']>TTL or x['user']==user]: del store[k]
        i=secrets.token_urlsafe(24);store[i]=dict(v,user=user,at=time.time())
    return i
def claim(store,i,user,farmer):
    with LOCK:
        x=store.get(i)
        if not x or x['user']!=user or x['farmer']!=farmer or time.time()-x['at']>TTL: raise ValueError('Voice draft or consent is invalid or expired')
        return store.pop(i)
def consent(user,farmer): return _put(consents,user,farmer=farmer)
def transcribe(user,farmer,consent_id,blob):
    r=recogniser();claim(consents,consent_id,user,farmer)
    try:
        with wave.open(io.BytesIO(blob)) as w: ok=w.getnchannels()==1 and 0<w.getnframes()<=60*w.getframerate()
    except (wave.Error,EOFError): ok=False
    if not ok: raise ValueError('Audio must be a mono WAV of at most 60 seconds')
    lang,text,conf=r.transcribe(blob);fields=extract(text)
    i=_put(drafts,user,farmer=farmer,recogniser=r.name,language=lang,transcript=text,fields=fields)
    return dict(draft=i,recogniser=r.name,language=lang,confidence=conf,transcript=text,fields=fields)
