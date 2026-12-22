const {test}=require('node:test'),assert=require('node:assert/strict'),vm=require('node:vm'),fs=require('node:fs'),path=require('node:path');
const code=fs.readFileSync(path.join(__dirname,'../web/workspace.js'),'utf8'),moods=require('../web/mood-state.js'),modes=require('../web/mode-state.js');
const flush=()=>new Promise(r=>setImmediate(r));
function setup(protocol='square:'){
 const elements=new Map(),requests=[],ends=[],writes=[],buttons=['/summary','/terms','/quiz'].map(preset=>({dataset:{pdfPreset:preset}}));
 let opens=0,notify,resolveAsk,resolveOpen,delayed=false,opening=false,denied=false;
 const get=id=>{
   if(!elements.has(id))elements.set(id,{hidden:false,disabled:false,value:'',textContent:'',options:[],children:[],listeners:{},classList:{toggle(){}},setAttribute(){},focus(){},
     addEventListener(e,fn){this.listeners[e]=fn;},replaceChildren(...nodes){this.options=nodes;this.children=nodes;},append(node){this.children.push(node);}});
   return elements.get(id);
 };
 get('workspacePanel').hidden=true;get('workspaceTool').value='time';
 const pdf={status:async()=>({available:true}),open:async()=>{opens++;return opening?new Promise(r=>resolveOpen=r):denied?{ok:false,text:'Declined'}:{ok:true,id:'pdf-'+opens,name:'lecture.pdf',size:42};},
   ask:(id,request)=>{requests.push({id,request});return delayed?new Promise(r=>resolveAsk=r):Promise.resolve({ok:true,text:'answer '+request.text});},end:async id=>{ends.push(id);return true;},onReset:fn=>notify=fn};
 const document={hidden:false,getElementById:get,querySelectorAll:()=>buttons,createElement:()=>({textContent:''}),documentElement:{dataset:{chatWorld:'Chill'}},addEventListener(){}};
 const moodState=moods.createState('sleepy'),modeState=modes.createState('opponent');
 const window={squareWorkspace:{status:async()=>({available:true}),cancel:async()=>true},squarePDF:pdf,EchoMoods:moods,EchoMoodState:moodState,EchoModes:modes,EchoModeState:modeState,addEventListener(){}};
 vm.runInNewContext(code,{window,document,location:{protocol,search:''},URLSearchParams,Option:class{constructor(label,value){this.value=value;}},sessionStorage:{setItem:(...v)=>writes.push(v)}});
 async function openTool(){get('workspaceToggle').onclick();await flush();get('workspaceTool').value='pdf';get('workspaceTool').onchange();}
 return {get,requests,ends,buttons,writes,openTool,window,moodState,modeState,opens:()=>opens,delay:()=>delayed=true,delayedOpen:()=>opening=true,deny:()=>denied=true,resolve:r=>resolveAsk(r),resolveOpen:r=>resolveOpen(r),notify:r=>notify(r)};
}
test('PDF UI consent, original study shortcuts, selected mood and separate transcript',async()=>{
 const h=setup();await h.openTool();assert.ok(h.get('workspaceTool').options.some(o=>o.value==='pdf'));
 assert.equal(h.get('workspaceRun').disabled,true);assert.equal(h.buttons[0].disabled,true);
 await h.get('pdfChoose').onclick();assert.equal(h.opens(),1);assert.equal(h.requests.length,0);assert.match(h.get('pdfDocument').textContent,/lecture.pdf/);
 await h.buttons[2].onclick();assert.equal(h.requests[0].request.text,'/quiz');assert.equal(h.requests[0].request.mode,'teacher');assert.equal(h.requests[0].request.mood,'sleepy');
 h.moodState.manual('hyper');h.get('workspaceInput').value='my answer';await h.get('workspaceForm').onsubmit({preventDefault(){}});
 assert.equal(h.requests[1].request.mood,'hyper');assert.equal(h.requests[1].id,h.requests[0].id);assert.equal(h.modeState.get(),'opponent');
 assert.ok(h.get('pdfLog').children.some(n=>n.textContent==='answer my answer'));assert.equal(h.writes.length,0);
 h.window.closePDFTeacher();assert.deepEqual(h.ends,['pdf-1']);assert.equal(h.get('pdfLog').children.length,0);assert.equal(h.get('workspaceRun').disabled,true);
});
test('declined consent, late selection and stale replies are safely ignored',async()=>{
 const denied=setup();await denied.openTool();denied.deny();await denied.get('pdfChoose').onclick();assert.equal(denied.get('workspaceRun').disabled,true);
 const h=setup();await h.openTool();h.delayedOpen();const selecting=h.get('pdfChoose').onclick();
 h.get('workspaceTool').value='time';h.get('workspaceTool').onchange();h.resolveOpen({ok:true,id:'orphan',name:'private.pdf',size:12});await selecting;
 assert.deepEqual(h.ends,[null,'orphan']);assert.equal(h.get('pdfLog').children.length,0);
 const late=setup();await late.openTool();await late.get('pdfChoose').onclick();late.delay();
 const pending=late.buttons[0].onclick();late.get('pdfEnd').onclick();late.resolve({ok:true,text:'PRIVATE_LATE'});await pending;
 assert.equal(late.get('pdfLog').children.length,0);assert.equal(late.get('workspaceInput').hidden,true);
});
test('public web never exposes PDF picker or sends questions',async()=>{
 const h=setup('https:');await h.openTool();assert.equal(h.get('pdfTeacherControls').hidden,true);
 assert.equal(h.get('pdfChoose').onclick,undefined);await h.get('workspaceForm').onsubmit({preventDefault(){}});assert.equal(h.requests.length,0);
});
