// A narrow native bridge to the existing SQUARE Python project.
// No arbitrary commands, filesystem reads, authentication, or private skills are exposed.
const fs = require('node:fs');
const path = require('node:path');
const { spawn } = require('node:child_process');
const PUBLIC = new Set(['time','weather','news']);
const MODES = new Set(['friendly','teacher','pa','opponent']);
const MOODS = new Set(['chill','caring','playful','sleepy','hyper']);
const REQUIRED = ['brain/chat.py','brain/llm.py','skills/core.py','skills/clock.py','vault/onboarding.py','requirements.txt'];
const safe = (ok,text) => ({ok:!!ok,text:String(text).slice(0,12000)});
function validateRequest(r) {
  if(!r || typeof r!=='object' || Array.isArray(r) || Object.keys(r).some(k=>!['kind','text','mode','mood','name'].includes(k))) return null;
  if(typeof r.text!=='string'||r.text.length>2000||r.text.includes('\0')) return null;
  const text=r.text.trim();
  if(r.kind==='brain'&&text&&MODES.has(r.mode)&&MOODS.has(r.mood))return {kind:'brain',text,mode:r.mode,mood:r.mood};
  if(r.kind==='skill'&&PUBLIC.has(r.name))return {kind:'skill',name:r.name,text};
  return null;
}
function projectRoot(dir) {
  if(typeof dir!=='string'||!path.isAbsolute(dir))return null;
  try{
    const root=fs.realpathSync(dir);
    if(!REQUIRED.every(f=>fs.statSync(path.join(root,f)).isFile()))return null;
    return root;
  }catch{return null;}
}
function choosePython(root,platform=process.platform){
  const exe=path.join(root,'.venv',platform==='win32'?'Scripts':'bin',platform==='win32'?'python.exe':'python');
  if(fs.existsSync(exe))return {command:exe,prefix:[],launcher:false};
  return platform==='win32'?{command:'py.exe',prefix:['-3'],launcher:true}:{command:'python3',prefix:[],launcher:false};
}
function createWorkspace(options={}){
  const spawnFn=options.spawn||spawn, platform=options.platform||process.platform;
  const bridge=options.bridge||path.join(__dirname,'legacy_bridge.py');
  let root=projectRoot(options.root||path.resolve(__dirname,'../..')), active=null;
  function status(){return {available:!!root,platform,privateConsole:platform==='win32'&&!!root};}
  function select(dir){const candidate=projectRoot(dir);if(!candidate)return false;cancel();root=candidate;return true;}
  function cancel(){if(active){const c=active;active=null;c.finish(safe(false,'Workspace request cancelled.'));c.proc.kill();return true;}return false;}
  function run(request){
    const r=validateRequest(request);
    if(!r)return Promise.resolve(safe(false,'That workspace request is not supported.'));
    if(!root)return Promise.resolve(safe(false,'Connect your verified SQUARE project folder first.'));
    if(active)return Promise.resolve(safe(false,'A workspace request is already running.'));
    const python=choosePython(root,platform);
    return new Promise(resolve=>{
      let proc;
      try{proc=spawnFn(python.command,[...python.prefix,bridge],{cwd:root,shell:false,windowsHide:true,stdio:['pipe','pipe','ignore']});}
      catch{return resolve(safe(false,'Python could not start. Install the original project dependencies.'));}
      let settled=false,out='',timer=null;
      const entry={proc,finish};
      active=entry;
      function finish(result){
        if(settled)return;settled=true;clearTimeout(timer);if(active===entry)active=null;resolve(result);
      }
      timer=setTimeout(()=>{finish(safe(false,'Workspace request timed out.'));proc.kill();},40000);
      proc.stdout.setEncoding('utf8');
      proc.stdout.on('data',s=>{if(settled)return;out+=s;if(out.length>64000){finish(safe(false,'Workspace response exceeded its limit.'));proc.kill();}});
      proc.on('error',()=>finish(safe(false,'Python could not start. Install the original project dependencies.')));
      proc.stdin.on('error',()=>finish(safe(false,'Could not communicate with the local Brain.')));
      proc.on('close',code=>{
        if(settled)return;
        if(code!==0)return finish(safe(false,'Original SQUARE Python process failed. Check its dependencies.'));
        try{const parsed=JSON.parse(out);if(typeof parsed.ok!=='boolean'||typeof parsed.text!=='string')throw Error('invalid response');finish(safe(parsed.ok,parsed.text));}
        catch{finish(safe(false,'The workspace returned an invalid response.'));}
      });
      proc.stdin.end(JSON.stringify(r));
    });
  }
  function openPrivate(action=false){
    if(!root||platform!=='win32')return Promise.resolve(safe(false,'Private workspace requires the original SQUARE Windows Python project.'));
    const python=choosePython(root,platform);
    // Fixed script and fixed brain/chat.py command. No shell-string interpolation.
    return new Promise(resolve=>{
      let proc;
      try{proc=spawnFn('powershell.exe',['-NoLogo','-NoProfile','-NonInteractive','-File',path.join(__dirname,'open-legacy.ps1'),'-ProjectRoot',root,'-PythonExe',python.command,...(python.launcher?['-UseLauncher']:[]),...(action===true?['-VaultLogin']:action==='setup'?['-VaultSetup']:action==='security'?['-VaultSecurity']:action==='memory'?['-VaultMemory']:action==='recovery'?['-VaultRecovery']:[])],{cwd:root,shell:false,windowsHide:true,stdio:'ignore'});}
      catch{return resolve(safe(false,'Could not open the private terminal.'));}
      proc.on('error',()=>resolve(safe(false,'Could not open the private terminal.')));
      proc.on('close',code=>resolve(code===0?safe(true,action==='recovery'?'Continue recovery in the private terminal.':action==='memory'?'Check encrypted memory in the private terminal.':action==='security'?'Manage protection in the new private terminal.':action==='setup'?'Continue Vault profile setup in the private terminal.':action===true?'Continue Google sign-in or unlock in the private terminal. Check the result there.':'Private SQUARE terminal launched. Unlock the Vault and use the original commands there.'):safe(false,'Could not open the private terminal. Check Python and the original SQUARE setup.')));
    });
  }
  return {status,select,run,cancel,openPrivate,getRoot:()=>root};
}
module.exports={createWorkspace,projectRoot,validateRequest,choosePython};
