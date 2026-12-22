const {test}=require('node:test'),assert=require('node:assert/strict'),vm=require('node:vm'),fs=require('node:fs'),path=require('node:path'),{randomUUID}=require('node:crypto');
const modes=require('../web/mode-state.js'),moods=require('../web/mood-state.js');
const code=fs.readFileSync(path.join(__dirname,'../web/chat.js'),'utf8');
class Element{
  constructor(){this.hidden=false;this.disabled=false;this.open=false;this.value='';this.children=[];this.dataset={};this.style={};this.listeners={};this.classList={toggle(){}};this.textContent='';}
  setAttribute(k,v){this[k]=v;}
  addEventListener(k,fn){(this.listeners[k]??=[]).push(fn);}
  emit(k){for(const fn of this.listeners[k]||[])fn({preventDefault(){}});}
  append(...nodes){this.children.push(...nodes);}
  replaceChildren(){this.children=[];}
  focus(){}
  showModal(){this.open=true;}
  close(){this.open=false;this.emit('close');}
}
const flush=()=>new Promise(r=>setImmediate(r));
async function setup(protocol='square:',signedIn=false){
  const els=new Map(),get=id=>{if(!els.has(id))els.set(id,new Element());return els.get(id);};
  get('brainControls').hidden=true;get('mode').value='Teacher';get('workspacePanel').hidden=true;
  const storage=new Map(signedIn?[]:[['square-guest','1']]),writes=[],asks=[],ends=[],cloud=[];
  let nextId=0,resolveAsk,reset,authChange,delay=false, startResult=null,pdfClears=0;
  const brain={start:async()=>startResult||{ok:true,id:'session-'+(++nextId)},ask:(id,r)=>{asks.push({id,r});return delay?new Promise(res=>resolveAsk=res):Promise.resolve({ok:true,text:'AI answer '+r.text});},end:async id=>{ends.push(id);return true;},onReset:fn=>reset=fn};
  const sb={auth:{onAuthStateChange:fn=>authChange=fn,getSession:async()=>({data:{session:{user:{id:'owner-one'}}}})},from:()=>({select:()=>({eq(){return this;},order(){return this;},limit:async()=>({data:[]})}),insert:async row=>{cloud.push(row);return {};}})};
  const moodState=moods.createState('caring'),modeState=modes.createState('teacher'),suggestions=Array.from({length:3},()=>new Element());
  const win={closePDFTeacher:()=>pdfClears++,EchoMoods:moods,EchoMoodState:moodState,EchoModes:modes,EchoModeState:modeState,squareBrain:brain,EchoChatEngine:{reply:p=>({text:'Offline '+p,route:'local'})},addEventListener(){},confirm:()=>true,supabase:{createClient:()=>sb},SQUARE_CONFIG:{url:'fake',key:'fake'}};
  const document={hidden:false,documentElement:{dataset:{chatWorld:'Caring · Soft'}},getElementById:get,createElement:()=>new Element(),querySelectorAll:()=>suggestions,addEventListener(){},head:{append:s=>s.onload()}};
  vm.runInNewContext(code,{location:{protocol,search:'?echo=girl'},URLSearchParams,window:win,document,sessionStorage:{getItem:k=>storage.get(k),setItem:(k,v)=>{writes.push([k,v]);storage.set(k,v);},removeItem:k=>storage.delete(k)},crypto:{randomUUID},setTimeout:(fn)=>{fn();return 0;}});
  get('chatToggle').onclick();await flush();await flush();
  async function send(p){get('chatInput').value=p;get('chatForm').onsubmit({preventDefault(){}});await flush();}
  return {get,pdfClears:()=>pdfClears,moodState,modeState,suggestions,brain,asks,ends,writes,cloud,send,delay:()=>delay=true,resolve:r=>resolveAsk(r),reset:r=>reset(r),authChange:session=>authChange('SIGNED_IN',session),deny:()=>startResult={ok:false,text:'Consent declined'}};
}
test('native AI chat has explicit consent, separate transcript and no guest or cloud storage',async()=>{
  const h=await setup();
  assert.equal(h.get('brainControls').hidden,false);
  await h.get('brainToggle').onclick();
  assert.equal(h.get('brainToggle').textContent,'End AI session');
  await h.send('first');await h.send('follow up');
  assert.equal(h.asks.length,2);assert.equal(h.asks[0].id,h.asks[1].id);
  assert.equal(h.asks[0].r.mode,'teacher');assert.equal(h.asks[0].r.mood,'caring');
  assert.equal(h.writes.length,0);assert.equal(h.cloud.length,0);
  h.get('brainToggle').onclick();assert.equal(h.ends.length,1);
  await h.send('offline now');assert.equal(h.writes.length,1);
  assert.doesNotMatch(h.writes[0][1],/AI answer/);
});
test('cancel or closing panel discards late AI responses and restores offline mode',async()=>{
  const h=await setup();await h.get('brainToggle').onclick();
  h.delay();await h.send('private draft');assert.equal(h.get('brainCancel').hidden,false);
  h.get('brainCancel').onclick();h.resolve({ok:true,text:'late AI reply'});await flush();
  assert.equal(h.get('brainToggle').textContent,'Use AI Brain');assert.equal(h.get('chatInput').value,'');assert.equal(h.writes.length,0);
  await h.get('brainToggle').onclick();h.get('echoChat').close();assert.equal(h.ends.length,2);
});
test('signed-in AI never writes to Supabase and account changes clear the native session',async()=>{
  const h=await setup('square:',true);
  await h.get('brainToggle').onclick();
  await h.send('private AI question');assert.equal(h.cloud.length,0);
  const prior=h.pdfClears();h.authChange({user:{id:'owner-two'}});await flush();assert.equal(h.pdfClears(),prior+1);
  assert.equal(h.ends.length,1);
  assert.equal(h.get('brainToggle').textContent,'Use AI Brain');
  await h.send('offline account message');assert.equal(h.cloud.length,1);assert.equal(h.cloud[0].user_id,'owner-two');
});
test('web chat never exposes native AI controls even if a bridge object exists',async()=>{
  const h=await setup('https:');
  assert.equal(h.get('brainControls').hidden,true);assert.equal(h.get('brainToggle').onclick,undefined);
  await h.send('hello');assert.equal(h.asks.length,0);assert.equal(h.writes.length,1);
});
test('native consent decline leaves offline chat available',async()=>{
  const h=await setup();h.deny();await h.get('brainToggle').onclick();
  assert.equal(h.get('brainToggle').textContent,'Use AI Brain');assert.match(h.get('chatStatus').textContent,/Consent declined/);
  await h.send('hello');assert.equal(h.asks.length,0);assert.equal(h.writes.length,1);
});
test('host reset clears the AI transcript and shuts down future requests until re-enabled',async()=>{
  const h=await setup();await h.get('brainToggle').onclick();
  await h.send('first');
  h.reset({id:'session-1',message:'AI session expired.'});
  assert.equal(h.get('brainToggle').textContent,'Use AI Brain');
  assert.match(h.get('chatStatus').textContent,/expired/);
  assert.equal(h.get('chatInput').value,'');
});

