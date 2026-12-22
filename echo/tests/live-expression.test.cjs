const {test}=require('node:test');
const assert=require('node:assert/strict');
const {EventEmitter}=require('node:events');
const {createLive}=require('../desktop/live-expression.cjs');
function fixture(){
  const events=[],timers=new Set();
  let visible=true,child;
  const live=createLive({
    launch:(exe,args,options)=>{
      assert.equal(options.shell,false);
      assert.match(args.filter(a=>a!=="--smooth").at(-1),/live_expression\.py$/);
      child=Object.assign(new EventEmitter(),{
        stdin:Object.assign(new EventEmitter(),{write:x=>events.push(x),end:()=>events.push('end')}),
        stdout:new EventEmitter(),kill:()=>events.push('kill')
      });
      return child;
    },
    schedule:fn=>{timers.add(fn);return fn;},clear:fn=>timers.delete(fn)
  });
  return {events,live,run:(smooth=false)=>live.start(__dirname,()=>visible,x=>events.push(x),()=>events.push("released"),smooth),
    child:()=>child,hide:()=>{visible=false;},timeout:()=>[...timers][0]()};
}
test('one consent per worker, preflight handshake, stale output and close barrier',()=>{
  const f=fixture();assert.ok(f.run());const old=f.child();
  assert.equal(f.run(),false);old.stdout.emit('data','rea');assert.deepEqual(f.events,[]);
  old.stdout.emit('data','dy\r\nno-face\nunsure\nneutral\n');
  assert.deepEqual(f.events,['opening','G','no-face','unsure','neutral']);
  f.live.stop();assert.equal(f.run(),false);old.emit('close');assert.ok(f.run());
  old.stdout.emit('data','angry\n');f.hide();f.child().stdout.emit('data','ready\n');
  assert.deepEqual(f.events.slice(5),['end','released','end']);
});
test('no raw errors, non-label output, duplicate grants or oversized frames',()=>{
  for(const value of ['happy\n','ready\nready\n','private-data\n','x'.repeat(17),'x'.repeat(129)]){
    const f=fixture();f.run();f.child().stdout.emit('data',value);
    assert.deepEqual(f.events.slice(-2),['end','unavailable']);
    assert.ok(!f.events.includes(value.trim()));
  }
});
test('startup and stalled camera deadlines terminate hung workers',()=>{
  for(const ready of [true,false]){
    const f=fixture();f.run();if(ready)f.child().stdout.emit('data','ready\n');
    f.timeout();f.timeout();assert.deepEqual(f.events.slice(-3),['end','unavailable','kill']);
    f.child().emit('close');assert.equal(f.live.busy(),false);
  }
});
test('adaptation accepts only status and grouped moods, rejecting expression labels',()=>{
  const f=fixture();f.run(true);
  f.child().stdout.emit('data','ready\nsampling\ncaring\nsad\n');
  assert.deepEqual(f.events,['opening','G','sampling','caring','end','unavailable']);
});
