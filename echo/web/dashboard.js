(() => {
  'use strict';
  if (new URLSearchParams(location.search).has('companion')) return;
  const $=id=>document.getElementById(id), main=document.querySelector('main');
  const sidebar=document.createElement('nav');sidebar.id='squareSidebar';sidebar.setAttribute('aria-label','SQUARE workspace');
  sidebar.innerHTML=`<div class="sideTop"><span class="sideBrand">SQUARE</span><button id="sideCollapse" type="button" aria-label="Collapse sidebar" aria-expanded="true" title="Collapse sidebar">☷</button></div>
  <div class="sideNav">
    <button id="sideHome" type="button" title="Home"><span class="sideIcon" aria-hidden="true">⌂</span><span class="sideText">Home</span></button>
    <button id="sideNewChat" type="button" title="New chat"><span class="sideIcon" aria-hidden="true">＋</span><span class="sideText">New chat</span></button>
    <button id="sideChat" type="button" title="Chat with Echo"><span class="sideIcon" aria-hidden="true">◫</span><span class="sideText">Chat with Echo</span></button>
    <button id="sideEyes" type="button" title="Eyes" aria-expanded="false" aria-controls="sideEyesPane"><span class="sideIcon" aria-hidden="true">◉</span><span class="sideText">Eyes</span></button>
    <button id="sideTools" type="button" title="Workspace"><span class="sideIcon" aria-hidden="true">▦</span><span class="sideText">Workspace</span></button>
    <button id="sideAccount" type="button" title="Account and companion"><span class="sideIcon" aria-hidden="true">♙</span><span class="sideText">Account</span></button>
  </div>
  <section class="sideSection sideHistory"><div class="sideLabel">Chat history</div><div id="sideHistoryList" role="group" aria-label="Saved conversations"></div><p id="sideHistoryNote" class="historyNote">Loading chats…</p></section>
  <section class="eyesPane" id="sideEyesPane" hidden>
    <p id="sideEyesInfo">Eyes uses your camera only when requested. Expression cues are approximate, not a reading of your emotions.</p>
    <label class="sideLabel" for="sideMoodSource">Mood source</label>
    <select id="sideMoodSource"><option value="manual">Manual</option><option value="clock">Device clock</option><option value="eyes">Eyes</option></select>
    <button type="button" id="sideEyeSample" class="primary">Sample expression</button>
    <button type="button" id="sideEyeCheck">Camera check</button>
    <button type="button" id="sideEyeLive" hidden>Live expression (desktop)</button>
    <p id="sideEyesStatus" role="status">Camera off.</p>
  </section>
  <section class="sideSection"><label class="sideLabel" for="mode">Conversation mode</label><div id="sideModeSlot"></div></section>
  <section class="sideSection"><div class="sideLabel">Mood & world</div><div id="sideWorldSlot"></div><div id="sideToneSlot"></div></section>
  <section class="sideSection"><div class="sideLabel">Expression</div><div id="sideFaceSlot"></div></section>`;
  main.append(sidebar);
  for (const [slot,id] of [['sideModeSlot','mode'],['sideWorldSlot','worlds'],['sideToneSlot','tones'],['sideFaceSlot','faces']]) $(slot).append($(id));
  document.body.classList.add('dashboard');
  const collapse=$('sideCollapse'),pane=$('sideEyesPane'),eyesToggle=$('sideEyes'),source=$('sideMoodSource'),sample=$('sideEyeSample'),check=$('sideEyeCheck'),live=$('sideEyeLive'),status=$('sideEyesStatus');
  const native=location.protocol==='square:'&&window.squareEyes;
  const state=window.EchoMoodState;
  let collapsed=matchMedia('(max-width:650px)').matches, busy=false, epoch=0, camera=null;
  try {const saved=localStorage.getItem('square-sidebar-collapsed');if(saved!==null)collapsed=saved==='1';}catch{}
  function setCollapsed(value){collapsed=value;sidebar.classList.toggle('collapsed',value);collapse.setAttribute('aria-expanded',String(!value));collapse.setAttribute('aria-label',value?'Expand sidebar':'Collapse sidebar');collapse.title=value?'Expand sidebar':'Collapse sidebar';try{localStorage.setItem('square-sidebar-collapsed',value?'1':'0');}catch{}}
  setCollapsed(collapsed);
  collapse.onclick=()=>{if(!collapsed)stop();setCollapsed(!collapsed);};
  $('sideHome').onclick=()=>{if($('echoChat').open)$('echoChat').close();$('home').click();};
  $('sideChat').onclick=()=>window.EchoChatWorkspace.open();
  $('sideTools').onclick=()=>{$('chatToggle').click();if($('workspacePanel').hidden)$('workspaceToggle').click();};
  window.EchoChatWorkspace.attachHistory($('sideHistoryList'),$('sideNewChat'),$('sideHistoryNote'));
  $('enter').addEventListener('click',()=>window.EchoChatWorkspace.open());
  $('chatHistoryToggle').onclick=()=>{if($('echoChat').open)$('echoChat').close();setCollapsed(false);$('sideNewChat').focus();};
  $('sideAccount').onclick=()=>{location.href='index.html';};
  eyesToggle.onclick=()=>{if($('echoChat').open)$('echoChat').close();if(collapsed)setCollapsed(false);pane.hidden=!pane.hidden;eyesToggle.setAttribute('aria-expanded',String(!pane.hidden));if(pane.hidden)stop();};
  function stop(){epoch++;camera?.stop();if(native&&state.snapshot().pending?.requested)$('sampleEyes').click();busy=false;sample.textContent='Sample expression';check.disabled=false;status.textContent='Camera off.';}
  state.subscribe(s=>{source.value=s.source;if(!native&&busy&&s.source!=='eyes'&&camera)stop();if(native){sample.textContent=s.pending?.requested?'Cancel sample':'Sample expression';status.textContent=s.note||'Camera off.';}});
  source.onchange=()=>{const selected=source.value;stop();if(native){$('moodSource').value=selected;$('moodSource').dispatchEvent(new Event('change'));}else state.setSource(selected);};
  sample.onclick=async()=>{
    if(native){if(state.snapshot().source!=='eyes'){source.value='eyes';source.onchange();}$('sampleEyes').click();return;}
    if(busy){stop();return;}
    state.setSource('eyes');
    const id=++epoch;busy=true;check.disabled=true;sample.textContent='Cancel sample';status.textContent='Preparing local model…';
    try{
      camera=await import('./camera.js');if(id!==epoch)return;
      status.textContent='Checking expression locally…';
      const result=await camera.sample();if(id!==epoch)return;
      const cue=window.EchoFaceCue.classify(result.scores);
      if(cue&&state.snapshot().source==='eyes'){state.adapt(cue);status.textContent='Camera off · '+window.EchoMoods.labels[cue]+' cue applied.';}
      else status.textContent='Camera off · '+(result.reason||'No usable cue')+'. Mood unchanged.';
    }catch{if(id===epoch)status.textContent='Camera or local model unavailable. Mood unchanged.';}
    finally{if(id===epoch){busy=false;sample.textContent='Sample expression';check.disabled=false;}}
  };
  check.onclick=async()=>{
    if(native){$('faceCheck').click();status.textContent='Check the native camera diagnostic window.';return;}
    if(busy)return;
    const id=++epoch;busy=true;check.disabled=true;sample.textContent='Cancel check';status.textContent='Requesting camera access…';
    try{const stream=await navigator.mediaDevices.getUserMedia({video:true,audio:false});stream.getTracks().forEach(t=>t.stop());if(id===epoch)status.textContent='Camera access works · camera off.';}
    catch{if(id===epoch)status.textContent='Camera unavailable or permission denied.';}
    finally{if(id===epoch){busy=false;check.disabled=false;sample.textContent='Sample expression';}}
  };
  if(native){live.hidden=false;live.onclick=()=>{const button=$('nativeLiveExpression');if(button)button.click();else status.textContent='Live expression requires the updated desktop app.';};}
  document.addEventListener('visibilitychange',()=>{if(document.hidden)stop();});
  window.addEventListener('pagehide',stop);
  // Browser permission prompts can temporarily blur the window. Visibility loss, explicit cancel, and page exit stop capture.
  const composerEyes=$('chatEyes'),composerStatus=$('chatEyesStatus');
  function syncComposerEyes(){const active=busy||!!(native&&state.snapshot().pending?.requested);composerEyes.setAttribute('aria-pressed',String(active));composerEyes.title=active?'Cancel Eyes sample':'Sample expression locally with Eyes';composerStatus.textContent=status.textContent==='Camera off.'?'':status.textContent;}
  composerEyes.onclick=()=>{sample.click();syncComposerEyes();};
  const eyesMonitor=new MutationObserver(syncComposerEyes);eyesMonitor.observe(status,{childList:true,subtree:true,characterData:true});
  $('echoChat').addEventListener('close',()=>{stop();syncComposerEyes();});
  $('home').addEventListener('click',stop);
  $('chatToggle').addEventListener('click',stop);
})();