test('switching modes changes the next request without clearing context or writing AI turns',async()=>{
  const h=await setup();await h.get('brainToggle').onclick();
  await h.send('first');h.modeState.set('pa');
  assert.match(h.suggestions[0].dataset.chatPrompt,/plan/);
  h.delay();await h.send('second');h.modeState.set('opponent');
  h.resolve({ok:true,text:'second answer'});await flush();
  assert.equal(h.asks[0].id,h.asks[1].id);
  assert.deepEqual(h.asks.map(a=>a.r.mode),['teacher','pa']);
  assert.equal(h.asks[1].r.mood,'caring');
  assert.ok(h.get('chatLog').children.some(e=>e.textContent.endsWith(' · PA · Caring')));
  assert.equal(h.ends.length,0);assert.equal(h.writes.length,0);assert.equal(h.cloud.length,0);
});

test('Eyes and manual mood changes affect only future AI turns and keep the role',async()=>{
 const h=await setup();await h.get('brainToggle').onclick();
 await h.send('first');h.moodState.setSource('eyes');
 h.moodState.eyes({phase:'start',id:'sample',requested:true});
 h.moodState.eyes({phase:'end',id:'sample',mood:'playful'});
 h.delay();await h.send('second');h.moodState.manual('sleepy');
 h.resolve({ok:true,text:'second answer'});await flush();
 assert.deepEqual(h.asks.map(a=>a.r.mood),['caring','playful']);
 assert.ok(h.asks.every(a=>a.r.mode==='teacher'&&a.id===h.asks[0].id));
 assert.ok(h.get('chatLog').children.some(e=>e.textContent.endsWith(' · Teacher · Playful')));
 assert.equal(h.ends.length,0);assert.equal(h.writes.length,0);assert.equal(h.cloud.length,0);
});
