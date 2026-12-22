const {test}=require('node:test'),assert=require('node:assert/strict'),vm=require('node:vm'),fs=require('node:fs'),path=require('node:path'),{randomUUID}=require('node:crypto');
const history=require('../web/chat-history.js');
const code=fs.readFileSync(path.join(__dirname,'../web/chat.js'),'utf8');
class El{
 constructor(){this.hidden=false;this.disabled=false;this.value='';this.open=false;this.children=[];this.dataset={};this.style={};this.listeners={};this.classList={toggle(){},contains(){return false;}};}
 setAttribute(k,v){this[k]=v;} addEventListener(k,fn){(this.listeners[k]??=[]).push(fn);} append(...els){this.children.push(...els);} replaceChildren(){this.children=[];} focus(){} showModal(){this.open=true;} show(){this.open=true;} close(){this.open=false;for(const fn of this.listeners.close||[])fn();} click(){this.onclick?.();}
}
const flush=()=>new Promise(r=>setImmediate(r));
async function setup(data,user='owner-one',guest=false){
 const map=new Map(),get=id=>{if(!map.has(id))map.set(id,new El());return map.get(id);};
 get('workspacePanel').hidden=true;
 const localStorage={getItem:k=>data.get(k),setItem:(k,v)=>data.set(k,v)},requests=[];
 let account=user,listener,delayNext=false,resolveReply;
 const sb={auth:{getSession:async()=>({data:{session:{user:{id:account},access_token:'fixture'}}}),onAuthStateChange:fn=>listener=fn}};
 const win={EchoChatHistory:history,addEventListener(){},confirm:()=>true,matchMedia:()=>({matches:true}),supabase:{createClient:()=>sb},SQUARE_CONFIG:{url:'fake',key:'fake'}};
 const document={hidden:false,body:{classList:{contains:()=>true}},documentElement:{dataset:{}},getElementById:get,createElement:()=>new El(),querySelectorAll:()=>[],addEventListener(){},head:{append:s=>s.onload()}};
 const fetch=async(url,options)=>{requests.push({...JSON.parse(options.body),endpoint:url});if(delayNext){delayNext=false;await new Promise(r=>resolveReply=r);}return {headers:{get:()=> 'application/json'},json:async()=>({ok:true,text:'A genuine reply',remaining:3})};};
 vm.runInNewContext(code,{window:win,document,location:{protocol:'https:',search:'?echo=boy'},URLSearchParams,localStorage,sessionStorage:{getItem:()=>guest?'1':null},crypto:{randomUUID},AbortController,fetch,setTimeout:fn=>fn()});
 win.EchoChatWorkspace.attachHistory(get('history'),get('newchat'),get('note'));win.EchoChatWorkspace.open();await flush();await flush();
 async function send(text){get('chatInput').value=text;get('chatForm').onsubmit({preventDefault(){}});await flush();await flush();}
 return {get,requests,send,win,delayNext(){delayNext=true;},finishReply(){resolveReply();},changeUser(id){account=id;listener('SIGNED_IN',{user:{id}});}};
}
test('signed-in web chat restores previous turns, sends context, and lets user start another conversation',async()=>{
 const data=new Map(),a=await setup(data);
 await a.send('My name is Ritam');
 assert.equal(a.get('history').children.length,1);
 assert.equal(a.requests[0].history.length,0);
 a.get('echoChat').close();
 const b=await setup(data);
 assert.equal(b.get('history').children.length,1);
 await b.send('What is my name?');
 assert.equal(b.requests[0].history[0].prompt,'My name is Ritam');
 b.win.EchoChatWorkspace.newConversation();await b.send('A different chat');
 assert.equal(b.requests[1].history.length,0);assert.equal(b.get('history').children.length,2);
 b.changeUser('other');await flush();assert.equal(b.get('history').children.length,0);
});
test('text attachment is only sent on submit and persisted with the completed chat',async()=>{
 const data=new Map(),a=await setup(data);
 a.get('chatFileInput').files=[{name:'notes.txt',size:21,text:async()=> 'A file detail'}];
 await a.get('chatFileInput').onchange();
 assert.equal(a.requests.length,0);
 await a.send('Read these notes');
 assert.equal(a.requests[0].attachment.text,'A file detail');
 const saved=history.load({getItem:k=>data.get(k)},history.key('owner-one','boy'));
 assert.equal(saved[0].turns[0].attachment.name,'notes.txt');
 a.get('chatClear').onclick();assert.equal(a.get('history').children.length,0);
});


