const {test}=require('node:test'),assert=require('node:assert/strict');
const {createHandler,network,guestBody}=require('../api/guest-chat.js');
const env={VERCEL:'1',SQUARE_GUEST_ENABLED:'1',GROQ_API_KEY:'fixture',SQUARE_GUEST_QUOTA_KEY:'sb_secret_fixture',SQUARE_GUEST_IP_SALT:'x'.repeat(32)};
const body={text:'hello',mode:'friendly',mood:'chill',history:[]};
function req(handler,bodyValue=body,ip='203.0.113.4'){
 const res={headers:{},setHeader(k,v){this.headers[k]=v;},status(n){this.code=n;return this;},json(x){this.data=x;return this;}};
 return handler({method:'POST',headers:{'x-vercel-forwarded-for':ip},body:bodyValue},res).then(()=>res);
}
test('quota is reserved before Groq with hashed IP and reduced token allowance',async()=>{
 const calls=[];
 const handler=createHandler({env,fetcher:async(url,opt)=>{calls.push({url,opt});
   return url.includes('supabase.co')?{ok:true,json:async()=>({allowed:true,remaining:3})}:{ok:true,json:async()=>({choices:[{message:{content:'answer'}}]})};
 }});
 const r=await req(handler);assert.equal(r.code,200);assert.equal(r.data.remaining,3);assert.equal(calls.length,2);
 assert.match(JSON.parse(calls[0].opt.body).p_bucket,/^[0-9a-f]{64}$/);assert.doesNotMatch(calls[0].opt.body,/203\.0\.113\.4/);
 const forwarded=JSON.parse(calls[1].opt.body);assert.equal(forwarded.max_completion_tokens,768);assert.equal(forwarded.messages.at(-1).content,'hello');
});
test('global, daily and cooldown denial never contacts Groq',async()=>{
 for(const reason of ['global','daily','cooldown']){
   let n=0;const handler=createHandler({env,fetcher:async()=>{n++;return {ok:true,json:async()=>({allowed:false,reason,retry_after:12})};}});
   const r=await req(handler);assert.equal(r.code,429);assert.equal(n,1);if(reason==='cooldown')assert.equal(r.headers['Retry-After'],'12');
 }
});
test('quota service failures, missing config and bad IP fail closed',async()=>{
 let n=0;const fetcher=async()=>{n++;throw Error('unavailable')};
 assert.equal((await req(createHandler({env:{...env,SQUARE_GUEST_ENABLED:'0'},fetcher}))).code,503);assert.equal(n,0);
 assert.equal((await req(createHandler({env,fetcher}),body,'203.0.113.4, 1.1.1.1')).code,503);assert.equal(n,0);
 assert.equal((await req(createHandler({env,fetcher}))).code,503);assert.equal(n,1);
});
test('strict validation forbids attachments and overlong text or context',()=>{
 assert.equal(guestBody(body),true);
 assert.equal(guestBody({...body,attachment:{name:'x.txt',text:'a'}}),false);
 assert.equal(guestBody({...body,text:'a'.repeat(801)}),false);
 assert.equal(guestBody({...body,history:Array.from({length:4},()=>({prompt:'a',reply:'b'}))}),false);
});
test('IPv6 addresses share a network bucket; mapped v4 matches v4',()=>{
 assert.equal(network('2001:db8:1:2::1'),network('2001:0db8:0001:0002:f::1'));
 assert.equal(network('::ffff:203.0.113.4'),'203.0.113.4');assert.equal(network('not-ip'),null);
});
