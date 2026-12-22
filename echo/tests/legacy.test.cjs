const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs'),os=require('node:os'),path=require('node:path'),{spawnSync}=require('node:child_process');
const {validateRequest,projectRoot,choosePython,createWorkspace}=require('../desktop/legacy.cjs');
const platform=process.platform, launcher=platform==='win32'?'py.exe':'python3', prefix=platform==='win32'?['-3']:[];
const pythonAvailable=spawnSync(launcher,[...prefix,'--version'],{stdio:'ignore'}).status===0;
const question={kind:'brain',text:'  Hello  ',mode:'teacher',mood:'caring'};
test('workspace validates all operations and refuses private or injected actions',()=>{
  assert.deepEqual(validateRequest(question),{...question,text:'Hello'});
  for(const name of ['calendar','gmail','spotify','files','vault','../../secret','shell'])assert.equal(validateRequest({kind:'skill',name,text:''}),null);
  for(const r of [null,[],{...question,mode:'admin'},{...question,mood:'bad'},{...question,text:''},{...question,text:'x'.repeat(2001)},{...question,text:'a\0b'},{...question,cmd:'anything'}])assert.equal(validateRequest(r),null);
  for(const name of ['time','weather','news'])assert.ok(validateRequest({kind:'skill',name,text:''}));
});
function fixture(t){
  const root=fs.mkdtempSync(path.join(os.tmpdir(),'square-workspace-'));
  t.after(()=>fs.rmSync(root,{recursive:true,force:true}));
  const files={
    'requirements.txt':'','brain/chat.py':'','vault/onboarding.py':'','skills/__init__.py':'',
    'brain/llm.py':`mode=mood=None
def clear_conversation(): pass
def set_mode(v):
 global mode
 mode=v
 return True
def set_mood(v):
 global mood
 mood=v
 return True
def get_reply(text):
 if text=="error": return "Sorry, something went wrong: PRIVATE-SECRET"
 if text=="slow":
  import time
  time.sleep(5)
 return mode+"|"+mood+"|"+text
`,
    'skills/core.py':`from importlib import import_module
from types import SimpleNamespace
class SkillRegistry:
 def load_module(self,name):
  self.module=import_module(name)
  return True
 def execute(self,name,text):
  return SimpleNamespace(ok=True,message=self.module.run(text))
`,
    'skills/clock.py':'def run(text): return "clock:"+text\n',
    'skills/weather.py':'def run(text): return "weather:"+text\n',
    'skills/news.py':'def run(text): return "news:"+text\n',
    'skills/gmail.py':'raise RuntimeError("PRIVATE module must not import")',
  };
  for(const [file,data] of Object.entries(files)){const p=path.join(root,file);fs.mkdirSync(path.dirname(p),{recursive:true});fs.writeFileSync(p,data);}
  return root;
}
test('only complete trusted project roots can connect',t=>{
  const root=fixture(t);assert.equal(projectRoot(root),fs.realpathSync(root));assert.equal(projectRoot(path.join(root,'brain')),null);assert.equal(projectRoot('.'),null);
  assert.equal(choosePython(root,platform).command,launcher);
  const ws=createWorkspace({root:path.join(root,'invalid')});assert.equal(ws.status().available,false);
  assert.equal(ws.select(root),true);assert.equal(ws.status().available,true);
});
test('native Python bridge sends only one public request or one question and sanitizes failures',{skip:!pythonAvailable},async t=>{
  const root=fixture(t), ws=createWorkspace({root});
  assert.deepEqual(await ws.run(question),{ok:true,text:'teacher|caring|Hello'});
  assert.deepEqual(await ws.run({kind:'skill',name:'time',text:''}),{ok:true,text:'clock:'});
  assert.deepEqual(await ws.run({kind:'skill',name:'weather',text:'Kolkata'}),{ok:true,text:'weather:Kolkata'});
  assert.deepEqual(await ws.run({kind:'skill',name:'news',text:'technology'}),{ok:true,text:'news:technology'});
  assert.equal((await ws.run({kind:'skill',name:'gmail',text:'all'})).ok,false);
  const failure=await ws.run({...question,text:'error'});assert.equal(failure.ok,false);assert.doesNotMatch(failure.text,/PRIVATE-SECRET/);
  const running=ws.run({...question,text:'slow'});assert.equal((await ws.run(question)).ok,false);assert.equal(ws.cancel(),true);assert.match((await running).text,/cancelled/);
});
test('Python adapter also denies direct private requests and oversized input',{skip:!pythonAvailable},t=>{
  const root=fixture(t), bridge=path.join(__dirname,'../desktop/legacy_bridge.py');
  for(const input of [JSON.stringify({kind:'skill',name:'gmail',text:''}),JSON.stringify({...question,text:'a'.repeat(2001)}),'x'.repeat(17000),'{}']){
    const p=spawnSync(launcher,[...prefix,bridge],{cwd:root,input,encoding:'utf8'});assert.equal(p.status,0);assert.equal(JSON.parse(p.stdout).ok,false);
  }
});
test('Vault login dispatch is a fixed Windows terminal switch with no renderer output', async(t)=>{
  const calls=[];
  const workspace=createWorkspace({root:fixture(t),platform:'win32',spawn:(...args)=>{
    calls.push(args);const child=new (require('node:events').EventEmitter)();
    queueMicrotask(()=>child.emit('close',0));return child;
  }});
  const result=await workspace.openPrivate(true);
  assert.equal(result.ok,true);assert.match(result.text,/terminal/);
  await workspace.openPrivate();
  assert.equal((await workspace.openPrivate('setup')).ok,true);
  assert.deepEqual(calls[2][1],[...calls[1][1],'-VaultSetup']);
  assert.equal((await workspace.openPrivate('security')).ok,true);
  assert.deepEqual(calls[3][1],[...calls[1][1],'-VaultSecurity']);
  assert.equal((await workspace.openPrivate('memory')).ok,true);
  assert.deepEqual(calls[4][1],[...calls[1][1],'-VaultMemory']);
  assert.equal((await workspace.openPrivate('recovery')).ok,true);
  assert.deepEqual(calls[5][1],[...calls[1][1],'-VaultRecovery']);
  const [exe,args,opts]=calls[0];
  assert.equal(exe,'powershell.exe');assert.equal(opts.shell,false);assert.equal(opts.stdio,'ignore');
  assert.deepEqual(args,[...calls[1][1],'-VaultLogin']);
  assert.equal((await createWorkspace({platform:'linux'}).openPrivate(true)).ok,false);
});

test('offline Vault sign-in and terminal routing', {skip:!pythonAvailable},()=>{
  const p=spawnSync(launcher,[...prefix,'-S','-m','unittest','discover','-s','tests','-p','test_vault_*.py'],
    {cwd:path.resolve(__dirname,'../..'),encoding:'utf8',timeout:30000,env:{...process.env,PYTHONUTF8:'1'}});
  assert.equal(p.status,0,p.stderr);
  assert.match(p.stderr,/Ran [1-9]/);
});