test('guest uses the restricted endpoint, cannot attach, and does not save chat',async()=>{
 const data=new Map(),a=await setup(data,'owner-one',true);
 assert.equal(a.get('chatInput').disabled,false);
 assert.equal(a.get('chatInput').maxLength,800);
 assert.equal(a.get('chatFileButton').disabled,true);
 await a.send('Hello as guest');
 assert.equal(a.requests[0].endpoint,'/api/guest-chat');assert.equal(data.size,0);
 assert.match(a.get('chatStatus').textContent,/3 messages remaining/);
 await a.send('Follow-up');assert.equal(a.requests[1].history[0].prompt,'Hello as guest');assert.equal(data.size,0);
 a.get('echoChat').close();a.win.EchoChatWorkspace.open();await a.send('Fresh guest chat');
 assert.equal(a.requests[2].history.length,0);
});

test('incognito is a separate signed-in in-memory conversation, hides saved history and keeps account endpoint',async()=>{
 const data=new Map(),a=await setup(data);
 await a.send('Saved conversation');
 const before=JSON.stringify([...data]);
 assert.equal(a.win.EchoChatWorkspace.setIncognito(true),true);
 assert.equal(a.get('history').children.length,0);
 assert.equal(a.get('chatFileButton').disabled,true);
 assert.match(a.get('note').textContent,/Incognito/);
 await a.send('Temporary prompt');
 assert.equal(a.requests[1].endpoint,'/api/chat');
 assert.equal(a.requests[1].history.length,0);
 await a.send('Temporary follow-up');
 assert.equal(a.requests[2].history[0].prompt,'Temporary prompt');
 assert.equal(JSON.stringify([...data]),before);
 a.get('echoChat').close();a.win.EchoChatWorkspace.open();
 await a.send('No previous incognito context');
 assert.equal(a.requests[3].history.length,0);
 assert.equal(JSON.stringify([...data]),before);
 assert.equal(a.win.EchoChatWorkspace.setIncognito(false),false);
 assert.equal(a.get('history').children.length,1);
 await a.send('Back to regular chat');
 assert.equal(a.requests[4].history[0].prompt,'Saved conversation');
 assert.ok(!JSON.stringify([...data]).includes('Temporary prompt'));
});
test('guest incognito preserves the restricted endpoint, prompt limit, and no persistence',async()=>{
 const data=new Map(),a=await setup(data,'owner-one',true);
 a.win.EchoChatWorkspace.setIncognito(true);await a.send('Guest still limited');
 assert.equal(a.requests[0].endpoint,'/api/guest-chat');
 assert.equal(a.get('chatInput').maxLength,800);
 assert.match(a.get('chatStatus').textContent,/3 messages remaining/);
 assert.equal(data.size,0);
});

test('late signed-in provider response cannot save after switching into incognito',async()=>{
 const data=new Map(),a=await setup(data);
 a.delayNext();await a.send('Pending regular prompt');
 assert.equal(a.requests.length,1);
 a.win.EchoChatWorkspace.setIncognito(true);
 a.finishReply();await flush();await flush();
 assert.equal(data.size,0);
 await a.send('Fresh temporary prompt');
 assert.equal(a.requests[1].history.length,0);
 assert.equal(data.size,0);
});
