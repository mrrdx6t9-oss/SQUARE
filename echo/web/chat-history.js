(function(root,factory){
  const api=factory();
  if(typeof module==='object'&&module.exports)module.exports=api;
  else root.EchoChatHistory=api;
})(typeof globalThis==='object'?globalThis:this,function(){
  'use strict';
  const MAX_CHATS=40,MAX_TURNS=60,MAX_FILE=6000,MAX_TOTAL=1800000;
  const MODES=new Set(['friendly','teacher','pa','opponent']),MOODS=new Set(['chill','caring','playful','sleepy','hyper']);
  const text=(v,max)=>typeof v==='string'?v.slice(0,max):'';
  const date=v=>typeof v==='string'&&Number.isFinite(Date.parse(v))?v:new Date(0).toISOString();
  function attachment(a){
    if(!a||typeof a!=='object')return null;
    const name=text(a.name,120),content=text(a.text,MAX_FILE);
    return name&&content.trim()&&!content.includes('\0')?{name,text:content}:null;
  }
  function normalizedTurn(t){
    if(!t||typeof t!=='object')return null;
    const prompt=text(t.prompt,2000),reply=text(t.reply,6000);
    if(!prompt.trim()||!reply.trim())return null;
    const out={prompt,reply,mode:MODES.has(t.mode)?t.mode:'friendly',mood:MOODS.has(t.mood)?t.mood:'chill',created_at:date(t.created_at)};
    const file=attachment(t.attachment);if(file)out.attachment=file;
    return out;
  }
  function normalize(items){
    if(!Array.isArray(items))return [];
    const seen=new Set(),result=[];
    for(const c of items.slice(0,MAX_CHATS*2)){
      if(!c||typeof c!=='object'||typeof c.id!=='string'||!c.id||c.id.length>100||seen.has(c.id)||!Array.isArray(c.turns))continue;
      const turns=c.turns.slice(-MAX_TURNS).map(normalizedTurn).filter(Boolean);
      if(!turns.length)continue;seen.add(c.id);
      result.push({id:c.id,title:text(c.title,72)||title(turns[0].prompt),updated_at:date(c.updated_at),turns});
    }
    result.sort((a,b)=>Date.parse(b.updated_at)-Date.parse(a.updated_at));
    const bounded=[];let size=2;
    for(const c of result.slice(0,MAX_CHATS)){
      const n=JSON.stringify(c).length+1;if(size+n>MAX_TOTAL)break;
      bounded.push(c);size+=n;
    }
    return bounded;
  }
  function key(account,companion){return 'square-chat-history-v1:'+encodeURIComponent(account)+':'+companion;}
  function load(storage,k){try{return normalize(JSON.parse(storage.getItem(k)||'[]'));}catch{return [];}}
  function save(storage,k,items){const result=normalize(items);try{storage.setItem(k,JSON.stringify(result));return {ok:true,items:result};}catch{return {ok:false,items:result};}}
  function title(prompt){return (text(prompt,2000).replace(/\s+/g,' ').trim()||'New conversation').slice(0,72);}
  function upsert(items,id,turns,now=new Date().toISOString()){
    return normalize([{id,title:items.find(c=>c.id===id)?.title||title(turns[0]?.prompt),updated_at:now,turns},...items.filter(c=>c.id!==id)]);
  }
  function recent(turns){
    const history=[];let total=0;
    for(const turn of turns.slice(-8).reverse()){
      const t=normalizedTurn(turn);if(!t)continue;
      const row={prompt:t.prompt,reply:t.reply};
      const size=row.prompt.length+row.reply.length;
      if(total+size>12000)break;
      if(t.attachment&&total+size+t.attachment.text.length+t.attachment.name.length<=12000){row.attachment=t.attachment;total+=t.attachment.text.length+t.attachment.name.length;}
      history.unshift(row);total+=size;
    }
    return history;
  }
  return {MAX_FILE,attachment,normalize,key,load,save,title,upsert,recent};
});
