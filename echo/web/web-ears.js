(() => {
  'use strict';
  if(!['http:','https:'].includes(location.protocol)||new URLSearchParams(location.search).has('companion'))return;
  const $=id=>document.getElementById(id),button=$('chatMic'),input=$('chatInput'),panel=$('echoChat'),section=$('chatConversation'),status=$('chatEarsStatus');
  const Recognition=window.SpeechRecognition||window.webkitSpeechRecognition;
  let active=null,consented=false,generation=0;
  button.hidden=false;
  function show(text,error=false,listening=false){status.textContent=text;status.hidden=!text;status.classList.toggle('error',error);status.classList.toggle('listening',listening);}
  function usable(){return panel.open&&!section.hidden&&!input.disabled&&!document.hidden;}
  function controls(){
    button.disabled=!Recognition||!usable();
    button.setAttribute('aria-pressed',String(!!active));button.setAttribute('aria-label',active?'Stop Ears dictation':'Dictate with Ears');
    button.title=Recognition?'Dictate an editable message with Ears':'Speech recognition is not supported by this browser';
  }
  function cancel(){if(!active)return;const r=active;active=null;generation++;try{r.abort();}catch{}show('Dictation stopped.');controls();}
  button.onclick=()=>{
    if(active){cancel();return;}
    if(!Recognition||!usable())return;
    if(!consented){if(!window.confirm('Use your microphone for browser speech recognition? Your browser may process audio through its speech service. Echo will insert the transcript for you to review; it will not send automatically.'))return;consented=true;}
    const token=++generation;
    try{
      const r=new Recognition();active=r;r.continuous=false;r.interimResults=false;r.lang=navigator.language||'en-US';
      r.onstart=()=>{if(token===generation)show('Listening…',false,true);};
      r.onresult=e=>{
        if(token!==generation||!usable())return;
        const result=Array.from(e.results).map(x=>x[0]?.transcript||'').join(' ').trim();
        if(!result)return;
        input.value=(input.value+(input.value&&!/\s$/.test(input.value)?' ':'')+result).slice(0,2000);input.dispatchEvent(new Event('input',{bubbles:true}));show('Transcribed. Review and send when ready.');input.focus();
      };
      r.onerror=e=>{if(token===generation&&e.error!=='aborted')show('Ears could not transcribe. Check microphone permission or type instead.',true);};
      r.onend=()=>{if(token===generation){active=null;controls();if(status.classList.contains('listening'))show('Listening ended. Try again if needed.');}};
      show('Requesting microphone access…');controls();r.start();
    }catch{active=null;show('Ears is unavailable. You can still type.',true);controls();}
  };
  const monitor=new MutationObserver(()=>{if(active&&!usable())cancel();controls();});
  monitor.observe(panel,{attributes:true,attributeFilter:['open']});monitor.observe(section,{attributes:true,attributeFilter:['hidden']});monitor.observe(input,{attributes:true,attributeFilter:['disabled']});
  panel.addEventListener('close',()=>{cancel();show('');});
  document.addEventListener('visibilitychange',()=>{if(document.hidden)cancel();controls();});
  window.addEventListener('pagehide',cancel);controls();
})();
