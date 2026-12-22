const {test}=require('node:test'),assert=require('node:assert/strict');
const H=require('../web/chat-history.js');
const t=(prompt,reply='answer',attachment)=>({prompt,reply,mode:'friendly',mood:'chill',created_at:'2026-12-22T00:00:00Z',...(attachment?{attachment}:{})});
test('history persists and is isolated by account and Echo',()=>{
  const data=new Map(),s={getItem:k=>data.get(k),setItem:(k,v)=>data.set(k,v)};
  const a=H.key('a','boy'),b=H.key('b','boy'),g=H.key('a','girl');
  const items=H.upsert([],'chat-1',[t('What is Gravity?')]);
  assert.equal(H.save(s,a,items).ok,true);
  assert.equal(H.load(s,a)[0].turns[0].prompt,'What is Gravity?');
  assert.deepEqual(H.load(s,b),[]);assert.deepEqual(H.load(s,g),[]);
  assert.equal(H.save(s,a,[]).ok,true);assert.deepEqual(H.load(s,a),[]);
});
test('recent context contains saved turns and safely budgeted file excerpts',()=>{
  const file={name:'notes.txt',text:'A fact from the notes'};
  const rows=H.recent([t('one','reply',file),t('two','second')]);
  assert.deepEqual(rows,[{prompt:'one',reply:'reply',attachment:file},{prompt:'two',reply:'second'}]);
  assert.ok(H.recent(Array.from({length:12},()=>t('a'.repeat(2000),'b'.repeat(6000)))).length<=1);
});
test('corrupt data and storage failure are recoverable',()=>{
  const invalid={getItem:()=>'{broken',setItem(){throw Error('full');}};
  assert.deepEqual(H.load(invalid,'x'),[]);
  assert.equal(H.save(invalid,'x',[]).ok,false);
  assert.deepEqual(H.normalize([null,{id:'x',turns:[]}]),[]);
});
