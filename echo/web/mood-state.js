// Canonical five mood IDs; the role/mode and conversation are independent.
(function(root,factory){const api=factory();if(typeof module==='object'&&module.exports)module.exports=api;else root.EchoMoods=api;})(typeof window!=='undefined'?window:globalThis,()=>{
  'use strict';
  const ids=Object.freeze(['chill','caring','playful','sleepy','hyper']);
  const labels=Object.freeze({chill:'Chill',caring:'Caring',playful:'Playful',sleepy:'Sleepy',hyper:'Hyper'});
  const sources=['manual','clock','eyes'];
  function parse(value){if(typeof value!=='string')return null;const id=value.trim().toLowerCase();return ids.includes(id)?id:null;}
  // Matches brain/moods.py mood_for_time, in the device's local time.
  function forTime(date=new Date()){
    const h=date.getHours();return h>=5&&h<12?'chill':h>=12&&h<17?'hyper':h>=17&&h<22?'playful':'sleepy';
  }
  function createState(initial='chill'){
    let mood=parse(initial)||'chill',source='manual',pending=null,note='';const listeners=new Set();
    const get=()=>mood;
    const snapshot=()=>({mood,source,pending:pending?{...pending}:null,note});
    function emit(){for(const fn of listeners)fn(snapshot());}
    function subscribe(fn){listeners.add(fn);fn(snapshot());return()=>listeners.delete(fn);}
    function manual(value){
      const next=parse(value);if(!next)return false;
      mood=next;source='manual';pending=null;note='';emit();return true;
    }
    function setSource(value,now=new Date()){
      if(!sources.includes(value))return false;
      if(value===source)return true;
      source=value;pending=null;note='';
      if(source==='clock')mood=forTime(now);
      if(source==='eyes')note='Waiting for a new expression check.';
      emit();return true;
    }
    function tick(now=new Date()){
      if(source==='clock'){const next=forTime(now);if(next!==mood){mood=next;emit();}}
    }
    function eyes(event){
      if(source!=='eyes'||!event||typeof event.id!=='string'||!event.id)return false;
      if(event.phase==='start'){
        pending={id:event.id,requested:event.requested===true};note='Checking expression locally…';emit();return true;
      }
      if(event.phase!=='end'||pending?.id!==event.id)return false;
      pending=null;
      if(['chill','caring','playful'].includes(event.mood)){
        mood=event.mood;note='Local expression cue applied.';
      }else note=event.cancelled===true?'Expression check cancelled. Mood unchanged.':'No usable expression cue. Mood unchanged.';
      emit();return true;
    }
    function adapt(value){
      if(source!=='eyes'||pending||!['chill','caring','playful'].includes(value))return false;
      mood=value;note='Stable local cue applied.';emit();return true;
    }
    function unavailable(message){
      if(source==='eyes'&&!pending){note=message;emit();}
    }
    return {get,snapshot,subscribe,manual,setSource,tick,eyes,adapt,unavailable};
  }
  function current(state,world){
    return parse(state?.get?.())||parse(String(world||'').split(' · ')[0])||'chill';
  }
  return {ids,labels,parse,forTime,createState,current};
});
