'use strict';
const {ipcRenderer}=require('electron');
window.addEventListener('DOMContentLoaded',()=>{
  const estimate=document.querySelector('#estimate'),status=document.querySelector('#status');
  const stop=()=>window.close();
  document.querySelector('#stop').onclick=stop;
  window.addEventListener('keydown',e=>{if(e.key==='Escape')stop();});
  const states={sampling:'Gathering evidence…','no-face':'No face',multiple:'One person only',unsure:'Unsure'};
  ipcRenderer.on('live-label',(_,label)=>{
    const active=label!=='opening'&&label!=='unavailable';
    status.classList.toggle('live',active);
    status.textContent=active?'Camera on':label==='opening'?'Opening camera…':'Unavailable · stopping. Check Python, model and camera access.';
    estimate.textContent=active?(states[label]||label):'—';
  });
});
