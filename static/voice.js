// Optional helper for the existing case form. Saving still goes through that form.
(async()=>{const form=document.querySelector('form[data-k=case]');if(!form||!(await(await fetch('/api/voice_status')).json()).enabled)return
const box=document.createElement('div');form.before(box);let farmer,stop
const post=async(url,body,type='application/json')=>{const r=await fetch(url,{method:'POST',headers:{'Content-Type':type},body}),j=await r.json();if(!r.ok)throw Error(j.error);return j.id}
const say=t=>{box.querySelector('[role=status]').textContent=t}
function idle(){form.querySelectorAll('[data-v]').forEach(x=>x.remove());box.innerHTML='<button type=button id=vs>Fill by voice (optional)</button><p role=status></p>';box.querySelector('#vs').onclick=ask}
function ask(){farmer=form.elements.Farmer_ID.value.trim();if(!farmer)return say('Enter the Farmer ID first')
box.innerHTML='<fieldset><legend>Voice consent</legend><ul><li>Audio is temporarily processed for transcription.</li><li>The transcript is used to prepare case details.</li><li>Audio is discarded after processing.</li><li>Manual intake remains available.</li></ul><p><b>TEST MODE: the recording is not listened to. A fixed sample sentence is returned.</b></p><button type=button id=vy>The farmer agrees to voice recording</button> <button type=button id=vn>No, type instead</button></fieldset><p role=status></p>'
box.querySelector('#vn').onclick=async()=>{await post('/api/voice_consent',JSON.stringify({Farmer_ID:farmer,agreed:false})).catch(()=>{});idle()}
box.querySelector('#vy').onclick=record}
async function record(){let stream;try{const id=await post('/api/voice_consent',JSON.stringify({Farmer_ID:farmer,agreed:true}))
stream=await navigator.mediaDevices.getUserMedia({audio:true});const rec=new MediaRecorder(stream),parts=[];rec.ondataavailable=e=>parts.push(e.data)
rec.onstop=async()=>{clearTimeout(stop);stream.getTracks().forEach(t=>t.stop());try{show(await post('/api/voice?'+new URLSearchParams({Farmer_ID:farmer,consent:id}),await wav(new Blob(parts)),'application/octet-stream'))}catch(e){idle();say(e.message)}}
rec.start();box.innerHTML='<button type=button id=vx>Stop recording</button><p role=status></p>';box.querySelector('#vx').onclick=()=>rec.stop();stop=setTimeout(()=>rec.stop(),30000)}catch(e){stream?.getTracks().forEach(t=>t.stop());idle();say(e.message)}}
async function wav(blob){const ctx=new AudioContext(),a=await ctx.decodeAudioData(await blob.arrayBuffer());ctx.close()
const off=new OfflineAudioContext(1,Math.ceil(a.duration*16000),16000),s=off.createBufferSource();s.buffer=a;s.connect(off.destination);s.start()
const p=(await off.startRendering()).getChannelData(0),v=new DataView(new ArrayBuffer(44+p.length*2)),str=(o,t)=>[...t].forEach((c,i)=>v.setUint8(o+i,c.charCodeAt()))
str(0,'RIFF');v.setUint32(4,36+p.length*2,true);str(8,'WAVEfmt ');[[16,16,4],[20,1,2],[22,1,2],[24,16000,4],[28,32000,4],[32,2,2],[34,16,2]].forEach(([o,x,n])=>n==4?v.setUint32(o,x,true):v.setUint16(o,x,true));str(36,'data');v.setUint32(40,p.length*2,true)
p.forEach((x,i)=>v.setInt16(44+i*2,Math.max(-1,Math.min(1,x))*32767,true));return v.buffer}
function show(d){box.innerHTML='<fieldset><legend>Voice draft</legend><p><span>Detected language</span>: <span data-raw id=vl></span><p data-raw id=vt></p><p>Check every value below. Empty values were not heard.</p><button type=button id=vd>Discard voice draft</button></fieldset><p role=status></p>'
box.querySelector('#vl').textContent=d.language;box.querySelector('#vt').textContent=d.transcript;box.querySelector('#vd').onclick=idle
for(const n of ['Holder_Type','Survey_No','Subdivision','Area_Acres','Crop','Season','Damage_Type'])form.elements[n].value=d.fields[n]??''
form.insertAdjacentHTML('beforeend',`<span data-v><input type=hidden name=voice_draft value="${d.draft}"><label><input type=checkbox name=confirmed value=yes> <span>I read these values to the farmer and they confirmed them</span></label></span>`)}
addEventListener('saved',e=>{if(e.detail=='case')idle()});idle()})()
