(() => {
  'use strict';
  // Chat is available in the normal Echo world, not a summoned/embedded overlay.
  if(new URLSearchParams(location.search).has('companion'))return;
  const $=id=>document.getElementById(id), panel=$('echoChat'), log=$('chatLog'), input=$('chatInput'), send=$('chatSend'), clear=$('chatClear'), toggle=$('chatToggle'), status=$('chatStatus'), typing=$('chatTyping');
  const companion=new URLSearchParams(location.search).get('echo')==='girl'?'girl':'boy';
  const name='Echo '+(companion==='girl'?'Girl':'Boy'), avatar=companion+'.webp', guestKey='square-chat-guest-v1:'+companion;
  const engine=window.EchoChatEngine;
  const modeApi=window.EchoModes;
  const currentMode=()=>modeApi?modeApi.current(window.EchoModeState,$('mode').value):String($('mode').value||'friendly').toLowerCase();
  const moodApi=window.EchoMoods;
  const currentMood=()=>moodApi?moodApi.current(window.EchoMoodState,document.documentElement.dataset.chatWorld):(document.documentElement.dataset.chatWorld||'Chill').split(' · ')[0].toLowerCase();
  const moodName=id=>moodApi?.labels[id]||id.charAt(0).toUpperCase()+id.slice(1);
  const modeName=id=>modeApi?.definitions[id]?.label||({friendly:'Friendly',teacher:'Teacher',pa:'PA',opponent:'Opponent'}[id]||'Friendly');
  function updateSuggestions(id,definition){
    const buttons=[...document.querySelectorAll('[data-chat-prompt]')];
    definition.suggestions.forEach(([prompt,label],i)=>{if(buttons[i]){buttons[i].dataset.chatPrompt=prompt;buttons[i].textContent=label;}});
  }
  window.EchoModeState?.subscribe(updateSuggestions);

  const brain=location.protocol==='square:'?window.squareBrain:null;
  const brainToggle=$('brainToggle'),brainCancel=$('brainCancel'),brainNotice=$('brainNotice');
  let aiSession=null, aiTurns=[], aiEpoch=0, aiStarting=false, aiBusy=false;
  function offlineStatus(){return account?'Built-in replies · Private account history':guestAllowed?'Built-in replies · Guest history stays in this tab':'Built-in replies · This tab only';}
  function displayedTurns(){return aiSession?aiTurns:turns;}

  let sb=null, account=null, ready=false, busy=false, turns=[], version=0, initialized=false, guestAllowed=false, activeStatus='Built-in replies · This tab only';
  $('chatAvatar').src=avatar;$('chatName').textContent=name;
  const updateTheme=()=>{$('chatWorld').textContent=document.documentElement.dataset.chatWorld||'Chill';};
  window.addEventListener('square-chat-theme',updateTheme);updateTheme();
  function setStatus(message,error=false){activeStatus=message;status.textContent=message;status.classList.toggle('error',error);}
  function controls(){
    const blocked=!ready||busy||aiStarting||aiBusy;
    send.disabled=blocked||!input.value.trim();input.disabled=blocked;
    clear.disabled=blocked||(!aiSession&&!turns.length);
    document.querySelectorAll('[data-chat-prompt]').forEach(b=>b.disabled=blocked);
    if(brain){
      brainToggle.disabled=!ready||busy||aiStarting||aiBusy;
      brainToggle.textContent=aiSession?'End AI session':'Use AI Brain';
      brainToggle.setAttribute('aria-pressed',String(!!aiSession));
      brainCancel.hidden=!aiStarting&&!aiBusy;
      brainNotice.textContent=aiSession?'Gemini · memory only · recent AI context':'Native AI · explicit consent';
    }
  }
  function scroll(){log.scrollTop=log.scrollHeight;}
  function element(tag,cls,text){const e=document.createElement(tag);if(cls)e.className=cls;if(text!==undefined)e.textContent=text;return e;}
  function makeAvatar(){const img=element('img');img.src=avatar;img.alt='';return img;}
  function welcome(){const w=element('div','chatGreeting');w.append(makeAvatar(),element('h3','',name),element('p','',aiSession?"Ask me anything. I can follow up using our recent AI conversation. This session is kept in memory.":"Hey, I'm here. Say hello, share a little about your day, or ask me where to go for a bigger question."));log.append(w);}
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
    const visible=displayedTurns();
    if(!visible.length&&!pending){if(ready)welcome();}
    for(const turn of visible){
      const d=new Date(turn.created_at);
      log.append(element('div','chatTime',(Number.isNaN(+d)?'':d.toLocaleString([], {month:'short',day:'numeric',hour:'numeric',minute:'2-digit'}))+(turn.route==='ai'&&turn.mode?' · '+modeName(turn.mode)+(turn.mood?' · '+moodName(turn.mood):''):'')));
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
    endBrain();window.closePDFTeacher?.();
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
  // Private AI conversation has its own in-memory transcript and cannot use saveGuest,
  // Supabase, or restore offline account data. Native lifecycle invalidates late replies.
  function endBrain(message=null,notifyHost=true){
    if(!aiSession&&!aiStarting&&!aiBusy)return;
    const id=aiSession;aiEpoch++;aiSession=null;aiStarting=false;aiBusy=false;aiTurns=[];
    typing.hidden=true;input.value='';input.style.height='';
    if(brain&&notifyHost)Promise.resolve(brain.end(id)).catch(()=>{});
    setStatus(message||offlineStatus(),!!message);render();
  }
  async function startBrain(){
    if(!brain||!ready||busy||aiStarting||aiBusy||aiSession)return;
    const token=++aiEpoch;aiStarting=true;setStatus('Waiting for native AI consent…');controls();
    try{
      const result=await brain.start();
      if(token!==aiEpoch||!panel.open||$('chatConversation').hidden){
        if(result?.ok&&typeof result.id==='string')await brain.end(result.id);
        return;
      }
      if(!result?.ok||typeof result.id!=='string'){
        setStatus(result?.text||'AI session could not start.',true);return;
      }
      aiSession=result.id;aiTurns=[];input.value='';input.style.height='';
      setStatus('Gemini session · messages stay in local memory; sent only to configured AI provider.');render();
    }catch{if(token===aiEpoch)setStatus('AI session could not start. Offline chat is still available.',true);}
    finally{if(token===aiEpoch){aiStarting=false;controls();if(panel.open)input.focus();}}
  }
  async function submitBrain(prompt){
    if(!aiSession||aiBusy||aiStarting||busy)return;
    const id=aiSession,token=aiEpoch;
    const request={text:prompt,mode:currentMode(),
      mood:currentMood()};
    input.value='';input.style.height='';aiBusy=true;typing.hidden=false;setStatus('Gemini · replying in '+modeName(request.mode)+' · '+moodName(request.mood)+'…');render(prompt);
    try{
      const result=await brain.ask(id,request);
      if(token!==aiEpoch||id!==aiSession)return;
      if(result?.reset){endBrain(result.text||'AI session ended.',false);return;}
      if(!result?.ok){
        input.value=prompt;setStatus(result?.text||'Brain could not answer. Try again.',true);return;
      }
      aiTurns.push({id:uuid(),prompt,reply:result.text,route:'ai',mode:request.mode,mood:request.mood,created_at:new Date().toISOString()});
      aiTurns=aiTurns.slice(-100);
      setStatus('Gemini session · memory only');
    }catch{if(token===aiEpoch)endBrain('Brain disconnected. Start a new AI session.');}
    finally{if(token===aiEpoch){aiBusy=false;typing.hidden=true;render();if(panel.open&&!$('chatConversation').hidden)input.focus();}}
  }
  if(brain){
    $('brainControls').hidden=false;
    brainToggle.onclick=()=>aiSession?endBrain():startBrain();
    brainCancel.onclick=()=>endBrain('AI session cancelled; local AI context cleared.');
    brain.onReset(data=>{if(aiSession&&data?.id===aiSession)endBrain(data.message||'AI session ended.',false);});
    $('workspaceToggle').addEventListener('click',()=>endBrain());
    document.addEventListener('visibilitychange',()=>{if(document.hidden)endBrain();});
  }
  async function submit(prompt){
    prompt=String(prompt).trim().slice(0,2000);if(!prompt||!ready||busy||aiStarting||aiBusy)return;
    if(aiSession)return submitBrain(prompt);
    const token=version, user=account, result=engine.reply(prompt,moodName(currentMood()),currentMode());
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
  $('chatClose').onclick=()=>panel.close();panel.addEventListener('close',()=>{endBrain();toggle.focus();});
  input.addEventListener('input',()=>{input.style.height='auto';input.style.height=Math.min(input.scrollHeight,120)+'px';controls();});
  input.addEventListener('keydown',e=>{if(e.key==='Enter'&&!e.shiftKey&&!e.isComposing){e.preventDefault();submit(input.value);}});
  $('chatForm').onsubmit=e=>{e.preventDefault();submit(input.value);};
  document.querySelectorAll('[data-chat-prompt]').forEach(b=>b.onclick=()=>submit(b.dataset.chatPrompt));
  clear.onclick=async()=>{
    if(aiSession){if(!aiBusy&&window.confirm('End this AI session and clear its conversation?'))endBrain();return;}
    if(!ready||busy||aiStarting||!turns.length||!window.confirm('Clear the conversation with '+name+'? This cannot be undone.'))return;
    const token=version,user=account;busy=true;controls();
    if(user&&sb){
      try{const {error}=await sb.from('echo_chat_turns').delete().eq('user_id',user).eq('companion',companion);if(error)throw error;if(token!==version)return;turns=[];setStatus('Conversation cleared from your account.');}
      catch{if(token===version)setStatus('Could not clear saved conversation. Try again.',true);}
    }else{turns=[];try{sessionStorage.removeItem(guestKey);}catch{}setStatus('Conversation cleared from this tab.');}
    if(token===version){busy=false;render();}
  };
  controls();
})();
