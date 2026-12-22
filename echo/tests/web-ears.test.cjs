const {test}=require('node:test'),assert=require('node:assert/strict'),vm=require('node:vm'),fs=require('node:fs'),path=require('node:path');
const code=fs.readFileSync(path.join(__dirname,'../web/web-ears.js'),'utf8');
class El{constructor(){this.open=true;this.hidden=false;this.disabled=false;this.value='';this.listeners={};this.classList={toggle(){},contains(){return false;}}}setAttribute(k,v){this[k]=v;}addEventListener(k,v){this.listeners[k]=v;}dispatchEvent(e){this.lastEvent=e.type;}focus(){}}
function setup(allow=true){
 const ids=['chatMic','chatInput','echoChat','chatConversation','chatEarsStatus'],el=Object.fromEntries(ids.map(id=>[id,new El()]));
 let recognition,started=0,aborted=0;
 class Recognition{constructor(){recognition=this;}start(){started++;this.onstart();}abort(){aborted++;this.onend();}}
 const window={SpeechRecognition:Recognition,confirm:()=>allow,addEventListener(){}};
 const document={hidden:false,getElementById:id=>el[id],addEventListener(){}};
 class Observer{observe(){}}
 vm.runInNewContext(code,{window,document,location:{protocol:'https:',search:''},navigator:{language:'en-IN'},URLSearchParams,MutationObserver:Observer,Event:class{constructor(type){this.type=type;}}});
 return {el,get recognition(){return recognition},get started(){return started},get aborted(){return aborted}};
}
test('web Ears requires explicit consent and inserts editable text',()=>{
 const denied=setup(false);denied.el.chatMic.onclick();assert.equal(denied.started,0);
 const h=setup();h.el.chatInput.value='Hello';h.el.chatMic.onclick();assert.equal(h.started,1);
 h.recognition.onresult({results:[[{transcript:'Echo'}]]});assert.equal(h.el.chatInput.value,'Hello Echo');assert.equal(h.el.chatInput.lastEvent,'input');
});
test('closing web chat aborts recognition and rejects late results',()=>{
 const h=setup();h.el.chatMic.onclick();h.el.echoChat.open=false;h.el.echoChat.listeners.close();
 assert.equal(h.aborted,1);h.recognition.onresult({results:[[{transcript:'late'}]]});assert.equal(h.el.chatInput.value,'');
});
