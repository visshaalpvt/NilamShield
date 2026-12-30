// Translates interface text only. Marked data is never touched, and dropdowns keep their English values.
(async()=>{const D=await(await fetch('/static/i18n')).json();let L='en';try{L=localStorage.lang||'en'}catch{}
const skip='script,style,pre,textarea,blockquote,[data-raw],#lg'
const tr=s=>{const d=D[L],k=s.trim();if(k in d)return s.replace(k,d[k]);const m=k.match(/^([^:]+): (.*)$/);return m&&m[1] in d?d[m[1]]+': '+m[2]:s}
const sel=document.createElement('select');sel.id='lg';sel.setAttribute('aria-label','Language');sel.innerHTML='<option value=en>English<option value=ta>தமிழ்<option value=hi>हिन्दी';sel.value=L;document.body.prepend(sel)
const ob=new MutationObserver(apply),watch=()=>ob.observe(document.body,{subtree:true,childList:true,characterData:true})
function apply(){ob.disconnect();document.documentElement.lang=L
document.querySelectorAll('option:not([value])').forEach(o=>o.value=o.textContent.trim())
const w=document.createTreeWalker(document.body,NodeFilter.SHOW_TEXT);let n
while(n=w.nextNode()){const p=n.parentElement;if(p.closest(skip))continue;if(n._n!==n.nodeValue)n._o=n.nodeValue
let v=tr(n._o);if(L!='en'&&v==n._o&&(p.id=='m'||p.id=='msg')&&/[a-z]{3}/i.test(v))v=D[L].err;n.nodeValue=n._n=v}
document.querySelectorAll('[placeholder]').forEach(el=>el.placeholder=tr(el._p??=el.placeholder));watch()}
sel.onchange=()=>{L=sel.value;try{localStorage.lang=L}catch{}apply()};apply()})()
