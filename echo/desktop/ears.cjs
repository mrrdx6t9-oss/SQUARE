// Bounded, single-utterance local speech recognition. No audio is stored or forwarded.
const messages={
  language:'Install an English Windows desktop speech recognition language, then try again.',
  silence:'No speech detected. Try again.',
  unclear:'Echo could not recognize that clearly. Try again or type your message.',
  unavailable:'Local speech recognition is unavailable. Check your Windows microphone and speech settings.',
  invalid:'The speech recognizer returned an invalid response.',
  cancelled:'Voice input cancelled.',
  timeout:'Voice input timed out. Try again.',
  busy:'Another microphone session is already active.',
  blocked:'Microphone process did not stop cleanly. Restart SQUARE before speaking again.'
};
const failure=status=>({ok:false,status,message:messages[status]||messages.unavailable});
function parseRecognition(lines){
  const records=lines.filter(x=>x&&x!=='READY');
  if(records.length!==1)return failure('invalid');
  try{
    const r=JSON.parse(records[0]);
    if(!r||typeof r!=='object'||Array.isArray(r))return failure('invalid');
    if(r.status==='ok'){
      if(typeof r.text!=='string'||r.text.length>2000||!r.text.trim()||/[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]/.test(r.text))return failure('invalid');
      return {ok:true,status:'ok',text:r.text.trim()};
    }
    return ['language','silence','unclear','unavailable'].includes(r.status)?failure(r.status):failure('invalid');
  }catch{return failure('invalid');}
}
function createEars({spawnRecognizer,onState=()=>{},timeoutMs=20000,stopGraceMs=1500}={}){
  let current=null,blocked=false;
  function state(){return {busy:!!current,blocked};}
  function emit(status){try{onState(status);}catch{}}
  function start(){
    if(blocked)return Promise.resolve(failure('blocked'));
    if(current)return Promise.resolve(failure('busy'));
    return new Promise(resolve=>{
      let child;
      try{child=spawnRecognizer();}catch{return resolve(failure('unavailable'));}
      const s={child,buffer:'',lines:[],bytes:0,reason:null,timer:null,grace:null,done:false,finish:null};
      current=s;
      const finish=(r,stuck=false)=>{
        if(s.done)return;s.done=true;clearTimeout(s.timer);clearTimeout(s.grace);
        if(current===s)current=null;if(stuck)blocked=true;
        emit(stuck?'blocked':'idle');resolve(r);
      };
      const stop=reason=>{
        if(s.done||s.reason)return;
        s.reason=reason;emit('stopping');
        s.grace=setTimeout(()=>finish(failure('blocked'),true),stopGraceMs);
        try{child.kill();}catch{}
      };
      s.finish=stop;
      emit('starting');
      s.timer=setTimeout(()=>stop('timeout'),timeoutMs);
      child.stdout.setEncoding('utf8');
      child.stdout.on('data',chunk=>{
        if(s.done||s.reason)return;
        s.bytes+=Buffer.byteLength(chunk,'utf8');
        if(s.bytes>16000){stop('invalid');return;}
        s.buffer+=chunk;const parts=s.buffer.split(/\r?\n/);s.buffer=parts.pop();
        for(const line of parts){if(line==='READY'){emit('listening');}else if(line.trim())s.lines.push(line.trim());}
      });
      child.on('error',()=>stop('unavailable'));
      child.on('close',code=>{
        if(s.done)return;
        if(s.reason)return finish(failure(s.reason));
        if(s.buffer.trim())s.lines.push(s.buffer.trim());
        if(code!==0)return finish(failure('unavailable'));
        finish(parseRecognition(s.lines));
      });
    });
  }
  function cancel(){if(!current)return false;current.finish('cancelled');return true;}
  return {start,cancel,state};
}
module.exports={createEars,parseRecognition,failure};
