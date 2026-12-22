const {test}=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),vm=require('node:vm');
const source=fs.readFileSync(path.join(__dirname,'../web/account.js'),'utf8');
const html=fs.readFileSync(path.join(__dirname,'../web/index.html'),'utf8');
test('landing contains a loader, compact account action and direct chat action',()=>{
 assert.match(html,/id="introLoader"/);
 assert.match(html,/<header id="siteHeader">.*id="accountOpen"/);
 assert.match(html,/id="guestMode">Chat with Echo/);
 assert.match(html,/<dialog id="account"/);
});
test('anonymous landing action sets guest session and navigates through permission flow',async()=>{
 const map=new Map(),get=id=>{if(!map.has(id))map.set(id,{hidden:false,focus(){},showModal(){},close(){}});return map.get(id);};
 const session=new Map(),local=new Map(),links=[{},{}];let assigned;
 const context={document:{getElementById:get,querySelectorAll:()=>links},window:{},location:{protocol:'https:',href:'https://example.test/index.html',assign:v=>assigned=v},sessionStorage:{getItem:k=>session.get(k),setItem:(k,v)=>session.set(k,v),removeItem:k=>session.delete(k)},localStorage:{getItem:k=>local.get(k),setItem:(k,v)=>local.set(k,v)},URL};
 vm.runInNewContext(source,context);
 await get('guestMode').onclick();
 assert.equal(session.get('square-guest'),'1');assert.equal(assigned,'https://example.test/echo.html?echo=boy&access=1');
});
