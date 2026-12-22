// Offline interaction tests for the inline Float implementation.
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const source=fs.readFileSync(require('node:path').join(__dirname,'../avatar/index.html'),'utf8').split('<script>')[1].split('</script>')[0];
new vm.Script(source);
const storage=new Map();
const local={getItem:k=>storage.get(k),setItem:(k,v)=>storage.set(k,v),removeItem:k=>storage.delete(k)};
function frame(localStorage=local){
  const nodes={};
  const $=id=>nodes[id]??={style:{},classList:{toggle(){}},setAttribute(k,v){this[k]=v},
    setPointerCapture(){},hasPointerCapture(){return true},releasePointerCapture(){}};
  const document={addEventListener(){}};
  const context=vm.createContext({$,document,window:document,standalone:true,localStorage,
    idle:true,W:360,H:740,draw(){},min:Math.min,max:Math.max,clamp:n=>Math.min(1,Math.max(0,n)),
    f:0,names:['one','two'],choose(i){context.f=i}});
  vm.runInContext(source.slice(source.indexOf('const hitEcho='),source.indexOf('function setIdle('))+
    source.slice(source.indexOf('hitEcho.onclick='),source.indexOf('modes.onchange='))+
    'layoutFloat();',context);
  return {hit:$('#hit'),pin:$('#pinEcho'),dock:$('#dockEcho'),context,
    point:()=>JSON.parse(vm.runInContext('JSON.stringify(anchor)',context))};
}
const {hit,pin,dock,context,point}=frame();
const event=(x,y)=>({pointerId:1,button:0,isPrimary:true,clientX:x,clientY:y});
hit.onpointerdown(event(90,10));hit.onpointerup(event(92,10));hit.onclick({detail:1});
assert.equal(context.f,1);assert.deepEqual(point(),{x:.5,y:.5});
hit.onpointerdown(event(100,100));hit.onpointermove(event(300,200));
hit.onpointercancel(event(300,200));assert.deepEqual(point(),{x:.5,y:.5});
hit.onpointerdown(event(100,100));hit.onpointerup(event(161,200));hit.onclick({detail:1});
assert.equal(context.f,1);assert.equal(point().x,1);assert(point().y>.5 && point().y<1);
const saved=point();pin.onclick();assert(dock.disabled);
hit.onpointerdown(event(90,10));hit.onpointerup(event(0,0));assert.deepEqual(point(),saved);
assert.deepEqual(frame().point(),saved);
for(const [w,h] of [[240,240],[360,740],[640,360],[990,660],[1920,1080]]){
  context.W=w;context.H=h;context.layoutFloat();
  const b=context.floatBounds(w,h);
  for(const x of [0,.5,1])for(const y of [0,.5,1]){
    const center=context.floatPoint(b,{x,y});
    assert(center.x>=b.size/2 && center.x+b.size/2<=w);
    assert(center.y>=b.size/2+60 && center.y+b.size/2<=h);
  }
}
pin.onclick();assert.equal(storage.size,0);
for(const [edge,axis,n] of [['left','x',0],['bottom','y',1],['right','x',1],['top','y',0],['center','x',.5]]){
  dock.value=edge;dock.onchange();assert.equal(point()[axis],n);
}
hit.onkeydown({key:'ArrowDown',shiftKey:true,preventDefault(){},stopPropagation(){}});
assert.equal(point().y,1);
const unavailable=frame({});unavailable.pin.onclick();assert(unavailable.dock.disabled);
console.log('Float movement, tap, cancellation, edges, pin, storage fallback and five viewport sizes passed');
