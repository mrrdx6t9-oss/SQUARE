// Exercise the inline animation clock without a browser or external packages.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const script = fs.readFileSync(path.join(__dirname,'../avatar/index.html'),'utf8')
  .split('<script>')[1].split('</script>')[0];
new vm.Script(script);
const controls = {hello:{setAttribute(){}},routine:{}};
const scene = vm.createContext({
  t:0, paused:false, min:Math.min, max:Math.max, cos:Math.cos, PI:Math.PI,
  $w:id=>controls[id], document:{addEventListener(){}}, panel(){}, draw(){},
  expression:0,names:['Grin','Beaming']
});
vm.runInContext(script.slice(script.indexOf('const restPose'),script.indexOf("window.addEventListener('keydown',e=>{if(opening")),scene);
const at=hour=>new Date(2026,0,1,hour);
const state=second=>scene.poseAt(second).state;
scene.syncRoutine(at(21),true);
assert.equal(state(0),'greet');
assert.equal(state(2),'idle');
scene.t=2;
scene.syncRoutine(at(22));
assert.equal(state(3),'yawn');
assert.equal(state(4.4),'settle');
assert.equal(state(6),'asleep');
scene.t=6;
scene.syncRoutine(at(4));
assert.equal(state(6),'asleep');
scene.syncRoutine(at(5));
assert.equal(state(6),'wake');
assert.equal(state(8.25),'stretch');
assert.equal(state(10),'greet');
assert.equal(state(12),'idle');
scene.t=8.25;
const reached=scene.poseAt(scene.t).reach;
controls.routine.onclick();
assert.equal(scene.poseAt(scene.t).reach,reached);
scene.t+=1;
controls.hello.onclick();
assert.equal(state(scene.t),'wake');
controls.hello.onclick();
assert.equal(state(scene.t),'idle');
assert.equal(scene.expression,1);
scene.paused=true;
scene.syncRoutine(at(23),true);
assert.equal(state(scene.t),'asleep');
controls.hello.onclick();
assert.equal(state(scene.t),'idle');
scene.playRoutine('unknown');
assert.equal(state(scene.t),'idle');
console.log('Echo daily routine passed');
