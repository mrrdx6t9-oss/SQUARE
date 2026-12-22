const {test}=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path');
const modes=require('../web/mode-state.js');
function select(){
 const handlers=new Map();
 return {value:'',addEventListener:(e,fn)=>handlers.set(e,fn),removeEventListener:e=>handlers.delete(e),change(value){this.value=value;handlers.get('change')?.();}};
}
test('scene and dialog selectors share one normalized mode without changing mood',()=>{
 const state=modes.createState('Friendly'),scene=select(),modal=select(),seen=[];
 state.bind(scene);state.bind(modal);state.subscribe((id,def)=>seen.push([id,def.expression]));
 for(const id of ['teacher','pa','opponent','friendly']){
   scene.change(id);assert.equal(modal.value,id);assert.equal(state.get(),id);
 }
 modal.change('teacher');assert.equal(scene.value,'teacher');
 modal.change('unknown');assert.equal(modal.value,'teacher');assert.equal(state.set('caring'),false);
 assert.deepEqual(seen.map(x=>x[0]),['friendly','teacher','pa','opponent','friendly','teacher']);
 assert.equal(modes.current(state,'Opponent'),'teacher');
 assert.equal(modes.current(null,'Opponent'),'opponent');
});
test('both actual markup selectors have the canonical values and script is bundled',()=>{
 const html=fs.readFileSync(path.join(__dirname,'../web/echo.html'),'utf8');
 for(const id of ['mode','conversationMode']){
   const options=html.match(new RegExp('<select id="'+id+'"[^>]*>(.*?)</select>','s'))[1];
   assert.deepEqual([...options.matchAll(/<option value="([^"]+)"/g)].map(x=>x[1]),Object.keys(modes.definitions));
 }
 assert.match(html,/<script src="mode-state.js"><\/script>/);
 assert.match(fs.readFileSync(path.join(__dirname,'../scripts/build-web.cjs'),'utf8'),/mode-state\.js/);
});
test('Workspace sends the shared selection and independent scene mood',async()=>{
 const vm=require('node:vm'),state=modes.createState('teacher'),moods=require('../web/mood-state.js'),moodState=moods.createState('hyper'),elements=new Map(),requests=[];
 const get=id=>{
   if(!elements.has(id))elements.set(id,{hidden:false,value:'',options:[],classList:{toggle(){}},
     setAttribute(){},addEventListener(){},focus(){},replaceChildren(...options){this.options=options;}});
   return elements.get(id);
 };
 get('workspacePanel').hidden=true;get('workspaceTool').value='brain';
 const native={status:async()=>({available:true}),run:async request=>{requests.push(request);return {ok:true,text:'answer'};}};
 vm.runInNewContext(fs.readFileSync(path.join(__dirname,'../web/workspace.js'),'utf8'),{
   document:{getElementById:get,documentElement:{dataset:{chatWorld:'Sleepy · Night'}}},
   location:{protocol:'square:',search:''},URLSearchParams,Option:class{constructor(label,value){this.value=value;}},
   window:{squareWorkspace:native,EchoModes:modes,EchoModeState:state,EchoMoods:moods,EchoMoodState:moodState}
 });
 get('workspaceToggle').onclick();await new Promise(resolve=>setImmediate(resolve));
 state.set('opponent');get('workspaceInput').value='challenge';
 await get('workspaceForm').onsubmit({preventDefault(){}});
 assert.equal(requests.length,1);assert.equal(requests[0].mode,'opponent');assert.equal(requests[0].mood,'hyper');
});
