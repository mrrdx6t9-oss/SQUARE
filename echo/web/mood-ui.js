// Full Echo mood controls. Eyes is a bounded native capture, never browser camera access.
(function(root,factory){const api=factory();if(typeof module==='object'&&module.exports)module.exports=api;else root.EchoMoodUI=api;})(typeof window!=='undefined'?window:globalThis,()=>{
  'use strict';
  function bind({state,mood,source,hint,sample,native}){
    let starting=false,disposed=false,intent=0;
    const refresh=()=>{
      const s=state.snapshot();
      mood.value=s.mood;source.value=s.source;
      hint.textContent=s.source==='manual'?'Manual · overrides automatic cues.':s.source==='clock'?'Auto · follows your device clock.':(s.note||'Approximate expression cues.')+' Only the mood label is used in AI Chat.';
      sample.hidden=s.source!=='eyes'||!native;
      sample.disabled=starting||!!(s.pending&&!s.pending.requested);
      sample.textContent=s.pending?.requested?'Cancel Eyes':'Sample Eyes';
    };
    const ignore=()=>{};
    function cancelOwned(s){if(native&&s.pending?.requested)Promise.resolve(native.cancel(s.pending.id)).catch(ignore);}
    function setManual(value){const old=state.snapshot();if(state.manual(value)){intent++;cancelOwned(old);}}
    mood.onchange=()=>setManual(mood.value);
    source.onchange=()=>{
      const old=state.snapshot();
      if(source.value==='eyes'&&!native){refresh();return;}
      if(state.setSource(source.value)&&old.source==='eyes'&&source.value!=='eyes'){intent++;cancelOwned(old);}
    };
    sample.onclick=async()=>{
      const s=state.snapshot();if(!native||s.source!=='eyes'||starting)return;
      if(s.pending?.requested){cancelSample();return;}
      if(s.pending)return;
      const token=++intent;starting=true;refresh();
      try{
        const r=await native.sample();
        if(disposed||token!==intent||state.snapshot().source!=='eyes'){if(r?.ok)await native.cancel(r.id);return;}
        if(!r?.ok)state.unavailable(r?.text||'Eyes unavailable. Mood unchanged.');
      }catch{if(!disposed)state.unavailable('Eyes unavailable. Mood unchanged.');}
      finally{starting=false;if(!disposed)refresh();}
    };
    const off=state.subscribe(refresh);
    const unsubscribe=native?.onState(event=>{if(!disposed)state.eyes(event);});
    function cancelSample(){intent++;cancelOwned(state.snapshot());}
    function dispose(){disposed=true;cancelSample();off();if(typeof unsubscribe==='function')unsubscribe();}
    return {setManual,cancelSample,dispose};
  }
  return {bind};
});
