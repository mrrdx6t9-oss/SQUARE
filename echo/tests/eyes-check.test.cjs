const {test}=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path');
const core=import('../web/eyes-check-core.mjs');
const square=(x,y,w,h)=>Array.from({length:8},(_,i)=>({x:x+(i%2)*w,y:y+(Math.floor(i/2)%2)*h}));
test('normalized local face boxes are bounded, clipped, sorted and capped',async()=>{
  const {faceBoxes,MAX_FACES}=await core;assert.equal(MAX_FACES,4);
  assert.deepEqual(faceBoxes(null),[]);assert.deepEqual(faceBoxes({faceLandmarks:[]}),[]);
  const boxes=faceBoxes({faceLandmarks:[square(.1,.1,.15,.12),square(-.1,.2,.6,.5),square(1.2,1.3,.2,.2),square(.9,.85,.4,.4),square(0,0,1,1)]});
  assert.equal(boxes.length,3);assert.equal(boxes[0].x,0);assert.equal(boxes[0].w,.5);
  assert.ok(boxes.every(b=>b.x>=0&&b.y>=0&&b.x+b.w<=1&&b.y+b.h<=1));
  assert.deepEqual(faceBoxes({faceLandmarks:[[{x:0,y:0}],square(.2,.2,0,.25),[...square(.1,.1,.2,.2).slice(0,7),{x:NaN,y:.3}]]}),[]);
  assert.equal(faceBoxes({faceLandmarks:[...Array(7)].map(()=>square(.1,.1,.2,.2))}).length,4);
});
const deferred=()=>{let resolve;const promise=new Promise(r=>resolve=r);return {resolve,promise};};
async function fixture(overrides={}){
  const {createCapture}=await core;
  let closed=0,stopped=0,clears=0,scheduled=null,now=0,ended;
  const frames=[],statuses=[],video={srcObject:null,readyState:2,videoWidth:640,videoHeight:480,currentTime:1,play:async()=>{},pause(){}};
  const model={detectForVideo:()=>({faceLandmarks:[square(.25,.25,.5,.5)]}),close:()=>closed++};
  const stream={getTracks:()=>[{stop:()=>stopped++,addEventListener:(event,fn)=>{if(event==='ended')ended=fn;}}]};
  const capture=createCapture({loadModel:async()=>model,getStream:async()=>stream,video,onFrame:(_,boxes)=>frames.push(boxes),onStatus:s=>statuses.push(s),onClear:()=>clears++,now:()=>++now,schedule:fn=>{scheduled=fn;return 1;},cancel:()=>{scheduled=null;},...overrides});
  return {capture,model,stream,frames,statuses,video,stats:()=>({closed,stopped,clears}),tick:()=>scheduled?.(),disconnect:()=>ended?.()};
}
test('live face-only capture produces boxes, ignores duplicate frames and closes all resources on stop',async()=>{
  const f=await fixture();assert.equal(await f.capture.start(),true);assert.equal(f.frames.length,1);
  f.tick();assert.equal(f.frames.length,1);f.video.currentTime=2;f.tick();assert.equal(f.frames.length,2);
  f.capture.stop();f.capture.stop();f.tick();assert.equal(f.frames.length,2);assert.deepEqual(f.stats(),{closed:1,stopped:1,clears:1});assert.equal(f.video.srcObject,null);
  assert.equal(await f.capture.start(),false);
});
test('late model or camera acquisition after cancellation is released without rendering',async()=>{
  const pendingModel=deferred();const f=await fixture({loadModel:()=>pendingModel.promise});const modelStart=f.capture.start();f.capture.stop();pendingModel.resolve(f.model);
  assert.equal(await modelStart,false);assert.deepEqual(f.stats(),{closed:1,stopped:0,clears:1});assert.equal(f.frames.length,0);
  const pendingStream=deferred();const g=await fixture({getStream:()=>pendingStream.promise});const cameraStart=g.capture.start();await Promise.resolve();g.capture.stop();pendingStream.resolve(g.stream);
  assert.equal(await cameraStart,false);assert.deepEqual(g.stats(),{closed:1,stopped:1,clears:1});assert.equal(g.frames.length,0);
});
test('denial, camera disconnection and inference errors stop safely without exposing raw errors',async()=>{
  const f=await fixture({getStream:async()=>{throw Object.assign(Error('PRIVATE CAM ERROR'),{name:'NotAllowedError'});}});
  assert.equal(await f.capture.start(),false);assert.match(f.statuses.at(-1),/permission denied/);assert.equal(f.stats().closed,1);
  const g=await fixture();await g.capture.start();g.disconnect();assert.equal(g.stats().stopped,1);assert.match(g.statuses.at(-1),/disconnected/);
  const h=await fixture();await h.capture.start();h.model.detectForVideo=()=>{throw Error('PRIVATE MODEL ERROR');};h.video.currentTime=2;h.tick();
  assert.equal(h.stats().stopped,1);assert.match(h.statuses.at(-1),/unavailable/);assert.doesNotMatch(h.statuses.at(-1),/PRIVATE/);
});
test('diagnostic stays native-only and never requests microphone or expression output',()=>{
  const read=p=>fs.readFileSync(path.join(__dirname,'..',p),'utf8');
  const html=read('web/echo.html'),page=read('web/eyes-check.html'),renderer=read('web/eyes-check.mjs'),builder=read('scripts/build-web.cjs');
  assert.match(html,/id="faceCheck"[^>]*hidden/);assert.match(html,/faceCheckButton.hidden=!nativeEyes\?\.check/);
  assert.match(renderer,/audio:false/);assert.match(renderer,/outputFaceBlendshapes:false/);assert.match(page,/connect-src 'self'/);
  assert.doesNotMatch(renderer,/fetch\(|localStorage|sessionStorage|squareBrain|squareDesktop/);
  assert.doesNotMatch(builder,/eyes-check/);
});
