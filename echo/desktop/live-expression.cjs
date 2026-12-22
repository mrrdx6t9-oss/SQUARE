'use strict';
const {spawn}=require('node:child_process');
const path=require('node:path');
const {choosePython}=require('./legacy.cjs');
const labels=new Set(['angry','disgust','fear','happy','neutral','sad','surprise','unsure','no-face','multiple']);

// One private pipe per modal. No frame, path, free text or identifier from a renderer.
function createLive({launch=spawn,schedule=setTimeout,clear=clearTimeout}={}){
  let current=null;
  function start(root,valid,display,released,smooth=false){
    if(current||!valid())return false;
    const python=choosePython(root);
    let child;
    try{
      child=launch(python.command,[...python.prefix,'-I','-B','-u',path.join(root,'eyes','live_expression.py'),...(smooth?['--smooth']:[])],
        {cwd:root,shell:false,windowsHide:true,stdio:['pipe','pipe','ignore']});
    }catch{return false;}
    const state=current={child};
    let closed=false,ready=false,buf='',bytes=0,count=0,guard,force;
    function timeout(ms){
      clear(guard);
      guard=schedule(()=>end(true),ms);
    }
    function end(failed=false){
      if(closed)return;
      closed=true;clear(guard);buf='';
      try{child.stdin.end();}catch{}
      // EOF permits normal release. Also stop a hung launcher or driver.
      force=schedule(()=>{if(current===state)child.kill('SIGKILL');},800);
      if(failed&&valid())display('unavailable');
    }
    state.end=end;
    timeout(10000);
    child.once('close',()=>{
      if(current!==state)return;
      end(true);clear(force);current=null;released();
    });
    for(const stream of [child,child.stdin,child.stdout])stream.on('error',()=>end(true));
    child.stdout.on('data',chunk=>{
      if(closed||current!==state)return;
      if(!valid())return end();
      bytes+=chunk.length;
      if(bytes>2048||chunk.length>128)return end(true);
      buf+=chunk.toString('utf8');
      while(buf.includes('\n')){
        const i=buf.indexOf('\n'),value=buf.slice(0,i).replace(/\r$/,'');
        buf=buf.slice(i+1);
        if(!ready){
          if(value!=='ready')return end(true);
          ready=true;display('opening');
          if(closed||!valid())return end();
          child.stdin.write('G');
        }else{
          const allowed=smooth?['no-face','multiple','unsure','sampling','chill','caring','playful'].includes(value):labels.has(value);
          if(!allowed||++count>120)return end(true);
          display(value);
          if(closed)return;
        }
        timeout(4000);
      }
      if(buf.length>16)end(true);
    });
    return true;
  }
  return {start,busy:()=>!!current,stop:()=>current?.end()};
}
module.exports={createLive};
