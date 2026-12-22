const {test}=require('node:test'),assert=require('node:assert/strict'),vm=require('node:vm'),fs=require('node:fs'),path=require('node:path');
const code=fs.readFileSync(path.join(__dirname,'../web/ears.js'),'utf8');
class Element{
  constructor(){this.hidden=false;this.disabled=false;this.open=true;this.value='';this.events=[];this.listeners={};this.classList={toggle(){}};}
  setAttribute(key,val){this[key]=val;}
  addEventListener(key,cb){this.listeners[key]=cb;}
  dispatchEvent(e){this.events.push(e.type);}
  focus(){}
}
async function setup(protocol='square:'){
  const ids=['echoChat','chatMic','chatInput','chatEarsStatus','chatConversation','workspaceMic','workspaceInput','workspaceEarsStatus','workspacePanel'];
  const el=Object.fromEntries(ids.map(i=>[i,new Element()]));
  el.workspacePanel.hidden=true;el.workspaceInput.hidden=true;
  let result,cancels=0,calls=0,state;
  const native={status:async()=>({supported:true,blocked:false}),start:()=>{calls++;return new Promise(r=>result=r);},cancel:async()=>{cancels++;return true;},onState:cb=>state=cb};
  const document={hidden:false,getElementById:id=>el[id],addEventListener(){}};
  class Observer{constructor(cb){this.cb=cb;}observe(){}}
  vm.runInNewContext(code,{location:{protocol,search:''},URLSearchParams,window:{squareEars:native},document,MutationObserver:Observer,Event:class{constructor(type){this.type=type;}}});
  await new Promise(r=>setImmediate(r));
  return {el,finish:r=>result(r),get cancels(){return cancels},get calls(){return calls},state:s=>state(s)};
}
test('Ears inserts editable text without submitting chat or running Workspace',async()=>{
  const h=await setup();h.el.chatInput.value='Question:';
  h.el.chatMic.onclick();h.state('listening');assert.match(h.el.chatEarsStatus.textContent,/Listening/);
  h.finish({ok:true,text:'hello'});await new Promise(r=>setImmediate(r));
  assert.equal(h.el.chatInput.value,'Question: hello');assert.deepEqual(h.el.chatInput.events,['input']);
  h.el.chatConversation.hidden=true;h.el.workspacePanel.hidden=false;h.el.workspaceInput.hidden=false;
  h.el.workspaceMic.onclick();h.finish({ok:true,text:'Kolkata'});await new Promise(r=>setImmediate(r));
  assert.equal(h.el.workspaceInput.value,'Kolkata');assert.deepEqual(h.el.workspaceInput.events,['input']);
});
test('closing the chat cancels dictation and discards a late result',async()=>{
  const h=await setup();h.el.chatMic.onclick();h.el.echoChat.open=false;h.el.echoChat.listeners.close();
  assert.equal(h.cancels,1);h.finish({ok:true,text:'not sent'});await new Promise(r=>setImmediate(r));assert.equal(h.el.chatInput.value,'');
});
test('ordinary web cannot initiate native microphone requests',async()=>{
  const h=await setup('https:');assert.equal(h.el.chatMic.onclick,undefined);assert.equal(h.calls,0);
});
