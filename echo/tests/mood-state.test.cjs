const {test}=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path');
const moods=require('../web/mood-state.js'),ui=require('../web/mood-ui.js');
test('clock follows the original Python time boundaries and never overrides manual mode',()=>{
 const samples={0:'sleepy',4:'sleepy',5:'chill',11:'chill',12:'hyper',16:'hyper',17:'playful',21:'playful',22:'sleepy',23:'sleepy'};
 const at=h=>new Date(2026,11,22,h,0);
 for(const [h,m] of Object.entries(samples))assert.equal(moods.forTime(at(+h)),m);
 const state=moods.createState('caring');state.tick(at(12));assert.equal(state.get(),'caring');
 state.setSource('clock',at(5));assert.equal(state.get(),'chill');
 state.tick(at(17));assert.equal(state.get(),'playful');
 state.manual('hyper');state.tick(at(22));assert.equal(state.get(),'hyper');
 assert.equal(state.snapshot().source,'manual');assert.equal(state.manual('teacher'),false);
});
test('Eyes accepts fresh correlated cues only while selected and never changes mood for an absent face',()=>{
 const s=moods.createState('sleepy');
 s.eyes({phase:'start',id:'old'});s.setSource('eyes');
 assert.equal(s.eyes({phase:'end',id:'old',mood:'caring'}),false);
 s.eyes({phase:'start',id:'new'});assert.equal(s.eyes({phase:'end',id:'stale',mood:'playful'}),false);
 s.eyes({phase:'end',id:'new',mood:null});assert.equal(s.get(),'sleepy');
 s.eyes({phase:'start',id:'fresh'});s.eyes({phase:'end',id:'fresh',mood:'caring'});assert.equal(s.get(),'caring');
 s.eyes({phase:'start',id:'manual-wins',requested:true});s.manual('hyper');
 assert.equal(s.eyes({phase:'end',id:'manual-wins',mood:'playful'}),false);assert.equal(s.get(),'hyper');
 s.setSource('eyes');s.eyes({phase:'start',id:'invalid'});s.eyes({phase:'end',id:'invalid',mood:'sleepy'});
 assert.equal(s.get(),'hyper');assert.match(s.snapshot().note,/Mood unchanged/);
});
test('UI requires explicit sampling, cancels only its own session, and hides camera access in web',async()=>{
 const mood={},source={},hint={},sample={},state=moods.createState('chill');
 const events=[],cancelled=[];let notify;
 const native={onState:fn=>notify=fn,sample:async()=>{events.push('sample');notify({phase:'start',id:'owned',requested:true});return {ok:true,id:'owned'};},cancel:async id=>{cancelled.push(id);notify({phase:'end',id,mood:null,cancelled:true});}};
 const bound=ui.bind({state,mood,source,hint,sample,native});
 assert.equal(sample.hidden,true);source.value='eyes';source.onchange();assert.equal(events.length,0);
 await sample.onclick();assert.deepEqual(events,['sample']);assert.equal(sample.textContent,'Cancel Eyes');
 bound.setManual('sleepy');assert.deepEqual(cancelled,['owned']);assert.equal(mood.value,'sleepy');assert.equal(source.value,'manual');
 source.value='eyes';source.onchange();notify({phase:'start',id:'background',requested:false});assert.equal(sample.disabled,true);
 bound.setManual('chill');assert.deepEqual(cancelled,['owned']);bound.dispose();
 const webState=moods.createState(),web={mood:{},source:{},hint:{},sample:{}};
 ui.bind({state:webState,...web,native:null});web.source.value='eyes';web.source.onchange();
 assert.equal(webState.snapshot().source,'manual');assert.equal(web.sample.hidden,true);
});
test('actual markup and static builder include canonical five moods and hide native camera option by default',()=>{
 const html=fs.readFileSync(path.join(__dirname,'../web/echo.html'),'utf8');
 const options=html.match(/<select id="conversationMood"[^>]*>(.*?)<\/select>/s)[1];
 assert.deepEqual([...options.matchAll(/<option value="([^"]+)"/g)].map(x=>x[1]),moods.ids);
 assert.match(html,/<option id="eyesSource" value="eyes" hidden disabled>/);
 const builder=fs.readFileSync(path.join(__dirname,'../scripts/build-web.cjs'),'utf8');
 assert.match(builder,/mood-state\.js/);assert.match(builder,/mood-ui\.js/);
});
test('late sample acknowledgement is cancelled by its original id after leaving Eyes',async()=>{
 const state=moods.createState(),mood={},source={},hint={},sample={},cancels=[];
 let resolveStart,notify;
 ui.bind({state,mood,source,hint,sample,native:{onState:fn=>notify=fn,sample:()=>new Promise(r=>resolveStart=r),cancel:async id=>cancels.push(id)}});
 source.value='eyes';source.onchange();const running=sample.onclick();
 mood.value='hyper';mood.onchange();source.value='eyes';source.onchange();
 resolveStart({ok:true,id:'previous'});await running;
 assert.deepEqual(cancels,['previous']);assert.equal(state.get(),'hyper');
 notify({phase:'end',id:'previous',mood:'playful'});assert.equal(state.get(),'hyper');
});
test('smooth ONNX cue requires Eyes and cannot replace manual, clock or a quick sample',()=>{
 const s=moods.createState('hyper');
 assert.equal(s.adapt('chill'),false);
 s.setSource('clock');assert.equal(s.adapt('playful'),false);
 s.setSource('eyes');assert.equal(s.adapt('happy'),false);
 assert.ok(s.adapt('caring'));assert.equal(s.get(),'caring');
 s.eyes({phase:'start',id:'quick'});assert.equal(s.adapt('playful'),false);
 s.manual('sleepy');assert.equal(s.adapt('playful'),false);assert.equal(s.get(),'sleepy');
});
test('manual override cancels adaptation and invalidates an old result even after reselecting Eyes',async()=>{
 const state=moods.createState(),source={},mood={},button={};
 let resolve,stops=0;
 const sample={ownerDocument:{createElement:()=>button},after:()=>{}};
 ui.bind({state,source,mood,sample,hint:{},native:{smooth:()=>new Promise(r=>resolve=r),stopSmooth:()=>stops++,onState:()=>{}}});
 source.value='eyes';source.onchange();const pending=button.onclick();
 mood.value='hyper';mood.onchange();source.value='eyes';source.onchange();
 resolve('caring');await pending;assert.equal(stops,1);assert.equal(state.get(),'hyper');
});
