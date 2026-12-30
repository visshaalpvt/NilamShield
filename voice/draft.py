"""Rules that turn a transcript into case fields. What is not clearly said stays empty."""
import re
WORDS={'Crop':{'Paddy':r'paddy|\brice\b|நெல்'},'Season':{'Kuruvai':r'kuruvai|குறுவை','Samba':r'samba|சம்பா'},
 'Damage_Type':{'Flood':r'flood|வெள்ளம்','Drought':r'drought|வறட்சி'},
 'Holder_Type':{'Owner':r'\bowner\b|உரிமையாளர்','Tenant':r'\btenant\b|குத்தகை','Sharecropper':r'sharecropper'}}
NUMBERS={'Survey_No':r'(?:survey(?: number| no)?|சர்வே(?: எண்)?)\W*(\d{1,5})\b','Subdivision':r'(?:subdivision|உட்பிரிவு)\W*(\d{1,3}[A-Za-z]?)\b','Area_Acres':r'(\d+(?:\.\d+)?)\s*(?:acres?|ஏக்கர்)'}
def extract(text):
    out={}
    for name,options in WORDS.items():
        hit=[v for v,p in options.items() if re.search(p,text,re.I)]
        if len(hit)==1: out[name]=hit[0]
    for name,p in NUMBERS.items():
        hit=set(re.findall(p,text,re.I))
        if len(hit)==1: out[name]=hit.pop()
    return out
