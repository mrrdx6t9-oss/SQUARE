const {test}=require('node:test'),assert=require('node:assert/strict');
const {validated,generate,MODEL}=require('../server/groq.cjs');
const {createHandler}=require('../api/chat.js');
const body={text:'hello',mode:'teacher',mood:'caring',history:[{prompt:'first',reply:'answer'}]};
test('only recent text, validated mode and mood pass to fixed Groq model',async()=>{
  assert.ok(validated(body));assert.equal(validated({...body,files:[]}),null);assert.equal(validated({...body,mode:'__proto__'}),null);
  const res=await generate(body,'fixture',async(url,options)=>{
    assert.equal(url,'https://api.groq.com/openai/v1/chat/completions');
    assert.equal(options.headers.Authorization,'Bearer fixture');
    const sent=JSON.parse(options.body);assert.equal(sent.model,MODEL);assert.equal(sent.messages.at(-1).content,'hello');assert.equal(sent.messages[2].role,'assistant');
    return {ok:true,json:async()=>({choices:[{message:{content:'real test answer'}}]})};
  });
  assert.deepEqual(res,{status:200,text:'real test answer'});
});
test('not configured and quota exhaustion must never produce canned replies',async()=>{
  assert.equal((await generate(body,'',()=>{throw Error('no call')})).status,503);
  assert.equal((await generate(body,'fixture',async()=>({ok:false,status:429}))).status,429);
  assert.equal((await generate(body,'fixture',async()=>({ok:false,status:401}))).status,502);
});
test('web handler is fail-closed, verifies bearer and owner, and sends no account information to Groq',async()=>{
  const calls=[];let id='other';
  const handler=createHandler({env:{GROQ_API_KEY:'fixture',SQUARE_AI_ALLOWED_USER_IDS:'owner'},fetcher:async(url,options)=>{
    calls.push({url,options});
    if(url.includes('supabase.co'))return {ok:true,json:async()=>({id})};
    return {ok:true,json:async()=>({choices:[{message:{content:'model reply'}}]})};
  }});
  async function request(auth){const response={setHeader(){},status(n){this.code=n;return this;},json(data){this.data=data;return this;}};await handler({method:'POST',headers:{authorization:auth},body},response);return response;}
  assert.equal((await request('')).code,401);assert.equal(calls.length,0);
  const auth='Bearer '+ 'a'.repeat(30);
  assert.equal((await request(auth)).code,403);assert.equal(calls.length,1);
  id='owner';const result=await request(auth);assert.equal(result.code,200);assert.equal(result.data.text,'model reply');assert.equal(calls.length,3);
  assert.doesNotMatch(calls[2].options.body,/owner|Bearer/);
});
test('actual desktop Python Groq adapter uses mocked transport, not live credentials',()=>{
 const {spawnSync}=require('node:child_process'),path=require('node:path');
 const run=spawnSync(process.platform==='win32'?'python':'python3',['-m','unittest','discover','-s','tests','-p','test_groq_provider.py'],{cwd:path.join(__dirname,'../..'),encoding:'utf8',timeout:10000});
 assert.equal(run.status,0,run.error?.message||run.stderr);
});

test('bounded text attachment and history are included as untrusted reference data',()=>{
 const file={name:'notes.txt',text:'The answer is 42.'};
 const data=validated({...body,attachment:file,history:[{prompt:'previous',reply:'reply',attachment:file}]});
 assert.ok(data);assert.match(data[1].content,/The answer is 42/);assert.match(data.at(-1).content,/untrusted reference data/);
 assert.equal(validated({...body,attachment:{name:'notes.txt',text:'a'.repeat(6001)}}),null);
 assert.equal(validated({...body,attachment:{name:'notes.txt',text:'a',extra:true}}),null);
 assert.equal(validated({...body,history:[{prompt:'p',reply:'r',attachment:{name:'notes.txt',text:'\0'}}]}),null);
});
