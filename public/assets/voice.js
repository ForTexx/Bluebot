(()=>{
'use strict';
const box=document.querySelector('.voice');if(!box)return;
const toggle=document.getElementById('read'),status=document.getElementById('voice-status'),speed=document.getElementById('speed');
const synth=window.speechSynthesis,locale={cs:'cs-CZ',sk:'sk-SK',en:'en-US',de:'de-DE',pl:'pl-PL',uk:'uk-UA'}[document.documentElement.lang]||document.documentElement.lang;
let active=false,session=0,current=null,queue=[],position=0;
box.hidden=false;
function setActive(value){active=value;toggle.setAttribute('aria-pressed',String(value));toggle.classList.toggle('is-reading',value);toggle.setAttribute('aria-label',value?box.dataset.off:box.dataset.on);toggle.title=value?box.dataset.off:box.dataset.on;const label=toggle.querySelector('span');if(label)label.textContent=value?box.dataset.off:box.dataset.on;}
function stop(){session++;setActive(false);current=null;queue=[];position=0;if(synth)synth.cancel();}
setActive(false);
if(!synth||!window.SpeechSynthesisUtterance){toggle.disabled=true;speed.disabled=true;status.textContent=box.dataset.unavailable;return;}
function chunks(text){
  const words=text.replace(/\s+/g,' ').trim().split(' '),out=[];let part='';
  for(const word of words){
    if(!word)continue;
    if(part&&part.length+word.length+1>220){out.push(part);part='';}
    part+=(part?' ':'')+word;
    if(part.length>=90&&/[.!?…]$/u.test(word)){out.push(part);part='';}
  }
  if(part)out.push(part);return out;
}
function spokenText(){
  const title=document.querySelector('#article h1'),body=document.getElementById('body');
  if(!title||!body)return [];
  const copy=body.cloneNode(true);
  copy.querySelectorAll('figure,figcaption,img,picture,svg,video,audio,button,script,style,[hidden],[aria-hidden="true"],[data-no-speech]').forEach(n=>n.remove());
  const blocks=Array.from(copy.querySelectorAll('h2,h3,h4,p,li,blockquote')).filter(n=>!n.querySelector('h2,h3,h4,p,li,blockquote'));
  const texts=[title.textContent,...(blocks.length?blocks.map(n=>n.textContent):[copy.textContent])];
  return texts.flatMap(t=>chunks(t||''));
}
function voice(){
  const voices=synth.getVoices().filter(v=>v.lang.toLowerCase().split('-')[0]===locale.toLowerCase().split('-')[0]);
  return voices.find(v=>/female|woman|zira|samantha|anna|helena|zuzana|paulina|kateryna/i.test(v.name))||voices[0];
}
function next(id){
  if(id!==session||!active)return;
  if(position>=queue.length){current=null;setActive(false);status.textContent='';return;}
  const u=new SpeechSynthesisUtterance(queue[position++]),v=voice();
  u.lang=locale;if(v){u.voice=v;u.lang=v.lang;}
  u.rate=Math.max(.5,Math.min(2,Number(speed.value)||1));current=u;
  u.onend=()=>{if(current!==u||id!==session)return;current=null;next(id);};
  u.onerror=e=>{if(id!==session||current!==u)return;stop();if(!['interrupted','canceled'].includes(e.error))status.textContent=box.dataset.unavailable;};
  try{synth.speak(u);}catch(e){stop();status.textContent=box.dataset.unavailable;}
}
toggle.addEventListener('click',()=>{
  status.textContent='';
  if(active){stop();return;}
  stop();queue=spokenText();if(!queue.length)return;
  setActive(true);next(session);
});
window.addEventListener('pagehide',stop);
})();