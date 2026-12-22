const {test}=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),vm=require('node:vm');
const source=fs.readFileSync(path.join(__dirname,'../web/account.js'),'utf8');
const html=fs.readFileSync(path.join(__dirname,'../web/index.html'),'utf8');
test('landing contains loading, home, sign up, bottom-right themes and separate onboarding dialogs',()=>{
 assert.match(html,/id="introLoader"/);
 assert.match(html,/<header id="siteHeader">.*id="accountOpen"/);
 assert.match(html,/id="guestMode">Continue to chat/);
 assert.match(html,/id="landingThemes"/);
 assert.match(html,/<dialog id="account"/);assert.match(html,/<dialog id="avatarDialog"/);
 assert.ok(html.indexOf('id="continueGuest"')<html.indexOf('id="avatarDialog"'));
 assert.match(html,/src="access.js"/);
});
function fixture(sessionUser=null){
 const map=new Map(),get=id=>{if(!map.has(id))map.set(id,{hidden:false,open:false,focus(){},showModal(){this.open=true;},close(){this.open=false;},addEventListener(){}});return map.get(id);};
 const session=new Map(),local=new Map(),links=[{},{}],saves=[];let assigned,finishPermissions,requested=0;
 const user=sessionUser&&{id:'owner',email:'fixture@example.test'};
 const sb={auth:{getSession:async()=>({data:{session:user?{user}:null}}),onAuthStateChange(){}},from:()=>({select(){return this;},eq(){return this;},maybeSingle:async()=>({data:{companion:'girl'}}),upsert:async r=>{saves.push(r);return {error:null};}})};
 const window={EchoAccess:{open(fn){requested++;finishPermissions=fn;}}};
 if(user){window.supabase={createClient:()=>sb};window.SQUARE_CONFIG={url:'fixture',key:'fixture'};}
 const context={document:{getElementById:get,querySelectorAll:()=>links},window,location:{protocol:'https:',href:'https://example.test/index.html',assign:v=>assigned=v},sessionStorage:{getItem:k=>session.get(k),setItem:(k,v)=>session.set(k,v),removeItem:k=>session.delete(k)},localStorage:{getItem:k=>local.get(k),setItem:(k,v)=>local.set(k,v)},URL,setTimeout};
 vm.runInNewContext(source,context);
 return {get,session,local,links,saves,assigned:()=>assigned,requested:()=>requested,finish:()=>finishPermissions()};
}
const flush=()=>new Promise(r=>setImmediate(r));
test('guest explicitly selects guest, completes permissions, chooses avatar, then enters workspace',async()=>{
 const a=fixture();
 await a.get('guestMode').onclick();assert.equal(a.get('account').open,true);
 assert.equal(a.get('avatarDialog').open,false);assert.equal(a.assigned(),undefined);
 a.get('continueGuest').onclick();
 assert.equal(a.get('account').open,false);assert.equal(a.requested(),1);
 assert.equal(a.get('avatarDialog').open,false);assert.equal(a.session.has('square-guest'),false);
 // Permission completion, not merely opening, advances the flow.
 a.finish();assert.equal(a.get('avatarDialog').open,true);
 a.links[1].onclick({preventDefault(){}});await flush();
 assert.equal(a.session.get('square-guest'),'1');
 assert.equal(a.assigned(),'https://example.test/echo.html?echo=girl&launch=1');
});
test('signed-in account takes the same permission-first flow, saves only selected avatar',async()=>{
 const a=fixture(true);
 await a.get('guestMode').onclick();
 assert.equal(a.get('continueAccount').hidden,false);assert.equal(a.get('continueGuest').hidden,true);
 a.get('continueAccount').onclick();assert.equal(a.requested(),1);assert.equal(a.saves.length,0);
 a.finish();a.links[0].onclick({preventDefault(){}});await flush();
 assert.equal(a.saves[0].companion,'boy');assert.equal(a.session.has('square-guest'),false);
 assert.equal(a.assigned(),'https://example.test/echo.html?echo=boy&launch=1');
});
test('header sign-up is independent and does not skip onboarding',async()=>{
 const a=fixture();a.get('accountOpen').onclick();
 assert.equal(a.get('launchOptions').hidden,true);
 a.get('continueGuest').onclick();assert.equal(a.requested(),0);assert.equal(a.assigned(),undefined);
 a.get('accountClose').onclick();
 await a.get('guestMode').onclick();a.get('continueGuest').onclick();
 a.finish();a.get('avatarClose').onclick();a.links[0].onclick({preventDefault(){}});
 await flush();assert.equal(a.assigned(),undefined);
});
