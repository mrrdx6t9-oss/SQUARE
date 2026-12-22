(() => {
  'use strict';
  if(new URLSearchParams(location.search).has('companion'))return;
  const $=id=>document.getElementById(id),panel=$('echoChat'),log=$('chatLog'),input=$('chatInput'),send=$('chatSend'),clear=$('chatClear'),toggle=$('chatToggle'),status=$('chatStatus'),typing=$('chatTyping');
  const companion=new URLSearchParams(location.search).get('echo')==='girl'?'girl':'boy';
  const name='Echo '+(companion==='girl'?'Girl':'Boy'),avatar=companion+'.webp';
  const brain=location.protocol==='square:'?window.squareBrain:null;
  const brainToggle=$('brainToggle'),brainCancel=$('brainCancel'),brainNotice=$('brainNotice');
  const mode=()=>window.EchoModeState?.get()||'friendly',mood=()=>window.EchoMoodState?.get()||'chill';
  const modeName=id=>window.EchoModes?.definitions[id]?.label||id;
  const moodName=id=>window.EchoMoods?.labels[id]||id;
  let sb=null,account=null,ready=false,initialized=false,session=null,turns=[],epoch=0,starting=false,busy=false,controller=null;
  $('brainControls').hidden=false;
  $('chatAvatar').src=avatar;$('chatName').textContent=name;
  function setStatus(text,error=false){status.textContent=text;status.classList.toggle('error',error);}
  const idleStatus=()=>brain?'Groq AI · start a private session':account?'Groq AI · start a private session':'Sign in to use Groq AI on the web.';
  const updateTheme=()=>{$('chatWorld').textContent=document.documentElement.dataset.chatWorld||'Chill';};
  window.addEventListener('square-chat-theme',updateTheme);updateTheme();
  window.EchoModeState?.subscribe((id,definition)=>{const buttons=[...document.querySelectorAll('[data-chat-prompt]')];definition.suggestions.forEach(([prompt,label],i)=>{if(buttons[i]){buttons[i].dataset.chatPrompt=prompt;buttons[i].textContent=label;}});});
  function controls(){
    const blocked=!ready||starting||busy||(!brain&&!account);
    input.disabled=blocked;send.disabled=blocked||!input.value.trim();
    clear.disabled=blocked||!turns.length;
    document.querySelectorAll('[data-chat-prompt]').forEach(b=>b.disabled=blocked);
    brainToggle.disabled=blocked;brainToggle.textContent=session?'End AI session':'Start AI chat';
    brainToggle.setAttribute('aria-pressed',String(!!session));brainCancel.hidden=!starting&&!busy;
    brainNotice.textContent=session?'Groq · memory only · recent conversation':'Groq · explicit consent';
  }
  function element(tag,cls,text){const el=document.createElement(tag);if(cls)el.className=cls;if(text!==undefined)el.textContent=text;return el;}
  function bubble(message,role){const row=element('div','chatRow '+role);if(role==='echo'){const img=element('img');img.src=avatar;img.alt='';row.append(img);}row.append(element('div','chatBubble',message));log.append(row);}
  function render(pending=null){
    log.replaceChildren();
    if(!turns.length&&!pending&&ready){const w=element('div','chatGreeting'),img=element('img');img.src=avatar;img.alt='';w.append(img,element('h3','',name),element('p','',!brain&&!account?'Sign in to use AI chat. You can still explore Echo’s world as a guest.':'Ask Echo anything. Chat uses Groq, and this conversation stays in memory until you close it.'));log.append(w);}
    for(const t of turns){log.append(element('div','chatTime',new Date(t.created_at).toLocaleString([], {month:'short',day:'numeric',hour:'numeric',minute:'2-digit'})+' · '+modeName(t.mode)+' · '+moodName(t.mood)));bubble(t.prompt,'user');bubble(t.reply,'echo');}
    if(pending)bubble(pending,'user');controls();log.scrollTop=log.scrollHeight;
  }
  function endBrain(message=null,notify=true){
    if(!session&&!starting&&!busy)return;
    const previous=session;epoch++;session=null;starting=false;busy=false;controller?.abort();controller=null;turns=[];typing.hidden=true;input.value='';input.style.height='';
    if(brain&&notify)Promise.resolve(brain.end(previous)).catch(()=>{});
    setStatus(message||idleStatus(),!!message);render();
  }
  const hasGuestFlag=()=>{try{return sessionStorage.getItem('square-guest')==='1';}catch{return false;}};
  function addScript(src){return new Promise((resolve,reject)=>{const s=document.createElement('script');s.src=src;s.onload=resolve;s.onerror=reject;document.head.append(s);});}
  function setAccount(user){const next=user?.id||null;if(ready&&next===account)return;endBrain();window.closePDFTeacher?.();account=next;ready=true;setStatus(idleStatus());render();}
  async function init(){
    if(initialized)return;initialized=true;render();
    try{
      if(hasGuestFlag()){setAccount(null);return;}
      await addScript('config.js');await addScript('vendor/supabase.js');
      const c=window.SQUARE_CONFIG;sb=window.supabase.createClient(c.url,c.key,{auth:{persistSession:true,autoRefreshToken:true,detectSessionInUrl:false}});
      sb.auth.onAuthStateChange((event,s)=>{if(['SIGNED_IN','SIGNED_OUT','USER_UPDATED'].includes(event))setTimeout(()=>setAccount(s?.user),0);});
      const {data,error}=await sb.auth.getSession();if(error)throw error;setAccount(data.session?.user);
    }catch{setAccount(null);if(!brain)setStatus('Account unavailable. Sign in and try again.',true);}
  }
  async function startBrain(){
    if(!ready||busy||starting||session||(!brain&&!account))return false;
    const token=++epoch;starting=true;setStatus('Waiting for AI consent…');controls();
    try{
      let result;
      if(brain)result=await brain.start();
      else {
        if(!window.confirm('Send your messages, recent chat context, selected mode and mood to Groq? Chat is kept in memory only. No camera images, Vault or files are sent.')){setStatus('AI session not started.');return false;}
        result={ok:true,id:'web-session'};
      }
      if(token!==epoch||!panel.open||$('chatConversation').hidden){if(brain&&result?.ok)await brain.end(result.id);return false;}
      if(!result?.ok||typeof result.id!=='string'){setStatus(result?.text||'AI session could not start.',true);return false;}
      session=result.id;setStatus('Groq AI · memory only');render();return true;
    }catch{if(token===epoch)setStatus('AI session could not start. Try again.',true);return false;}
    finally{if(token===epoch){starting=false;controls();}}
  }
  async function askWeb(request){
    const {data,error}=await sb.auth.getSession();
    const access=data?.session?.access_token;
    if(error||!access||data.session.user.id!==account)return {ok:false,text:'Sign in again to use Groq.'};
    const history=[];let total=0;
    for(const turn of turns.slice(-8).reverse()){const size=turn.prompt.length+turn.reply.length;if(total+size>12000)break;history.unshift({prompt:turn.prompt,reply:turn.reply});total+=size;}
    const signal=controller.signal;
    const result=await fetch('/api/chat',{method:'POST',headers:{'Content-Type':'application/json',Authorization:'Bearer '+access},body:JSON.stringify({...request,history}),signal});
    if(!result.headers.get('content-type')?.includes('application/json'))return {ok:false,text:'The Groq server is not deployed here. Open the Vercel version.'};
    return await result.json();
  }
  async function submit(prompt){
    prompt=String(prompt).trim().slice(0,2000);
    if(!prompt||!ready||busy||starting||(!brain&&!account))return;
    if(!session&&!(await startBrain())){input.value=prompt;controls();return;}
    const id=session,token=epoch,request={text:prompt,mode:mode(),mood:mood()};
    input.value='';input.style.height='';busy=true;typing.hidden=false;
    if(!brain)controller=new AbortController();
    setStatus('Groq · replying…');render(prompt);
    try{
      const result=brain?await brain.ask(id,request):await askWeb(request);
      if(token!==epoch||id!==session)return;
      if(result?.reset){endBrain(result.text||'AI session ended.',false);input.value=prompt;return;}
      if(!result?.ok||typeof result.text!=='string'||!result.text.trim()){input.value=prompt;setStatus(result?.text||'AI could not answer. Try again.',true);return;}
      turns.push({prompt,reply:result.text,mode:request.mode,mood:request.mood,created_at:new Date().toISOString()});turns=turns.slice(-100);setStatus('Groq AI · memory only');
    }catch{if(token===epoch){input.value=prompt;setStatus('AI connection failed. Try again.',true);}}
    finally{if(token===epoch){busy=false;controller=null;typing.hidden=true;render();if(panel.open&&!$('chatConversation').hidden)input.focus();}}
  }
  brainToggle.onclick=()=>session?endBrain():startBrain();
  brainCancel.onclick=()=>endBrain('AI session cancelled; local AI context cleared.');
  brain?.onReset(data=>{if(session&&data?.id===session)endBrain(data.message||'AI session ended.',false);});
  $('workspaceToggle').addEventListener('click',()=>endBrain());
  document.addEventListener('visibilitychange',()=>{if(document.hidden)endBrain();});
  toggle.onclick=()=>{if(panel.open)return;if(document.body?.classList.contains('dashboard')&&window.matchMedia?.('(min-width:651px)').matches&&typeof panel.show==='function')panel.show();else panel.showModal();init();if(ready&&!$('chatConversation').hidden)input.focus();};
  $('chatClose').onclick=()=>panel.close();panel.addEventListener('close',()=>{endBrain();if(document.getElementById('sideChat'))$('sideChat').focus();else toggle.focus();});
  input.addEventListener('input',()=>{input.style.height='auto';input.style.height=Math.min(input.scrollHeight,120)+'px';controls();});
  input.addEventListener('keydown',e=>{if(e.key==='Enter'&&!e.shiftKey&&!e.isComposing){e.preventDefault();submit(input.value);}});
  $('chatForm').onsubmit=e=>{e.preventDefault();submit(input.value);};
  document.querySelectorAll('[data-chat-prompt]').forEach(b=>b.onclick=()=>submit(b.dataset.chatPrompt));
  clear.onclick=()=>{if(session&&!busy&&window.confirm('End and clear this AI conversation?'))endBrain();};
  controls();
})();
