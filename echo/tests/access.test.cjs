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
