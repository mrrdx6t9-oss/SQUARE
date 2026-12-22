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
  // Entering the workspace reveals the scene first; Chat opens only on request.
  $('enter').addEventListener('click',()=>document.getElementById('startChat')?.focus());
  $('chatHistoryToggle').onclick=()=>{const panel=$('echoChat');const reveal=()=>{setCollapsed(false);$('sideNewChat').focus();};if(panel.open){panel.addEventListener('close',reveal,{once:true});panel.close();}else reveal();};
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
  // Right-side glass dock. Move the real controls, not copies, so all existing
  // permission, consent, provider, history and workspace listeners keep working.
  const chat=$('echoChat'),conversation=$('chatConversation'),dock=document.createElement('aside');
  dock.id='squareRightDock';dock.setAttribute('aria-label','Echo controls');
  dock.innerHTML=`<div class="dockTop">
    <button id="echoInfo" class="dockCircle" type="button" title="About this session" aria-label="About this session" aria-haspopup="dialog"><svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="9"/><path d="M12 11v5m0-8h.01"/></svg></button>
    <button id="incognitoToggle" class="dockCircle" type="button" aria-pressed="false" title="Incognito off — temporary chat" aria-label="Incognito mode"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M3 10h18M6 10l2-5h8l2 5m-8 5h4"/><circle cx="7.5" cy="16.5" r="3"/><circle cx="16.5" cy="16.5" r="3"/></svg></button><span id="incognitoLabel">Incognito</span>
    </div>
    <div id="dockChatActions" class="dockActions" hidden>
      <div class="dockLabeled" data-label="Mode"><button id="dockMode" class="dockCircle" data-symbol="◉" type="button" title="Mode and mood" aria-label="Mode and mood" aria-expanded="false">Mode &amp; mood</button></div>
      <div class="dockLabeled" data-label="AI"><button id="dockBrain" class="dockCircle" data-symbol="✧" type="button" title="AI session" aria-label="AI session" aria-expanded="false">AI session</button></div>
      <div id="dockAttachSlot" class="dockLabeled" data-label="Attach"></div><div id="dockEyesSlot" class="dockLabeled" data-label="Eyes"></div><div id="dockEarsSlot" class="dockLabeled" data-label="Ears"></div><div id="dockWorkspaceSlot" class="dockLabeled" data-label="Tools"></div><div id="dockClearSlot" class="dockLabeled" data-label="Clear"></div>
    </div>
    <button id="startChat" type="button" aria-expanded="false" aria-controls="echoChat"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M20 11a8 8 0 0 1-8 8H5l1.5-4A8 8 0 1 1 20 11Z"/><path d="M9 11h.01m3 0h.01m3 0h.01"/></svg><span>Start chat</span></button>`;
  main.append(dock);
  const info=document.createElement('dialog');info.id='echoInfoDialog';info.setAttribute('aria-labelledby','echoInfoTitle');
  info.innerHTML=`<div class="dockPanelHead"><h2 id="echoInfoTitle">Your Echo session</h2><button id="echoInfoClose" type="button" aria-label="Close info">×</button></div><p>Echo uses your selected mode and mood. Camera and microphone tools only run when you request them.</p><p>Signed-in web chats are saved only in this browser. Incognito opens a separate temporary conversation and hides saved chats; it does not hide you from the AI provider or change usage limits.</p><p>Guest and desktop conversations are already temporary.</p><p id="echoInfoState" role="status"></p>`;
  main.append(info);
  const settings=document.createElement('section');settings.id='dockSettings';settings.hidden=true;settings.setAttribute('aria-label','Mode and mood');
  settings.append(chat.querySelector('.chatModeBar'),chat.querySelector('.chatMoodBar'));main.append(settings);
  const brainSettings=document.createElement('section');brainSettings.id='dockBrainSettings';brainSettings.hidden=true;brainSettings.setAttribute('aria-label','AI session');
  brainSettings.append($('brainControls'));main.append(brainSettings);
  for(const [slot,id,symbol,label] of [
    ['dockAttachSlot','chatFileButton','＋','Attach text'],
    ['dockEyesSlot','chatEyes','◎','Eyes'],
    ['dockEarsSlot','chatMic','♩','Ears'],
    ['dockWorkspaceSlot','workspaceToggle','▦','Workspace'],
    ['dockClearSlot','chatClear','⌫','Clear chat']
  ]){
    const button=$(id);$(slot).append(button);button.classList.add('dockCircle');button.dataset.symbol=symbol;
    if(!button.hasAttribute('aria-label'))button.setAttribute('aria-label',label);
  }
  const incognito=$('incognitoToggle'),start=$('startChat'),actions=$('dockChatActions'),modeButton=$('dockMode'),brainButton=$('dockBrain'),workspaceButton=$('workspaceToggle');
  function closeDockPanels(){settings.hidden=true;brainSettings.hidden=true;modeButton.setAttribute('aria-expanded','false');brainButton.setAttribute('aria-expanded','false');}
  function togglePanel(p,b){const show=p.hidden;closeDockPanels();p.hidden=!show;b.setAttribute('aria-expanded',String(show));if(show)p.querySelector('select,button')?.focus();}
  modeButton.onclick=()=>togglePanel(settings,modeButton);brainButton.onclick=()=>togglePanel(brainSettings,brainButton);
  $('echoInfo').onclick=()=>{$('echoInfoState').textContent=window.EchoChatWorkspace.isIncognito()?'Incognito is on.':'Incognito is off.';info.showModal();};
  $('echoInfoClose').onclick=()=>info.close();
  incognito.onclick=()=>{
    const enabled=!window.EchoChatWorkspace.isIncognito();
    if(enabled&&!window.confirm('Start a temporary Incognito chat? Saved chats will remain intact. Messages still go to the AI provider, and usage limits remain in force.'))return;
    // Closing an open conversation also cancels the existing Eyes/Ears/Workspace
    // lifecycles. Reopen only after switching its isolated history mode.
    const reopen=chat.open;
    incognito.disabled=true;start.disabled=true;
    const apply=()=>{
    const active=window.EchoChatWorkspace.setIncognito(enabled);
    incognito.setAttribute('aria-pressed',String(active));
    incognito.title=active?'Incognito on — temporary chat':'Incognito off — temporary chat';
    $('incognitoLabel').textContent=active?'Incognito on':'Incognito';
    if(reopen)window.EchoChatWorkspace.open();
    incognito.disabled=false;start.disabled=false;
    };
    if(reopen){chat.addEventListener('close',apply,{once:true});chat.close();}else apply();
  };
  function updateDock(){
    const active=chat.open;actions.hidden=!active;
    document.body.classList.toggle('chat-open',active);
    start.setAttribute('aria-expanded',String(active));start.querySelector('span').textContent=active?'Close chat':'Start chat';
    start.title=active?'Close chat':'Start chat with Echo';
    const talking=!conversation.hidden;brainButton.hidden=!talking;
    for(const id of ['dockAttachSlot','dockEyesSlot','dockEarsSlot','dockClearSlot'])$(id).hidden=!talking;
    workspaceButton.setAttribute('aria-label',talking?'Open Workspace':'Return to chat');workspaceButton.dataset.symbol=talking?'▦':'◫';$('dockWorkspaceSlot').dataset.label=talking?'Tools':'Chat';
    if(!active||!talking)closeDockPanels();
  }
  start.onclick=()=>{if(chat.open)chat.close();else window.EchoChatWorkspace.open();};
  new MutationObserver(updateDock).observe(chat,{attributes:true,attributeFilter:['open']});
  new MutationObserver(updateDock).observe(conversation,{attributes:true,attributeFilter:['hidden']});
  chat.addEventListener('close',()=>{closeDockPanels();updateDock();});
  $('home').addEventListener('click',()=>{closeDockPanels();if(chat.open)chat.close();});
  document.addEventListener('keydown',e=>{if(e.key==='Escape'&&(!settings.hidden||!brainSettings.hidden)){closeDockPanels();}});
  updateDock();
})();
