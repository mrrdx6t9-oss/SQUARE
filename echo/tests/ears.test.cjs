const {test}=require('node:test'),assert=require('node:assert/strict');
const {EventEmitter}=require('node:events');
const {PassThrough}=require('node:stream');
const {spawnSync}=require('node:child_process');
const path=require('node:path');
const {createEars,parseRecognition}=require('../desktop/ears.cjs');
class FakeRecognizer extends EventEmitter{
  constructor({stuck=false}={}){super();this.stdout=new PassThrough();this.kills=0;this.stuck=stuck;}
  kill(){this.kills++;if(!this.stuck)setImmediate(()=>this.emit('close',1));return true;}
  output(...lines){for(const line of lines)this.stdout.write(line);}
  close(code=0){this.emit('close',code);}
}
test('Ears protocol handles one bounded transcription and rejects malformed, private or oversized output',()=>{
  assert.deepEqual(parseRecognition(['{"status":"ok","text":"  Hello Echo  "}']),{ok:true,status:'ok',text:'Hello Echo'});
  for(const lines of [[],['{"status":"ok","text":""}'],['{"status":"ok","text":"x\\u0000y"}'],[JSON.stringify({status:'ok',text:'x'.repeat(2001)})],['{}'],['raw provider error with secret'],['{"status":"ok","text":"hello"}','{"status":"ok","text":"second"}']]){
    const r=parseRecognition(lines);assert.equal(r.ok,false);assert.equal(r.status,'invalid');assert.doesNotMatch(r.message,/secret/);
  }
  for(const status of ['language','silence','unclear','unavailable'])assert.equal(parseRecognition([JSON.stringify({status})]).status,status);
});
test('single-utterance Ears starts, reports listening, returns text and prevents overlap',async()=>{
  const child=new FakeRecognizer(),states=[];
  const ears=createEars({spawnRecognizer:()=>child,onState:s=>states.push(s)});
  const p=ears.start();assert.equal(ears.state().busy,true);assert.equal((await ears.start()).status,'busy');
  child.output('REA','DY\r\n','{"status":"ok","text":"What is the time?"}\n');child.close();
  assert.deepEqual(await p,{ok:true,status:'ok',text:'What is the time?'});
  assert.deepEqual(states,['starting','listening','idle']);assert.equal(ears.state().busy,false);
});
test('cancel discards even a late transcript and waits for the recognizer to exit',async()=>{
  const child=new FakeRecognizer(),ears=createEars({spawnRecognizer:()=>child});
  const p=ears.start();assert.equal(ears.cancel(),true);assert.equal(ears.state().busy,true);
  child.output('{"status":"ok","text":"late transcript"}\n');
  assert.equal((await p).status,'cancelled');assert.equal(child.kills,1);assert.equal(ears.state().busy,false);
});
test('timeout and oversized output terminate the mic, and spawn failures are sanitized',async()=>{
  const child=new FakeRecognizer(),ears=createEars({spawnRecognizer:()=>child,timeoutMs:15});
  assert.equal((await ears.start()).status,'timeout');assert.equal(child.kills,1);
  const huge=new FakeRecognizer(),e=createEars({spawnRecognizer:()=>huge});const p=e.start();
  huge.output('x'.repeat(17000));assert.equal((await p).status,'invalid');assert.equal(huge.kills,1);
  const fail=createEars({spawnRecognizer:()=>{throw Error('secret') }});assert.equal((await fail.start()).status,'unavailable');
});
test('a process that fails to stop blocks subsequent microphone use',async()=>{
  const child=new FakeRecognizer({stuck:true}),ears=createEars({spawnRecognizer:()=>child,timeoutMs:15,stopGraceMs:15});
  assert.equal((await ears.start()).status,'blocked');assert.equal(ears.state().blocked,true);assert.equal((await ears.start()).status,'blocked');
});
test('Windows CI syntax-checks the actual PowerShell script without accessing hardware',{skip:process.platform!=='win32'},()=>{
  const file=path.resolve(__dirname,'../desktop/dictate.ps1');
  const script='$tokens=$null;$errors=$null;[System.Management.Automation.Language.Parser]::ParseFile($env:SQUARE_EARS_SCRIPT,[ref]$tokens,[ref]$errors)>$null;if($errors.Count){$errors|Out-String|Write-Error;exit 1}';
  const r=spawnSync('powershell.exe',['-NoLogo','-NoProfile','-NonInteractive','-Command',script],{env:{...process.env,SQUARE_EARS_SCRIPT:file},encoding:'utf8',timeout:15000});
  assert.equal(r.status,0,r.stderr||r.error?.message);
});
