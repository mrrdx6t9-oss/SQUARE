(() => {
  'use strict';
  const $=id=>document.getElementById(id);
  const panel=$('workspacePanel'),conversation=$('chatConversation'),toggle=$('workspaceToggle'),tool=$('workspaceTool'),input=$('workspaceInput'),result=$('workspaceResult'),run=$('workspaceRun'),cancel=$('workspaceCancel'),connect=$('workspaceConnect'),priv=$('workspaceOpenPrivate');
  const native=location.protocol==='square:'&&!new URLSearchParams(location.search).has('companion')?window.squareWorkspace:null;
  const pdfNative=native?window.squarePDF:null;
  const names={pdf:'PDF Teacher',time:'Local clock',brain:'Ask Gemini Brain',weather:'Weather',news:'News'};
  const hints={pdf:'Ask about the selected document; use the study shortcuts or write a follow-up.',time:'Shows the device’s current date and time.',brain:'Only this question and the selected mode and mood are sent to your configured Gemini provider, after confirmation.',weather:'The original public weather skill uses the city you enter. Do not enter a private address.',news:'The original public news skill looks up headlines for your optional topic.'};
  let login=null,setup=null,security=null,memory=null;
  let status=null,busy=false,epoch=0,pdfId=null,pdfStarting=false,pdfBusy=false,pdfEpoch=0,pdfName='',pdfTurns=[];
  const pdfSelected=()=>tool.value==='pdf';
  const pdfPanel=$('pdfTeacherControls'),pdfChoose=$('pdfChoose'),pdfEnd=$('pdfEnd'),pdfLog=$('pdfLog'),pdfDocument=$('pdfDocument');
  const pdfButtons=pdfNative?[...document.querySelectorAll('[data-pdf-preset]')]:[];
  function renderPdf(){
    pdfDocument.textContent=pdfName||'No document selected.';
    pdfChoose.hidden=!!pdfId;pdfChoose.disabled=pdfStarting||pdfBusy||busy;
    pdfEnd.hidden=!pdfId&&!pdfStarting;
    pdfEnd.textContent=pdfStarting?'Cancel selection':pdfBusy?'Cancel & end session':'End PDF session';
    for(const btn of pdfButtons)btn.disabled=!pdfId||pdfBusy||pdfStarting;
    pdfLog.replaceChildren();
    for(const turn of pdfTurns){
      for(const [cls,text] of [['pdfQuestion',turn.question],['pdfAnswer',turn.answer]]){
        const row=document.createElement('div');row.className=cls;row.textContent=text;pdfLog.append(row);
      }
    }
  }
  function endPdf(message='',notify=true){
    if(!pdfId&&!pdfStarting&&!pdfBusy)return;
    const id=pdfId;pdfEpoch++;pdfId=null;pdfStarting=pdfBusy=false;pdfName='';pdfTurns=[];
    if(notify&&pdfNative)Promise.resolve(pdfNative.end(id)).catch(()=>{});
    input.value='';show(message,!!message&&message.includes('expired'));selectTool();
  }
  window.closePDFTeacher=()=>endPdf();
  if(pdfNative){
    pdfNative.onReset(data=>{if(pdfId&&data?.id===pdfId)endPdf(data.message||'PDF session ended.',false);});
    pdfChoose.onclick=async()=>{
      if(!pdfSelected()||pdfId||pdfStarting||pdfBusy||panel.hidden)return;
      const token=++pdfEpoch;pdfStarting=true;show('Choose a local PDF and review consent…');controls();
      try{
        const r=await pdfNative.open();
        if(token!==pdfEpoch||!pdfSelected()||panel.hidden){if(r?.ok)await pdfNative.end(r.id);return;}
        if(!r?.ok||typeof r.id!=='string'){show(r?.text||'No PDF selected.',true);return;}
        pdfId=r.id;pdfName=r.name+' · '+(r.size/1048576).toFixed(2)+' MiB';show('PDF ready locally. Ask a question to send it to Gemini.');
      }catch{if(token===pdfEpoch)show('Could not start PDF Teacher.',true);}
      finally{if(token===pdfEpoch){pdfStarting=false;selectTool();}}
    };
    pdfEnd.onclick=()=>endPdf('PDF session ended; local document and conversation cleared.');
    for(const btn of pdfButtons)btn.onclick=()=>askPdf(btn.dataset.pdfPreset);
    document.addEventListener('visibilitychange',()=>{if(document.hidden)endPdf();});
    window.addEventListener('pagehide',()=>endPdf());
  }
  async function askPdf(question){
    if(!pdfNative||!pdfSelected()||!pdfId||pdfBusy||pdfStarting||panel.hidden)return;
    question=String(question).trim();if(!question||question.length>2000){show('Enter a question up to 2,000 characters.',true);return;}
    const token=pdfEpoch,id=pdfId,mood=window.EchoMoods?window.EchoMoods.current(window.EchoMoodState,document.documentElement.dataset.chatWorld):(document.documentElement.dataset.chatWorld||'Chill').split(' · ')[0].toLowerCase();
    pdfBusy=true;show('Teacher · reading the document…');controls();
    try{
      const r=await pdfNative.ask(id,{text:question,mode:'teacher',mood});
      if(token!==pdfEpoch||id!==pdfId)return;
      if(r?.reset){endPdf(r.text||'PDF session ended.',false);return;}
      if(!r?.ok){show(r?.text||'Could not answer the question.',true);return;}
      pdfTurns.push({question,answer:r.text});pdfTurns=pdfTurns.slice(-12);
      if(input.value.trim()===question)input.value='';
      show('PDF Teacher · private local transcript');
    }catch{if(token===pdfEpoch)endPdf('PDF Teacher disconnected. Choose the document again.');}
    finally{if(token===pdfEpoch){pdfBusy=false;controls();}}
  }
  function show(text,error=false){result.textContent=text||'';result.classList.toggle('error',error);}
  function controls(){
    const local=tool.value==='time'&&!status?.available;
    run.disabled=busy||pdfStarting||pdfBusy||(pdfSelected()?!pdfId:(!local&&!status?.available));
    run.textContent=pdfSelected()?'Ask Teacher':tool.value==='brain'?'Ask Brain':'Run tool';
    cancel.hidden=!busy||!status?.available;
    if(login)login.disabled=busy;
    if(setup)setup.disabled=busy;
    if(security)security.disabled=busy;
    if(memory)memory.disabled=busy;
    tool.disabled=connect.disabled=priv.disabled=busy;input.disabled=busy||pdfBusy||pdfStarting;
    if(pdfNative)renderPdf();
  }
  function selectTool(){
    const name=tool.value, needs=name!=='time'&&(name!=='pdf'||!!pdfId);
    pdfPanel.hidden=pdfLog.hidden=name!=='pdf'||!pdfNative;
    input.hidden=$('workspaceInputLabel').hidden=!needs;
    input.required=name==='brain'||name==='weather'||(name==='pdf'&&!!pdfId);
    input.placeholder={pdf:'Ask about the document…',brain:'Enter one question…',weather:'City, e.g. Kolkata',news:'Topic (optional)'}[name]||'';
    $('workspaceInputLabel').textContent={pdf:'Question',brain:'Question',weather:'City',news:'Topic'}[name]||'';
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
    const current=tool.value,options=status.available?['time','brain','weather','news']:['time'];
    if(pdfNative&&status.available){try{if((await pdfNative.status())?.available)options.splice(2,0,'pdf');}catch{}}
    tool.replaceChildren(...options.map(value=>new Option(names[value],value)));
    tool.value=[...tool.options].some(o=>o.value===current)?current:'time';
    selectTool();
  }
  function reset(){
    endPdf();epoch++;if(busy&&native)native.cancel().catch(()=>{});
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
  tool.onchange=()=>{if(!pdfSelected())endPdf();input.value='';show('');selectTool();};
  connect.onclick=async()=>{if(!native||busy)return;endPdf();busy=true;controls();const token=epoch;try{const r=await native.select();if(token===epoch){show(r?.text,!r?.ok);await refresh();}}catch{if(token===epoch)show('Could not connect the original SQUARE project.',true);}finally{if(token===epoch){busy=false;controls();}}};
  login=native?.vaultLogin&&priv.ownerDocument?.createElement('button');
  if(login){
    login.type='button';login.className='chatQuiet';login.textContent='Google sign-in · Vault';
    priv.before(login);
    login.onclick=()=>openPrivate(true);
  }
  setup=native?.vaultSetup&&priv.ownerDocument?.createElement('button');
  if(setup){
    setup.type='button';setup.className='chatQuiet';setup.textContent='Set up Vault profile';
    priv.before(setup);
    setup.onclick=()=>openPrivate('setup');
  }
  security=native?.vaultSecurity&&priv.ownerDocument?.createElement('button');
  if(security){
    security.type='button';security.className='chatQuiet';security.textContent='Passkey & auto-lock';
    priv.before(security);
    security.onclick=()=>openPrivate('security');
  }
  memory=native?.vaultMemory&&priv.ownerDocument?.createElement('button');
  if(memory){
    memory.type='button';memory.className='chatQuiet';memory.textContent='Encrypted memory';
    priv.before(memory);
    memory.onclick=()=>openPrivate('memory');
  }
  priv.onclick=()=>openPrivate(false);
  async function openPrivate(action){if(!native||!status?.privateConsole||busy)return;endPdf();busy=true;controls();const token=epoch;try{const r=await (action==='memory'?native.vaultMemory():action==='security'?native.vaultSecurity():action==='setup'?native.vaultSetup():action?native.vaultLogin():native.openPrivate());if(token===epoch)show(r?.text,!r?.ok);}catch{if(token===epoch)show('Could not open the private terminal.',true);}finally{if(token===epoch){busy=false;controls();}}};
  $('workspaceForm').onsubmit=async e=>{
    e.preventDefault();if(busy)return;const name=tool.value;
    if(name==='pdf'){await askPdf(input.value);return;}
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
