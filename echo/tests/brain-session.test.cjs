const {test}=require('node:test'),assert=require('node:assert/strict');
const fs=require('node:fs'),os=require('node:os'),path=require('node:path');
const {createBrainSession,valid}=require('../desktop/brain-session.cjs');
const request=text=>({text,mode:'teacher',mood:'caring'});
function fixture(t){
  const root=fs.mkdtempSync(path.join(os.tmpdir(),'square-brain-session-'));
  const sessions=[];
  t.after(async()=>{
    for(const session of sessions)session.reset();
    // Windows locks a worker's current directory until its process exits.
    await fs.promises.rm(root,{recursive:true,force:true,maxRetries:12,retryDelay:100});
  });
  for(const file of ['brain/chat.py','skills/core.py','skills/clock.py','vault/onboarding.py','requirements.txt']){
    const p=path.join(root,file);fs.mkdirSync(path.dirname(p),{recursive:true});fs.writeFileSync(p,'');
  }
  for(const file of ['llm.py','modes.py','moods.py'])fs.copyFileSync(path.join(__dirname,'../../brain',file),path.join(root,'brain',file));
  // Real Brain logic and session adapter with only the provider replaced.
  fs.writeFileSync(path.join(root,'brain/providers.py'),`import time
class ProviderError(RuntimeError): pass
def provider_status(): return {"message":"test"}
class Fake:
 def generate(self, messages, instruction, document=None):
  if messages[-1]["text"] == "slow": time.sleep(3)
  if messages[-1]["text"] == "fail": raise RuntimeError("PRIVATE_PROVIDER_DETAIL")
  if messages[-1]["text"] == "large": return "X" * 15000
  history="|".join(m["text"] for m in messages if m["role"]=="user")
  if messages[-1]["text"].startswith("mode probe"): return instruction+" | "+history
  return history
def create_provider(): return Fake()
`);
  fs.writeFileSync(path.join(root,"brain/groq_provider.py"),"from providers import create_provider as create_groq_provider\n");
  return {root, createSession(options){const session=createBrainSession(options);sessions.push(session);return session;}};
}
test('session accepts only a bounded explicit message, mode and mood',()=>{
  assert.equal(valid(request('hello')),true);
  for(const r of [null,[],request(''),request('x'.repeat(2001)),request('a\0b'),{...request('hi'),file:'a'},{...request('hi'),mode:'admin'},{...request('hi'),mood:'bad'},{...request('hi'),history:[]}])assert.equal(valid(r),false);
});
test('real persistent Python Brain remembers follow-ups, bounds history, and isolates new sessions',async t=>{
  const {root,createSession}=fixture(t);const session=createSession({timeoutMs:5000});

  assert.equal(session.status(root).available,true);
  assert.equal((await session.ask('no-consent',request('hello'))).ok,false);
  const opened=session.open(root);assert.equal(opened.ok,true);
  assert.equal(session.open(root).ok,false);
  const id=opened.id;
  assert.equal((await session.ask(id,request('first marker'))).text,'first marker');
  assert.equal((await session.ask(id,request('follow up'))).text,'first marker|follow up');
  let error=await session.ask(id,request('fail'));assert.equal(error.ok,false);assert.doesNotMatch(error.text,/PRIVATE_PROVIDER_DETAIL/);
  assert.equal((await session.ask(id,request('third'))).text,'first marker|follow up|third');
  for(let i=0;i<13;i++)assert.equal((await session.ask(id,request('turn '+i))).ok,true);
  assert.doesNotMatch((await session.ask(id,request('latest'))).text,/first marker/);
  const large=await session.ask(id,request('large'));assert.equal(large.text.length,12000);
  assert.equal(session.end('wrong-id'),false);
  assert.equal(session.end(id),true);
  assert.equal((await session.ask(id,request('stale'))).reset,true);
  const newId=session.open(root).id;
  assert.equal((await session.ask(newId,request('fresh'))).text,'fresh');
});
test('cancellation kills pending context; stale replies cannot fill a new session',async t=>{
  const {root,createSession}=fixture(t);const reset=[];
  const session=createSession({timeoutMs:5000,onReset:r=>reset.push(r)});
  const id=session.open(root).id;
  assert.equal((await session.ask(id,request('ready'))).ok,true);
  const slow=session.ask(id,request('slow'));
  assert.equal((await session.ask(id,request('overlap'))).ok,false);
  session.end(id);
  assert.equal((await slow).reset,true);assert.equal(reset[0].id,id);
  const newId=session.open(root).id;
  assert.equal((await session.ask(newId,request('new'))).text,'new');
});
test('timeout and idle expiration clear the session and require consent again',async t=>{
  const {root,createSession}=fixture(t),session=createSession({timeoutMs:1000,idleMs:40});

  let id=session.open(root).id;
  let response=await session.ask(id,request('slow'));
  assert.equal(response.reset,true);assert.match(response.text,/timed out/);
  id=session.open(root).id;
  await new Promise(r=>setTimeout(r,90));
  assert.equal(session.status(root).active,false);
  assert.equal((await session.ask(id,request('late'))).reset,true);
});

test('malformed or mismatched child replies end the session without exposing raw output',async t=>{
  const {root,createSession}=fixture(t),script=path.join(root,'bad-worker.py');
  fs.writeFileSync(script,'import sys\nsys.stdin.readline()\nprint("PRIVATE_RAW_OUTPUT", flush=True)\n');
  const session=createSession({script,timeoutMs:5000});
  const id=session.open(root).id;
  const result=await session.ask(id,request('hello'));
  assert.equal(result.reset,true);assert.equal(result.ok,false);
  assert.doesNotMatch(result.text,/PRIVATE_RAW_OUTPUT/);
});

test('real Brain switches role instructions within the same session and retains the separate mood',async t=>{
  const {root,createSession}=fixture(t),session=createSession({timeoutMs:5000});
  const id=session.open(root).id;
  await session.ask(id,request('mode-context marker'));
  for(const [mode,pattern] of Object.entries({friendly:/warm, casual, friend-like/,teacher:/patient teacher/,pa:/efficient personal assistant/,opponent:/friendly rival/})){
    const result=await session.ask(id,{...request('mode probe '+mode),mode});
    assert.equal(result.ok,true);assert.match(result.text,pattern);assert.match(result.text,/Caring: gentle and supportive/);assert.match(result.text,/mode-context marker/);
  }
  assert.equal((await session.ask(id,{...request('bad'),mode:'caring'})).ok,false);
});

test('all five mood instructions switch independently of the original role in a real Brain worker',async t=>{
 const {root,createSession}=fixture(t),session=createSession({timeoutMs:5000});
 const id=session.open(root).id;await session.ask(id,request('context anchor'));
 for(const [mood,label] of Object.entries({chill:'Chill',caring:'Caring',playful:'Playful',sleepy:'Sleepy',hyper:'Hyper'})){
   const result=await session.ask(id,{...request('mode probe '+mood),mood});
   assert.equal(result.ok,true);assert.match(result.text,/patient teacher/);
   assert.match(result.text,new RegExp(label+':'));assert.match(result.text,/context anchor/);
 }
});
