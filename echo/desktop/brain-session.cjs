// Local, session-scoped Brain. No localhost server, credentials, history imports, or private IPC.
const fs=require('node:fs');
const path=require('node:path');
const {spawn}=require('node:child_process');
const {randomUUID}=require('node:crypto');
const {projectRoot,choosePython}=require('./legacy.cjs');
const {validPdf}=require('./pdf-file.cjs');
const MODES=new Set(['friendly','teacher','pa','opponent']);
const MOODS=new Set(['chill','caring','playful','sleepy','hyper']);
const MAX_FRAME=160000, MAX_REPLY=12000;
const fail=(text,reset=false)=>({ok:false,text,reset});
function valid(r){
  return !!r&&typeof r==='object'&&!Array.isArray(r)&&Object.keys(r).sort().join(',')==='mode,mood,text'
    &&typeof r.text==='string'&&r.text.trim().length>0&&r.text.length<=2000&&!r.text.includes('\0')
    &&MODES.has(r.mode)&&MOODS.has(r.mood);
}
function supportedRoot(root){
  const trusted=projectRoot(root);
  try{return trusted&&fs.statSync(path.join(trusted,'brain/providers.py')).isFile()?trusted:null;}catch{return null;}
}
function createBrainSession(options={}){
  const spawnFn=options.spawn||spawn,platform=options.platform||process.platform;
  const pdf=options.pdf===true;
  const script=options.script||path.join(__dirname,pdf?'pdf_session.py':'brain_session.py');
  const timeoutMs=options.timeoutMs??40000,idleMs=options.idleMs??900000;
  const onReset=options.onReset||(()=>{});
  let active=null;
  function readyRoot(root){const trusted=supportedRoot(root);if(!trusted)return null;try{if(!pdf&&!fs.statSync(path.join(trusted,'brain/groq_provider.py')).isFile())return null;return !pdf||['brain/pdf_teacher.py','brain/teacher_prompts.py'].every(f=>fs.statSync(path.join(trusted,f)).isFile())?trusted:null;}catch{return null;}}
  function status(root){return {available:!!readyRoot(root),active:!!active};}
  function reset(message='AI session ended.'){
    if(!active)return false;
    const s=active;active=null;clearTimeout(s.idle);
    if(s.pending){clearTimeout(s.pending.timer);const p=s.pending;s.pending=null;p.resolve(fail(message,true));}
    if(s.proc){try{s.proc.stdin.end();}catch{}try{s.proc.kill();}catch{}}
    try{onReset({id:s.id,message});}catch{}
    return true;
  }
  function idle(s){clearTimeout(s.idle);s.idle=setTimeout(()=>{if(active===s)reset('AI session expired after 15 minutes idle.');},idleMs);s.idle.unref?.();}
  function open(root,document=null){
    const trusted=readyRoot(root);
    if(!trusted)return fail('Connect a trusted SQUARE folder containing Brain Step 1 or later in Tools.');
    if(active)return fail('End the existing AI session first.');
    if(pdf?!validPdf(document):document!==null)return fail('Unsupported document attachment.');
    const s=active={id:randomUUID(),root:trusted,document,proc:null,pending:null,buffer:'',idle:null};
    idle(s);return {ok:true,id:s.id};
  }
  function end(id){
    if(!active||id!==active.id)return false;
    return reset();
  }
  function attach(s){
    const python=choosePython(s.root,platform);
    let proc;
    try{proc=spawnFn(python.command,[...python.prefix,'-u',script],{cwd:s.root,shell:false,windowsHide:true,stdio:['pipe','pipe','ignore']});}
    catch{reset('Python could not start. Check your local SQUARE installation.');return false;}
    s.proc=proc;proc.stdout.setEncoding('utf8');
    proc.stdout.on('data',chunk=>{
      if(active!==s)return;
      s.buffer+=chunk;
      if(s.buffer.length>MAX_FRAME){reset('Brain response exceeded its limit. Start a new session.');return;}
      const newline=s.buffer.indexOf('\n');if(newline<0)return;
      const line=s.buffer.slice(0,newline);s.buffer=s.buffer.slice(newline+1);
      const pending=s.pending;
      if(!pending||s.buffer.length){reset('Invalid Brain response. Start a new session.');return;}
      let data;
      try{data=JSON.parse(line);}catch{reset('Invalid Brain response. Start a new session.');return;}
      if(!data||Object.keys(data).sort().join(',')!=='id,ok,text'||data.id!==pending.id||typeof data.ok!=='boolean'||typeof data.text!=='string'||data.text.length>MAX_REPLY*2){
        reset('Invalid Brain response. Start a new session.');return;
      }
      clearTimeout(pending.timer);s.pending=null;idle(s);
      pending.resolve({ok:data.ok,text:data.text,reset:false});
    });
    proc.on('error',()=>{if(active===s)reset('Python could not start. Check your local SQUARE installation.');});
    proc.on('close',()=>{if(active===s)reset('Brain disconnected. Start a new session.');});
    proc.stdin.on('error',()=>{if(active===s)reset('Brain connection failed. Start a new session.');});
    return true;
  }
  function ask(id,r){
    const s=active;
    if(!s||id!==s.id)return Promise.resolve(fail('AI session ended. Start a new session.',true));
    if(!valid(r)||(pdf&&r.mode!=='teacher'))return Promise.resolve(fail('Unsupported Brain request.'));
    if(s.pending)return Promise.resolve(fail('A Brain request is already running.'));
    clearTimeout(s.idle);
    return new Promise(resolve=>{
      const request={id:randomUUID(),text:r.text.trim(),mode:r.mode,mood:r.mood};
      const pending=s.pending={id:request.id,resolve,timer:setTimeout(()=>{if(active===s)reset('Brain timed out. Session cleared; start again.');},timeoutMs)};
      if(!s.proc&&!attach(s))return;
      try{if(s.document){request.pdf=s.document.toString('base64');s.document=null;}s.proc.stdin.write(JSON.stringify(request)+'\n');}
      catch{if(active===s&&s.pending===pending)reset('Brain connection failed. Start a new session.');}
    });
  }
  return {status,open,ask,end,reset};
}
module.exports={createBrainSession,valid,supportedRoot};
