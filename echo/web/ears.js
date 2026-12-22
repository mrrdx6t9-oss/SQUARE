(()=>{
  'use strict';
  // The browser never requests microphone access. Native Windows handles one phrase.
  if(location.protocol!=='square:'||new URLSearchParams(location.search).has('companion')||!window.squareEars)return;
  const $=id=>document.getElementById(id),native=window.squareEars,panel=$('echoChat');
  const targets=[
    {button:$('chatMic'),input:$('chatInput'),status:$('chatEarsStatus'),section:$('chatConversation'),label:'Dictate message with Ears'},
    {button:$('workspaceMic'),input:$('workspaceInput'),status:$('workspaceEarsStatus'),section:$('workspacePanel'),label:'Dictate Workspace input with Ears'}
  ];
  let supported=false,active=null,generation=0,blocked=false;
  const usable=t=>supported&&panel.open&&!t.section.hidden&&!t.input.hidden&&!t.input.disabled&&!document.hidden;
  function controls(){
    for(const t of targets){
      t.button.hidden=!supported||t.input.hidden;
      t.button.disabled=blocked||!usable(t)||(!!active&&active!==t);
      t.button.setAttribute('aria-pressed',String(active===t));
      t.button.setAttribute('aria-label',active===t?'Cancel Ears dictation':t.label);
      if(t===targets[1])t.button.textContent=active===t?'Cancel dictation':'Dictate with Ears';
    }
  }
  function show(t,text,error=false,listening=false){
    t.status.textContent=text;t.status.hidden=!text;t.status.classList.toggle('error',error);t.status.classList.toggle('listening',listening);
  }
  function cancel(){
    if(!active)return;
    const target=active;generation++;active=null;
    show(target,'Voice input cancelled.');controls();
    native.cancel().catch(()=>{});
  }
  async function begin(t){
    if(active===t){cancel();return;}
    if(active||!usable(t)||blocked)return;
    const token=++generation;active=t;show(t,'Confirm microphone use in the native dialog.');controls();
    try{
      const result=await native.start();
      if(token!==generation)return;
      if(result?.ok&&typeof result.text==='string'&&usable(t)){
        const existing=t.input.value;const join=existing&&!/\s$/.test(existing)?' ':'';
        t.input.value=(existing+join+result.text).slice(0,2000);
        t.input.dispatchEvent(new Event('input',{bubbles:true}));
        show(t,'Transcribed. Review and edit the text before sending.');
        t.input.focus();
      }else{
        if(result?.status==='blocked')blocked=true;
        show(t,result?.message||'Could not use Ears. You can still type.',true);
      }
    }catch{if(token===generation)show(t,'Could not use Ears. You can still type.',true);}
    finally{if(token===generation){active=null;controls();}}
  }
  native.onState(state=>{
    if(state==='blocked')blocked=true;
    if(!active){controls();return;}
    if(state==='starting')show(active,'Starting the local speech recognizer…');
    if(state==='listening')show(active,'Listening for one short phrase…',false,true);
    if(state==='stopping')show(active,'Stopping microphone…');
    controls();
  });
  for(const t of targets)t.button.onclick=()=>begin(t);
  const monitor=new MutationObserver(()=>{if(active&&!usable(active))cancel();controls();});
  monitor.observe(panel,{attributes:true,attributeFilter:['open']});
  for(const t of targets){monitor.observe(t.section,{attributes:true,attributeFilter:['hidden']});monitor.observe(t.input,{attributes:true,attributeFilter:['hidden','disabled']});}
  panel.addEventListener('close',()=>{cancel();for(const t of targets)show(t,'');controls();});
  document.addEventListener('visibilitychange',()=>{if(document.hidden)cancel();controls();});
  native.status().then(s=>{supported=!!s?.supported;blocked=!!s?.blocked;controls();}).catch(()=>{});
})();
