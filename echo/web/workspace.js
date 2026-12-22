(() => {
  'use strict';
  const $=id=>document.getElementById(id);
  const panel=$('workspacePanel'),conversation=$('chatConversation'),toggle=$('workspaceToggle'),tool=$('workspaceTool'),input=$('workspaceInput'),result=$('workspaceResult'),run=$('workspaceRun'),cancel=$('workspaceCancel'),connect=$('workspaceConnect'),priv=$('workspaceOpenPrivate');
  const native=location.protocol==='square:'&&!new URLSearchParams(location.search).has('companion')?window.squareWorkspace:null;
  const names={time:'Local clock',brain:'Ask Gemini Brain',weather:'Weather',news:'News'};
  const hints={time:'Shows the device’s current date and time.',brain:'Only this question and the selected mode and mood are sent to your configured Gemini provider, after confirmation.',weather:'The original public weather skill uses the city you enter. Do not enter a private address.',news:'The original public news skill looks up headlines for your optional topic.'};
  let status=null,busy=false,epoch=0;
  function show(text,error=false){result.textContent=text||'';result.classList.toggle('error',error);}
  function controls(){
    const local=tool.value==='time'&&!status?.available;
    run.disabled=busy||(!local&&!status?.available);
    run.textContent=tool.value==='brain'?'Ask Brain':'Run tool';
    cancel.hidden=!busy||!status?.available;
    tool.disabled=input.disabled=connect.disabled=priv.disabled=busy;
  }
  function selectTool(){
    const name=tool.value, needs=name!=='time';
    input.hidden=$('workspaceInputLabel').hidden=!needs;
    input.required=name==='brain'||name==='weather';
    input.placeholder={brain:'Enter one question…',weather:'City, e.g. Kolkata',news:'Topic (optional)'}[name]||'';
    $('workspaceInputLabel').textContent={brain:'Question',weather:'City',news:'Topic'}[name]||'';
    $('workspaceHint').textContent=hints[name];
    controls();
  }
  async function refresh(){
    if(!native)return;
    try{status=await native.status();}catch{status=null;}
    if(!status)return;
    $('workspaceDesktop').hidden=false;$('workspaceWebNote').hidden=true;
    $('workspaceConnection').textContent=status.available?'Original SQUARE folder connected.':'Connect a trusted local SQUARE checkout to use Brain and public skills.';
    $('workspacePrivate').hidden=!status.privateConsole;
    const current=tool.value;
    tool.replaceChildren(...(status.available?['time','brain','weather','news']:['time']).map(value=>new Option(names[value],value)));
    tool.value=[...tool.options].some(o=>o.value===current)?current:'time';
    selectTool();
  }
  function reset(){
    epoch++;if(busy&&native)native.cancel().catch(()=>{});
    busy=false;input.value='';show('');controls();
  }
  function switchView(showWorkspace){
    panel.hidden=!showWorkspace;conversation.hidden=showWorkspace;
    $('chatClear').hidden=showWorkspace;
    toggle.textContent=showWorkspace?'Chat':'Tools';toggle.setAttribute('aria-expanded',String(showWorkspace));
    if(showWorkspace){refresh();tool.focus();}else{reset();$('chatInput').focus();}
  }
  toggle.onclick=()=>switchView(panel.hidden);
  $('echoChat').addEventListener('close',()=>{if(!panel.hidden){reset();panel.hidden=true;conversation.hidden=false;$('chatClear').hidden=false;toggle.textContent='Tools';toggle.setAttribute('aria-expanded','false');}});
  tool.onchange=()=>{input.value='';show('');selectTool();};
  connect.onclick=async()=>{if(!native||busy)return;busy=true;controls();const token=epoch;try{const r=await native.select();if(token===epoch){show(r?.text,!r?.ok);await refresh();}}catch{if(token===epoch)show('Could not connect the original SQUARE project.',true);}finally{if(token===epoch){busy=false;controls();}}};
  priv.onclick=async()=>{if(!native||!status?.privateConsole||busy)return;busy=true;controls();const token=epoch;try{const r=await native.openPrivate();if(token===epoch)show(r?.text,!r?.ok);}catch{if(token===epoch)show('Could not open the private terminal.',true);}finally{if(token===epoch){busy=false;controls();}}};
  $('workspaceForm').onsubmit=async e=>{
    e.preventDefault();if(busy)return;const name=tool.value;
    if(name==='time'&&!status?.available){show(new Intl.DateTimeFormat(undefined,{dateStyle:'full',timeStyle:'medium'}).format(new Date()));return;}
    if(!native||!status?.available)return;
    const text=input.value.trim(), mode=window.EchoModes?window.EchoModes.current(window.EchoModeState,$('mode').value):$('mode').value.toLowerCase(), mood=window.EchoMoods?window.EchoMoods.current(window.EchoMoodState,document.documentElement.dataset.chatWorld):(document.documentElement.dataset.chatWorld||'Chill').split(' · ')[0].toLowerCase();
    if(input.required&&!text){show('Enter '+(name==='brain'?'a question.':'a city.'),true);return;}
    const request=name==='brain'?{kind:'brain',text,mode,mood}:{kind:'skill',name,text:name==='time'?'':text};
    const token=++epoch;busy=true;show(name==='brain'?'Waiting for confirmation…':'Running tool…');controls();
    try{const r=await native.run(request);if(token===epoch)show(r?.text||'No response.',!r?.ok);}
    catch{if(token===epoch)show('Workspace could not finish this request.',true);}
    finally{if(token===epoch){busy=false;controls();}}
  };
  cancel.onclick=async()=>{if(!native||!busy)return;try{if(await native.cancel()){epoch++;busy=false;show('Workspace request cancelled.');controls();}else{show('No running process to cancel. Close the native confirmation dialog if it is open.');}}catch{show('Could not cancel the request.',true);}};
  selectTool();
})();
