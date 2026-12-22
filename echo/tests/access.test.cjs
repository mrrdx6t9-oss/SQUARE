const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs'),vm=require('node:vm'),path=require('node:path');
const source=fs.readFileSync(path.resolve(__dirname,'../web/access.js'),'utf8');
const flow=source.slice(source.indexOf('async function request('),source.indexOf('for(const b of buttons)'));
function setup(navigator){
  const ctx={navigator,latitude:null,applyTheme(){},driveClientId:''};
  vm.runInNewContext(flow,ctx);
  return ctx;
}
test('web permission panel is excluded from native and companion sessions',()=>{
  for(const [protocol,standalone] of [['square:',false],['https:',true]]){
    vm.runInNewContext(source,{location:{protocol},standalone});
  }
});
test('camera and mic checks request only one input and stop all returned tracks',async()=>{
  const calls=[];let stops=0;
  const ctx=setup({mediaDevices:{async getUserMedia(options){
    calls.push({...options});return {getTracks:()=>[{stop(){stops++;}},{stop(){stops++;}}]};
  }}});
  await ctx.request('camera',()=>false);
  await ctx.request('microphone',()=>true);
  assert.deepEqual(calls,[{video:true,audio:false},{video:false,audio:true}]);
  assert.equal(stops,4);
});
test('location retains just hemisphere and ignores closed panel callbacks',async()=>{
  const ctx=setup({geolocation:{getCurrentPosition(cb){cb({coords:{latitude:-24.32}});}}});
  await ctx.request('location',()=>false);assert.equal(ctx.latitude,null);
  await ctx.request('location',()=>true);assert.equal(ctx.latitude,-1);
});
test('Drive is unavailable without a public OAuth client',async()=>{
  await assert.rejects(setup({}).request('drive',()=>true),/drive/);
});

test('configured Drive requests app-data consent only and keeps no token',async()=>{
  const ctx=setup({});
  ctx.driveClientId=source.match(/const driveClientId="([^"]+)"/)[1];
  assert.match(ctx.driveClientId,/^\d+-[a-z0-9]+\.apps\.googleusercontent\.com$/);
  const requested=[];
  let config, response={access_token:'discarded-fixture'};
  let granted=true;
  ctx.window={google:{accounts:{oauth2:{
    initTokenClient(options){
      config=options;
      return {requestAccessToken(){requested.push(options.scope);options.callback(response);}};
    },
    hasGrantedAllScopes(r,scope){assert.equal(r,response);assert.equal(scope,'https://www.googleapis.com/auth/drive.appdata');return granted;}
  }}}};
  assert.deepEqual(requested,[]);
  assert.equal(await ctx.request('drive',()=>true),'Permission checked');
  assert.equal(config.client_id,ctx.driveClientId);
  assert.equal(config.include_granted_scopes,false);
  assert.deepEqual(requested,['https://www.googleapis.com/auth/drive.appdata']);
  granted=false;
  await assert.rejects(ctx.request('drive',()=>true),/denied/);
  response={error:'access_denied'};
  await assert.rejects(ctx.request('drive',()=>true),/denied/);
  response={};
  await assert.rejects(ctx.request('drive',()=>true),/denied/);
  assert.equal(Object.hasOwn(ctx,'token'),false);
});

test('Drive popup close and missing SDK remain recoverable',async()=>{
  const ctx=setup({});
  ctx.driveClientId='fixture';
  ctx.window={};
  await assert.rejects(ctx.request('drive',()=>true),/unavailable/);
  ctx.window.google={accounts:{oauth2:{initTokenClient(options){
    return {requestAccessToken(){options.error_callback({type:'popup_closed'});}};
  }}}};
  await assert.rejects(ctx.request('drive',()=>true),/denied/);
});

test('landing permission dialog advances only on Continue; dismissal cancels and clears hemisphere',()=>{
 const controls=new Map(),get=id=>{if(!controls.has(id))controls.set(id,{textContent:'',focus(){},firstChild:{textContent:''}});return controls.get(id);};
 const gate={open:false,setAttribute(){},querySelector(s){return s==='canvas'?null:get(s);},querySelectorAll(){return [];},showModal(){this.open=true;},close(){this.open=false;this.onclose?.();}};
 const storage=new Map([['square-launch-hemisphere','-1']]);
 const window={};window.top=window;
 const document={getElementById:id=>id==='landingHome'?{}:get(id),createElement:tag=>tag==='dialog'?gate:{},head:{append(){}},body:{append(){}}};
 vm.runInNewContext(source,{location:{protocol:'https:',search:''},document,window,sessionStorage:{removeItem:k=>storage.delete(k)},cancelAnimationFrame(){},URLSearchParams});
 let advanced=0;window.EchoAccess.open(()=>advanced++);
 assert.equal(gate.open,true);gate.close();
 assert.equal(advanced,0);assert.equal(storage.has('square-launch-hemisphere'),false);
 window.EchoAccess.open(()=>advanced++);get('#accessDone').onclick();
 assert.equal(advanced,1);assert.equal(gate.open,false);
});
