// One mode selection for the scene, Chat and Workspace. Mood is a separate layer.
(function(root,factory){const api=factory();if(typeof module==='object'&&module.exports)module.exports=api;else root.EchoModes=api;})(typeof window!=='undefined'?window:globalThis,()=>{
  'use strict';
  const definitions=Object.freeze({
    friendly:Object.freeze({label:'Friendly',hint:'Warm, casual conversation',expression:7,suggestions:[['Hey Echo!','Say hello'],['I need some motivation','Motivate me'],['What can you do?','What can you do?']]}),
    teacher:Object.freeze({label:'Teacher',hint:'Simple explanations and quick checks',expression:12,suggestions:[['Teach me something new','Teach me'],['Give me a short quiz','Quiz me'],['I need some motivation','Study motivation']]}),
    pa:Object.freeze({label:'PA',hint:'Brief, practical help and next actions',expression:16,suggestions:[['Help me make a plan','Make a plan'],['Help me prioritize my tasks','Prioritize tasks'],['What can you do?','Capabilities']]}),
    opponent:Object.freeze({label:'Opponent',hint:'Friendly debate and playful challenges',expression:18,suggestions:[['Challenge my idea','Debate me'],['Play a word game with me','Word game'],['I need some motivation','Motivate me']]})
  });
  function parse(value){
    if(typeof value!=='string')return null;
    const id=value.trim().toLowerCase();
    return Object.hasOwn(definitions,id)?id:null;
  }
  function createState(initial='friendly'){
    let current=parse(initial)||'friendly';
    const listeners=new Set();
    function get(){return current;}
    function set(value){
      const next=parse(value);if(!next)return false;
      if(next===current)return true;
      current=next;for(const notify of listeners)notify(current,definitions[current]);return true;
    }
    function subscribe(notify){listeners.add(notify);notify(current,definitions[current]);return()=>listeners.delete(notify);}
    function bind(select){
      const onChange=()=>{if(!set(select.value))select.value=current;};
      select.addEventListener('change',onChange);
      const unsubscribe=subscribe(id=>{select.value=id;});
      return()=>{select.removeEventListener('change',onChange);unsubscribe();};
    }
    return {get,set,subscribe,bind};
  }
  // Legacy fixtures may have only the original scene select; normalize its label.
  function current(state,sceneValue){return parse(state?.get?.())||parse(sceneValue)||'friendly';}
  return {definitions,parse,createState,current};
});
