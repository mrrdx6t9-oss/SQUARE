(() => {
  'use strict';
  if(new URLSearchParams(location.search).has('companion'))return;
  const $=id=>document.getElementById(id),panel=$('echoChat'),log=$('chatLog'),input=$('chatInput'),send=$('chatSend'),clear=$('chatClear'),toggle=$('chatToggle'),status=$('chatStatus'),typing=$('chatTyping');
  const companion=new URLSearchParams(location.search).get('echo')==='girl'?'girl':'boy';
  const name='Echo '+(companion==='girl'?'Girl':'Boy'),avatar=companion+'.webp';
  const brain=location.protocol==='square:'?window.squareBrain:null,H=window.EchoChatHistory;
  const web=!brain&&['https:','http:'].includes(location.protocol);
  const brainToggle=$('brainToggle'),brainCancel=$('brainCancel'),brainNotice=$('brainNotice');
  const fileButton=$('chatFileButton'),fileInput=$('chatFileInput'),fileChip=$('chatFileChip'),fileName=$('chatFileName'),fileRemove=$('chatFileRemove');
  const mode=()=>window.EchoModeState?.get()||'friendly',mood=()=>window.EchoMoodState?.get()||'chill';
  const modeName=id=>window.EchoModes?.definitions[id]?.label||id;
  const moodName=id=>window.EchoMoods?.labels[id]||id;
  let sb=null,account=null,ready=false,initialized=false,session=null,turns=[],epoch=0,starting=false,busy=false,controller=null;
  let conversations=[],activeId=null,historyList=null,newChatButton=null,historyNote=null,attachment=null,fileEpoch=0,readingFile=false,guestMode=false,guestRemaining=null,incognito=false;
  $('brainControls').hidden=false;
  $('chatAvatar').src=avatar;$('chatName').textContent=name;
  const canSave=()=>web&&!!account&&!!H&&!incognito;
  const canChat=()=>!!brain||!!account||guestMode;
  function setStatus(text,error=false){status.textContent=text;status.classList.toggle('error',error);}
  const idleStatus=()=>incognito?'Incognito · temporary conversation · provider still processes messages':brain?'Groq AI · start a private session':account?'Groq AI · chat history on this browser':guestMode?'Guest AI · 4 messages per network daily · 30 seconds between messages':'Sign in or enter as guest.';
  const activeStatus=()=>incognito?(guestMode?'Incognito · guest limits apply'+(guestRemaining===null?'':' · '+guestRemaining+' messages remaining today'):'Incognito · temporary conversation'):brain?'Groq AI · memory only':guestMode?'Guest AI · temporary chat'+(guestRemaining===null?'':' · '+guestRemaining+' messages remaining today'):'Groq AI · saved chats on this browser';
  const updateTheme=()=>{$('chatWorld').textContent=document.documentElement.dataset.chatWorld||'Chill';};
  window.addEventListener('square-chat-theme',updateTheme);updateTheme();
  window.EchoModeState?.subscribe((id,definition)=>{const buttons=[...document.querySelectorAll('[data-chat-prompt]')];definition.suggestions.forEach(([prompt,label],i)=>{if(buttons[i]){buttons[i].dataset.chatPrompt=prompt;buttons[i].textContent=label;}});});
  function controls(){
    const blocked=!ready||starting||busy||readingFile||!canChat();
    input.disabled=blocked;input.maxLength=guestMode?800:2000;send.disabled=blocked||!input.value.trim();
    clear.disabled=!ready||busy||starting||!turns.length;
    clear.textContent=web&&!guestMode&&!incognito?'Delete chat':'Clear';clear.title=web&&!guestMode&&!incognito?'Delete current conversation':'Clear temporary session';clear.setAttribute('aria-label',clear.title);
    document.querySelectorAll('[data-chat-prompt]').forEach(b=>b.disabled=blocked);
    brainToggle.disabled=blocked;brainToggle.textContent=session?'End AI session':'Start AI chat';
    brainToggle.setAttribute('aria-pressed',String(!!session));brainCancel.hidden=!starting&&!busy;
    brainNotice.textContent=brain?(session?'Groq · memory only · recent conversation':'Groq · explicit consent'):guestMode?'Guest · temporary conversation · strict daily quota':(session?'Groq · recent saved context':'Groq · consent before sending');
    if(newChatButton)newChatButton.disabled=!ready||!canChat();
    if(fileButton){fileButton.disabled=blocked||!canSave();fileButton.title=incognito?'Attachments are unavailable in Incognito':guestMode?'Sign in to attach files':web?'Attach a text-based file':'File attachments are available in the web chat';}
    if(fileRemove)fileRemove.disabled=busy||starting;
  }
  function element(tag,cls,text){const el=document.createElement(tag);if(cls)el.className=cls;if(text!==undefined)el.textContent=text;return el;}
  function renderFile(){
    if(!fileChip)return;
    fileChip.hidden=!attachment;
    if(attachment)fileName.textContent=attachment.name+' · '+attachment.text.length+' characters';
  }
  function removeFile(){fileEpoch++;readingFile=false;attachment=null;if(fileInput)fileInput.value='';renderFile();}
  function bubble(message,role,file=null){const row=element('div','chatRow '+role);if(role==='echo'){const img=element('img');img.src=avatar;img.alt='';row.append(img);}const body=element('div','chatBubble');if(file)body.append(element('div','chatFileLabel','Attached: '+file.name));body.append(element('div','',message));row.append(body);log.append(row);}
  function renderHistory(){
    if(!historyList)return;
    historyList.replaceChildren();
    if(incognito){if(historyNote)historyNote.textContent='Incognito is on. Saved chats are hidden.';return;}
    if(historyNote)historyNote.textContent=!ready?'Loading chats…':!web?'Desktop sessions are private and temporary.':guestMode?'Guest chats are temporary. Sign in to save conversations.':!account?'Sign in to save conversations.':conversations.length?'Saved on this browser.':'No saved conversations.';
    for(const c of conversations){
      const b=element('button','historyItem',c.title);b.type='button';b.title=c.title;
      b.setAttribute('aria-current',String(c.id===activeId));b.onclick=()=>switchConversation(c.id);historyList.append(b);
    }
  }
  function render(pending=null,pendingFile=null){
    log.replaceChildren();
    if(!turns.length&&!pending&&ready){const w=element('div','chatGreeting'),img=element('img');img.src=avatar;img.alt='';w.append(img,element('h3','',name),element('p','',incognito?'This chat is temporary. Messages still go to the AI provider when you send.':guestMode?'Try Echo with a limited number of messages. Guest chats are not saved.':!canChat()?'Sign in or enter as guest.':brain?'Ask Echo anything. This desktop conversation stays in memory until you close it.':'What would you like to talk about? Your conversations are saved on this browser.'));log.append(w);}
    for(const t of turns){log.append(element('div','chatTime',new Date(t.created_at).toLocaleString([], {month:'short',day:'numeric',hour:'numeric',minute:'2-digit'})+' · '+modeName(t.mode)+' · '+moodName(t.mood)));bubble(t.prompt,'user',t.attachment);bubble(t.reply,'echo');}
    if(pending)bubble(pending,'user',pendingFile);controls();renderHistory();renderFile();log.scrollTop=log.scrollHeight;
  }
  function saveHistory(){
    if(!canSave()||!activeId||!turns.length)return;
    conversations=H.upsert(conversations,activeId,turns);
    let saved;try{saved=H.save(localStorage,H.key(account,companion),conversations);}catch{}
    if(!saved?.ok)setStatus('Reply received, but this browser could not save chat history.',true);
    else conversations=saved.items;
  }
  function endBrain(message=null,notify=true){
    if(!session&&!starting&&!busy)return;
    const previous=session;epoch++;session=null;starting=false;busy=false;controller?.abort();controller=null;if(!web||guestMode||incognito)turns=[];typing.hidden=true;input.value='';input.style.height='';removeFile();
    if(brain&&notify)Promise.resolve(brain.end(previous)).catch(()=>{});
    setStatus(message||idleStatus(),!!message);render();
  }
  function openPanel(){
    if(!panel.open){
      if(document.body?.classList.contains('dashboard')&&typeof panel.show==='function')panel.show();else panel.showModal();
    }
    init();if(ready&&!$('chatConversation').hidden)input.focus();
  }
  function ensureChat(){openPanel();if($('chatConversation').hidden)$('workspaceToggle').click();}
  function switchConversation(id){
    if(!ready)return;
    endBrain();removeFile();input.value='';input.style.height='';const found=incognito?null:conversations.find(c=>c.id===id);
    activeId=found?.id||null;turns=found?[...found.turns]:[];
    setStatus(idleStatus());ensureChat();render();
  }
  function newConversation(){switchConversation(null);}
  function deleteConversation(){
    if(!turns.length||busy||starting)return;
    if(!web||guestMode||incognito){if(session&&window.confirm('End and clear this AI conversation?'))endBrain();return;}
    if(!window.confirm('Delete this conversation from this browser?'))return;
    const id=activeId;endBrain();conversations=conversations.filter(c=>c.id!==id);activeId=null;turns=[];
    let saved;try{if(canSave())saved=H.save(localStorage,H.key(account,companion),conversations);}catch{}
    removeFile();input.value='';setStatus(saved?.ok?'Conversation deleted.':'History could not be updated on this browser.',!saved?.ok);render();
  }
  function setIncognito(value){
    value=!!value;if(value===incognito)return incognito;
    endBrain();epoch++;removeFile();input.value='';input.style.height='';turns=[];activeId=null;
    incognito=value;conversations=[];
    if(canSave()){
      try{conversations=H.load(localStorage,H.key(account,companion));}catch{}
      if(conversations.length){activeId=conversations[0].id;turns=[...conversations[0].turns];}
    }
    // PDF/session and draft contexts must not survive a privacy mode switch.
    window.closePDFTeacher?.();
    setStatus(idleStatus());render();
    return incognito;
  }
  const hasGuestFlag=()=>{try{return sessionStorage.getItem('square-guest')==='1';}catch{return false;}};
  function addScript(src){return new Promise((resolve,reject)=>{const s=document.createElement('script');s.src=src;s.onload=resolve;s.onerror=reject;document.head.append(s);});}
  function setAccount(user){
    const next=user?.id||null;if(ready&&next===account)return;
    endBrain();removeFile();turns=[];conversations=[];activeId=null;input.value='';
    window.closePDFTeacher?.();account=next;if(next)guestMode=false;ready=true;
    if(canSave()){try{conversations=H.load(localStorage,H.key(account,companion));}catch{}}
    if(conversations.length){activeId=conversations[0].id;turns=[...conversations[0].turns];}
    setStatus(idleStatus());render();
  }
  async function init(){
    if(initialized)return;initialized=true;render();
    try{
      if(hasGuestFlag()){guestMode=web;setAccount(null);return;}
      await addScript('config.js');await addScript('vendor/supabase.js');
      const c=window.SQUARE_CONFIG;sb=window.supabase.createClient(c.url,c.key,{auth:{persistSession:true,autoRefreshToken:true,detectSessionInUrl:false}});
      sb.auth.onAuthStateChange((event,s)=>{if(['SIGNED_IN','SIGNED_OUT','USER_UPDATED'].includes(event))setTimeout(()=>setAccount(s?.user),0);});
      const {data,error}=await sb.auth.getSession();if(error)throw error;setAccount(data.session?.user);
    }catch{setAccount(null);if(!brain)setStatus('Account unavailable. Sign in and try again.',true);}
  }
  async function startBrain(){
    if(!ready||busy||starting||session||!canChat())return false;
    const token=++epoch;starting=true;setStatus('Waiting for AI consent…');controls();
    try{
      let result;
      if(brain)result=await brain.start();
      else {
        if(!window.confirm(incognito?'Send this temporary message and its recent context to Groq? Echo will not save this chat or attachments on this browser. Provider handling and applicable quotas still apply.':guestMode?'Send your message and recent temporary context to Groq? Guest chats are not saved, and strict daily limits apply. No camera images or microphone recordings are sent.':'Send your message, recent saved turns, selected mode and mood, and any attached text to Groq? Completed chats and attached text excerpts are saved locally in this browser under this SQUARE account. No camera images or microphone recordings are sent to Groq.')){setStatus('AI session not started.');return false;}
        result={ok:true,id:'web-session'};
      }
      if(token!==epoch||!panel.open||$('chatConversation').hidden){if(brain&&result?.ok)await brain.end(result.id);return false;}
      if(!result?.ok||typeof result.id!=='string'){setStatus(result?.text||'AI session could not start.',true);return false;}
      session=result.id;setStatus(activeStatus());render();return true;
    }catch{if(token===epoch)setStatus('AI session could not start. Try again.',true);return false;}
    finally{if(token===epoch){starting=false;controls();}}
  }
  async function askWeb(request){
    const signal=controller.signal;
    if(guestMode){
      let total=0;const history=[];
      for(const t of turns.slice(-3).reverse()){
        const row={prompt:t.prompt.slice(0,800),reply:t.reply.slice(0,1600)};
        if(total+row.prompt.length+row.reply.length>2400)break;
        history.unshift(row);total+=row.prompt.length+row.reply.length;
      }
      const result=await fetch('/api/guest-chat',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({...request,history}),signal});
      if(!result.headers.get('content-type')?.includes('application/json'))return {ok:false,text:'Guest AI is not available here yet.'};
      return await result.json();
    }
    const {data,error}=await sb.auth.getSession();
    const access=data?.session?.access_token;
    if(error||!access||data.session.user.id!==account)return {ok:false,text:'Sign in again to use Groq.'};
    const history=H.recent(turns);
    const result=await fetch('/api/chat',{method:'POST',headers:{'Content-Type':'application/json',Authorization:'Bearer '+access},body:JSON.stringify({...request,history}),signal});
    if(!result.headers.get('content-type')?.includes('application/json'))return {ok:false,text:'The Groq server is not deployed here. Open the Vercel version.'};
    return await result.json();
  }
  async function submit(prompt){
    prompt=String(prompt).trim().slice(0,guestMode?800:2000);
    if(!prompt||!ready||busy||starting||readingFile||!canChat())return;
    const file=canSave()?attachment:null;
    if(!session&&!(await startBrain())){input.value=prompt;controls();return;}
    const id=session,token=epoch,request={text:prompt,mode:mode(),mood:mood()};
    if(file)request.attachment=file;
    input.value='';input.style.height='';busy=true;typing.hidden=false;
    if(!brain)controller=new AbortController();
    setStatus('Groq · replying…');render(prompt,file);
    try{
      const result=brain?await brain.ask(id,request):await askWeb(request);
      if(token!==epoch||id!==session)return;
      if(guestMode&&Number.isInteger(result?.remaining))guestRemaining=result.remaining;
      if(result?.reset){endBrain(result.text||'AI session ended.',false);input.value=prompt;return;}
      if(!result?.ok||typeof result.text!=='string'||!result.text.trim()){input.value=prompt;setStatus(result?.text||'AI could not answer. Try again.',true);return;}
      const turn={prompt,reply:result.text,mode:request.mode,mood:request.mood,created_at:new Date().toISOString()};if(file)turn.attachment=file;
      turns.push(turn);turns=turns.slice(-60);removeFile();setStatus(activeStatus());
      if(canSave()){activeId=activeId||crypto.randomUUID();saveHistory();}
    }catch{if(token===epoch){input.value=prompt;setStatus('AI connection failed. Try again.',true);}}
    finally{if(token===epoch){busy=false;controller=null;typing.hidden=true;render();if(panel.open&&!$('chatConversation').hidden)input.focus();}}
  }
  if(fileButton&&fileInput){
    fileInput.accept='.txt,.md,.csv,.tsv,.json,.xml,.yaml,.yml,.log,.html,.css,.js,.ts,.py,.java,.c,.cpp,.sql';
    fileButton.onclick=()=>fileInput.click();fileRemove.onclick=removeFile;
    fileInput.onchange=async()=>{
      const file=fileInput.files?.[0];if(!file)return;
      const token=++fileEpoch;fileInput.value='';
      if(!/\.(txt|md|csv|tsv|json|xml|yaml|yml|log|html|css|js|ts|py|java|c|cpp|sql)$/i.test(file.name)||file.size>65536){setStatus('Choose a supported text file under 64 KB. PDFs and images are not supported in this chat.',true);return;}
      readingFile=true;controls();
      try{
        const content=await file.text();
        if(token!==fileEpoch||!panel.open||!canSave())return;
        const next=H.attachment({name:file.name,text:content});if(!next){setStatus('This file has no readable text.',true);return;}
        attachment=next;renderFile();setStatus(content.length>H.MAX_FILE?'Attached the first '+H.MAX_FILE+' characters. Review before sending.':'File text will be sent and saved only when you send a message.');input.focus();
      }catch{if(token===fileEpoch)setStatus('Could not read this file.',true);}
      finally{if(token===fileEpoch){readingFile=false;controls();}}
    };
  }
  brainToggle.onclick=()=>session?endBrain():startBrain();
  brainCancel.onclick=()=>endBrain(canSave()?'AI request cancelled. Saved chats kept.':'AI session cancelled; temporary context cleared.');
  brain?.onReset(data=>{if(session&&data?.id===session)endBrain(data.message||'AI session ended.',false);});
  $('workspaceToggle').addEventListener('click',()=>{endBrain();removeFile();});
  document.addEventListener('visibilitychange',()=>{if(document.hidden)endBrain();});
  toggle.onclick=openPanel;
  $('chatClose').onclick=()=>panel.close();panel.addEventListener('close',()=>{endBrain();if(incognito){turns=[];activeId=null;input.value='';render();}removeFile();if(document.getElementById('startChat'))$('startChat').focus();else if(document.getElementById('sideChat'))$('sideChat').focus();else toggle.focus();});
  input.addEventListener('input',()=>{input.style.height='auto';input.style.height=Math.max(42,Math.min(input.scrollHeight,112))+'px';controls();});
  input.addEventListener('keydown',e=>{if(e.key==='Enter'&&!e.shiftKey&&!e.isComposing){e.preventDefault();submit(input.value);}});
  $('chatForm').onsubmit=e=>{e.preventDefault();submit(input.value);};
  document.querySelectorAll('[data-chat-prompt]').forEach(b=>b.onclick=()=>submit(b.dataset.chatPrompt));
  clear.onclick=deleteConversation;
  window.EchoChatWorkspace={open:ensureChat,newConversation,setIncognito,isIncognito:()=>incognito,attachHistory(list,button,note){historyList=list;newChatButton=button;historyNote=note;button.onclick=newConversation;renderHistory();controls();}};
  controls();
})();

