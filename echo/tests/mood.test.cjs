const {test}=require('node:test');const assert=require('node:assert/strict');const {classify}=require('../desktop/mood.cjs');
test('no usable face yields no estimate',()=>assert.equal(classify(null),null));
test('smile suggests playful',()=>assert.equal(classify({mouthSmileLeft:.8,mouthSmileRight:.7}),'playful'));
test('strong frown suggests caring',()=>assert.equal(classify({mouthFrownLeft:.7,mouthFrownRight:.6}),'caring'));
test('neutral stays chill',()=>assert.equal(classify({mouthSmileLeft:.1,mouthSmileRight:.1}),'chill'));
test('untrusted NaN values are ignored',()=>assert.equal(classify({mouthSmileLeft:Infinity,mouthSmileRight:NaN}),null));

test('incomplete, out-of-range and empty cues yield no estimate',()=>{for(const s of [{},[],{mouthSmileLeft:.8},{mouthSmileLeft:2,mouthSmileRight:.7}])assert.equal(classify(s),null);});
