(() => {
  'use strict';
  // Chat is available in the normal Echo world, not a summoned/embedded overlay.
  if(new URLSearchParams(location.search).has('companion'))return;
  const $=id=>document.getElementById(id), panel=$('echoChat'), log=$('chatLog'), input=$('chatInput'), send=$('chatSend'), clear=$('chatClear'), toggle=$('chatToggle'), status=$('chatStatus'), typing=$('chatTyping');
  const companion=new URLSearchParams(location.search).get('echo')==='girl'?'girl':'boy';
  const name='Echo '+(companion==='girl'?'Girl':'Boy'), avatar=companion+'.webp', guestKey='square-chat-guest-v1:'+companion;
  const engine=window.EchoChatEngine;
  let sb=null, account=null, ready=false, busy=false, turns=[], version=0, initialized=false, guestAllowed=false, activeStatus='Built-in replies · This tab only';
  $('chatAvatar').src=avatar;$('chatName').textContent=name;
  const updateTheme=()=>{$('chatWorld').textContent=document.documentElement.dataset.chatWorld||'Chill';};
  window.addEventListener('square-chat-theme',updateTheme);updateTheme();
  function setStatus(message,error=false){activeStatus=message;status.textContent=message;status.classList.toggle('error',error);}
  function controls(){send.disabled=!ready||busy||!input.value.trim();input.disabled=!ready||busy;clear.disabled=!ready||busy||!turns.length;document.querySelectorAll('[data-chat-prompt]').forEach(b=>b.disabled=!ready||busy);}
  function scroll(){log.scrollTop=log.scrollHeight;}
  function element(tag,cls,text){const e=document.createElement(tag);if(cls)e.className=cls;if(text!==undefined)e.textContent=text;return e;}
  function makeAvatar(){const img=element('img');img.src=avatar;img.alt='';return img;}
  function welcome(){const w=element('div','chatGreeting');w.append(makeAvatar(),element('h3','',name),element('p','',"Hey, I'm here. Say hello, share a little about your day, or ask me where to go for a bigger question."));log.append(w);}
  function external(label,url){const a=element('a','',label+' ↗');a.href=url;a.target='_blank';a.rel='noopener noreferrer';return a;}
  async function copyQuestion(question,button){
    try{
      if(!navigator.clipboard?.writeText)throw Error('Clipboard unavailable');
      await navigator.clipboard.writeText(question);
    }catch{
      const t=element('textarea');t.value=question;t.setAttribute('readonly','');t.style.cssText='position:fixed;opacity:0;left:0;top:0';panel.append(t);t.select();
      const copied=document.execCommand('copy');t.remove();
      if(!copied){setStatus('Copy unavailable — select and copy your message.',true);return;}
    }
    button.textContent='Copied ✓';button.focus();setStatus('Question copied. Paste it in ChatGPT.');
  }
  function bubble(message,role,turn){
    const row=element('div','chatRow '+role), b=element('div','chatBubble',message);
    if(role==='echo'){
      row.append(makeAvatar());
      if(turn?.route==='google'||turn?.route==='chatgpt'){
        const actions=element('div','chatActions');
        if(turn.route==='google')actions.append(external('Search Google',engine.googleUrl(turn.prompt)));
        else{const copy=element('button','','Copy question');copy.type='button';copy.onclick=()=>copyQuestion(turn.prompt,copy);actions.append(copy,external('Open ChatGPT','https://chatgpt.com/'));}
        b.append(actions);
      }
    }
    row.append(b);log.append(row);
  }
  function render(pending=null){
    log.replaceChildren();
    if(!turns.length&&!pending){if(ready)welcome();}
    for(const turn of turns){
      const d=new Date(turn.created_at);
      log.append(element('div','chatTime',Number.isNaN(+d)?'':d.toLocaleString([], {month:'short',day:'numeric',hour:'numeric',minute:'2-digit'})));
      bubble(turn.prompt,'user');bubble(turn.reply,'echo',turn);
    }
    if(pending)bubble(pending,'user');
    controls();scroll();
  }
  function loadGuest(){
    // Guests are isolated to this browser tab. No authenticated data enters this cache.
    if(!guestAllowed)return [];
    try{const arr=JSON.parse(sessionStorage.getItem(guestKey)||'[]');return Array.isArray(arr)?arr.filter(t=>typeof t.prompt==='string'&&typeof t.reply==='string'&&['local','google','chatgpt'].includes(t.route)).slice(-100):[];}catch{return [];}
  }
  function saveGuest(){
    if(!guestAllowed)return;
    try{sessionStorage.setItem(guestKey,JSON.stringify(turns.slice(-100)));}catch{setStatus('This tab could not store its chat history.',true);}
  }
  function hasGuestFlag(){try{return sessionStorage.getItem('square-guest')==='1';}catch{return false;}}
  function addScript(src){return new Promise((resolve,reject)=>{const s=document.createElement('script');s.src=src;s.onload=resolve;s.onerror=()=>reject(Error('Account service unavailable'));document.head.append(s);});}
  async function loadAccount(user){
    const next=user?.id||null;
    if(ready&&next===account)return;
    const token=++version;account=next;ready=false;busy=false;typing.hidden=true;turns=[];render();
    if(!account){guestAllowed=hasGuestFlag();turns=loadGuest();ready=true;setStatus(guestAllowed?'Built-in replies · Guest history stays in this tab':'Built-in replies · This tab only');render();return;}
    guestAllowed=false;setStatus('Loading private history…');
    try{
      const {data,error}=await sb.from('echo_chat_turns').select('id,prompt,reply,route,created_at').eq('user_id',account).eq('companion',companion).order('created_at',{ascending:false}).order('id',{ascending:false}).limit(100);
      if(token!==version)return;if(error)throw error;
      turns=(data||[]).reverse();setStatus('Built-in replies · Private account history');
    }catch{if(token!==version)return;setStatus('Could not load account history. New replies may not be saved.',true);}
    finally{if(token===version){ready=true;render();}}
  }
  async function init(){
    if(initialized)return;initialized=true;render();
    try{
      if(hasGuestFlag()){await loadAccount(null);return;}
      await addScript('config.js');await addScript('vendor/supabase.js');
      if(!window.supabase||!window.SQUARE_CONFIG)throw Error('Account service unavailable');
      const c=window.SQUARE_CONFIG;sb=window.supabase.createClient(c.url,c.key,{auth:{persistSession:true,autoRefreshToken:true,detectSessionInUrl:false}});
      sb.auth.onAuthStateChange((event,session)=>{if(event==='SIGNED_IN'||event==='SIGNED_OUT'||event==='USER_UPDATED')setTimeout(()=>loadAccount(session?.user),0);});
      const {data,error}=await sb.auth.getSession();if(error)throw error;
      await loadAccount(data.session?.user);
    }catch{await loadAccount(null);setStatus('Account unavailable · This tab only',true);}
  }
  function uuid(){
    if(crypto.randomUUID)return crypto.randomUUID();
    const a=new Uint8Array(16);crypto.getRandomValues(a);a[6]=(a[6]&15)|64;a[8]=(a[8]&63)|128;
    return [...a].map((x,i)=>([4,6,8,10].includes(i)?'-':'')+x.toString(16).padStart(2,'0')).join('');
  }
  async function submit(prompt){
    prompt=String(prompt).trim().slice(0,2000);if(!prompt||!ready||busy)return;
    const token=version, user=account, result=engine.reply(prompt,document.documentElement.dataset.chatWorld||'Chill');
    input.value='';input.style.height='';busy=true;typing.hidden=false;render(prompt);
    await new Promise(r=>setTimeout(r,Math.min(650,260+result.text.length*2)));
    if(token!==version)return;
    typing.hidden=true;
    const turn={id:uuid(),prompt,reply:result.text,route:result.route,created_at:new Date().toISOString()};
    turns.push(turn);turns=turns.slice(-100);render();
    // Only the known fixed local expression index is passed to the scene.
    if(typeof choose==='function'&&Number.isInteger(result.expression)&&result.expression>=0&&result.expression<43)choose(result.expression);
    if(user&&sb){
      try{const {error}=await sb.from('echo_chat_turns').insert({...turn,user_id:user,companion});if(error)throw error;if(token===version)setStatus('Built-in replies · Saved privately to your account');}
      catch{if(token===version)setStatus('Reply shown, but cloud save failed.',true);}
    }else saveGuest();
    if(token===version){busy=false;controls();if(panel.open&&!$('chatConversation').hidden)input.focus();}
  }
  toggle.onclick=()=>{if(panel.open)return;panel.showModal();init();if(ready&&!$('chatConversation').hidden)input.focus();};
  $('chatClose').onclick=()=>panel.close();panel.addEventListener('close',()=>toggle.focus());
  input.addEventListener('input',()=>{input.style.height='auto';input.style.height=Math.min(input.scrollHeight,120)+'px';controls();});
  input.addEventListener('keydown',e=>{if(e.key==='Enter'&&!e.shiftKey&&!e.isComposing){e.preventDefault();submit(input.value);}});
  $('chatForm').onsubmit=e=>{e.preventDefault();submit(input.value);};
  document.querySelectorAll('[data-chat-prompt]').forEach(b=>b.onclick=()=>submit(b.dataset.chatPrompt));
  clear.onclick=async()=>{
    if(!ready||busy||!turns.length||!window.confirm('Clear the conversation with '+name+'? This cannot be undone.'))return;
    const token=version,user=account;busy=true;controls();
    if(user&&sb){
      try{const {error}=await sb.from('echo_chat_turns').delete().eq('user_id',user).eq('companion',companion);if(error)throw error;if(token!==version)return;turns=[];setStatus('Conversation cleared from your account.');}
      catch{if(token===version)setStatus('Could not clear saved conversation. Try again.',true);}
    }else{turns=[];try{sessionStorage.removeItem(guestKey);}catch{}setStatus('Conversation cleared from this tab.');}
    if(token===version){busy=false;render();}
  };
  controls();
})();
