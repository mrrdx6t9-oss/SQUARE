const {app, BrowserWindow, ipcMain, session, screen, Tray, Menu, nativeImage, protocol, net, shell, globalShortcut, dialog} = require('electron');
const {spawn} = require('node:child_process');
const {randomUUID} = require('node:crypto');
const fs = require('node:fs');
const path = require('node:path');
const {pathToFileURL} = require('node:url');
const {classify} = require('./mood.cjs');
const {createWorkspace,validateRequest} = require('./legacy.cjs');
const {createEars,failure:earsFailure} = require('./ears.cjs');
const {createBrainSession} = require('./brain-session.cjs');
const {readPdf}=require('./pdf-file.cjs');
const legacy=createWorkspace();
const live=require('./live-expression.cjs').createLive();
const LIVE_URL='square://app/live-expression.html';
protocol.registerSchemesAsPrivileged([{scheme:'square',privileges:{standard:true,secure:true,supportFetchAPI:true,corsEnabled:true,stream:true}}]);
const ROOT=path.resolve(__dirname,'../web');
let settings, settingsPath, main, overlay, overlayReady=false, tray, listener, speaker, active, drag, quitting=false, status='Off';
let cameraTimer, endTimer, readyTimer;
let earsPending=false, earsIntent=0, wakePause=false;
const FACE_CHECK_URL='square://app/eyes-check.html',FACE_CHECK_MS=30000;
let smoothSession=null;
let faceCheck=null,faceCheckPending=false,faceCheckIntent=0;
let brainIntent=0, brainConsentPending=false,pdfIntent=0,pdfConsentPending=false;
const brain=createBrainSession({onReset:data=>{if(main&&!main.isDestroyed())main.webContents.send('brain-reset',data);}});
const pdf=createBrainSession({pdf:true,timeoutMs:65000,onReset:data=>{if(main&&!main.isDestroyed())main.webContents.send('pdf-reset',data);}});
function resetPdf(message){pdfIntent++;return pdf.reset(message);}
function resetBrain(message){brainIntent++;resetPdf(message);return brain.reset(message);}
const ears=createEars({spawnRecognizer:()=>powershell('dictate.ps1'),onState:state=>{if(main&&!main.isDestroyed())main.webContents.send('ears-state',state);}});
const win = () => process.platform==='win32';
const sendStatus = message => {status=message; if(main&&!main.isDestroyed())main.webContents.send('host-status-update',snapshot());};
const sendEyes = (phase, id, data={}) => {
  if(main&&!main.isDestroyed())main.webContents.send('eyes-state',{phase,id,...data});
};
const snapshot = () => ({...settings,status,platform:process.platform,active:!!active});
function persist(){fs.writeFileSync(settingsPath,JSON.stringify({companion:settings.companion,pinned:settings.pinned,position:settings.position}),'utf8');}
function localPage(w,event){return w && !w.isDestroyed() && event.sender===w.webContents && event.senderFrame?.url?.startsWith('square://app/');}
// Only the full local Echo renderer may request the workspace; no summoned overlay or remote page.
function legacyPage(event){
  if(!localPage(main,event))return false;
  try{const u=new URL(event.senderFrame.url);return u.protocol==='square:'&&u.host==='app'&&u.pathname==='/echo.html'&&!u.searchParams.has('companion')&&(!main.webContents.mainFrame||event.senderFrame===main.webContents.mainFrame);}catch{return false;}
}
function clampBounds(x,y,w,h){
  const {workArea:a}=screen.getDisplayNearestPoint({x:Math.round(x+w/2),y:Math.round(y+h/2)});
  return [Math.round(Math.max(a.x,Math.min(x,a.x+a.width-w))),Math.round(Math.max(a.y,Math.min(y,a.y+a.height-h)))];
}
function powershell(script,args=[]){
  return spawn('powershell.exe',['-NoLogo','-NoProfile','-NonInteractive','-ExecutionPolicy','RemoteSigned','-File',path.join(__dirname,script),...args],{windowsHide:true,stdio:['ignore','pipe','pipe']});
}
function stopListener(){const old=listener;listener=null;if(old&&!old.killed)old.kill();}
function arm(){
  if(quitting||!settings.enabled||active||listener||live.busy()||faceCheck||faceCheckPending||earsPending||wakePause||ears.state().busy||ears.state().blocked)return;
  if(!win()){sendStatus('Wake word requires Windows. Use Test Echo on this device.');return;}
  sendStatus('Starting local speech recognizer…');
  const child=listener=powershell('reco.ps1');let buffer='', reported=false;
  child.stdout.setEncoding('utf8');
  child.stdout.on('data',data=>{if(listener!==child)return;buffer+=data;let lines=buffer.split(/\r?\n/);buffer=lines.pop();for(const line of lines){
    if(line==='READY'){sendStatus('Listening for “Hey Echo”');}
    if(line==='WAKE'){stopListener();wake('voice');return;}
    if(line.startsWith('ERROR:')){reported=true;sendStatus(line.slice(6,180));}
  }});
  child.on('error',e=>{if(listener===child){listener=null;sendStatus('Speech recognizer unavailable: '+e.message);}});
  child.on('exit',()=>{if(listener!==child)return;listener=null;if(!reported)sendStatus('Speech recognizer stopped. Switch listening off and on to retry.');});
}
// Release the wake-word recognizer before acquiring the same microphone.
function pauseWakeForEars(){
  if(!listener)return Promise.resolve(true);
  const old=listener;wakePause=true;
  return new Promise(resolve=>{
    const timer=setTimeout(()=>resolve(false),2000);
    old.once('close',()=>{clearTimeout(timer);wakePause=false;resolve(true);arm();});
    stopListener();
  });
}
function cancelEars(){const pending=earsPending;earsIntent++;return ears.cancel()||pending;}
async function startEars(event){
  if(!legacyPage(event)||!win())return earsFailure('unavailable');
  if(ears.state().blocked)return earsFailure('blocked');
  if(quitting||active||live.busy()||faceCheck||faceCheckPending||earsPending||wakePause||ears.state().busy)return earsFailure('busy');
  earsPending=true;const intent=++earsIntent;
  try{
    const consent=await dialog.showMessageBox(main,{type:'question',buttons:['Cancel','Start listening'],defaultId:0,cancelId:0,message:'Use your microphone for one short phrase?',detail:'Ears uses the Windows local speech recognizer. Audio is not recorded to a file or sent to a server. Review the text before sending it to Chat or running a tool. Listening ends when the phrase is recognized, after a timeout, or when cancelled.'});
    if(consent.response!==1||intent!==earsIntent||quitting||!legacyPage(event))return earsFailure('cancelled');
    if(!await pauseWakeForEars())return earsFailure('unavailable');
    if(intent!==earsIntent||quitting||!legacyPage(event))return earsFailure('cancelled');
    sendStatus('Wake word paused · Ears dictation');
    return await ears.start();
  }catch{return earsFailure('unavailable');}
  finally{
    earsPending=false;
    if(!quitting){
      if(ears.state().blocked)sendStatus('Microphone unavailable · Restart SQUARE');
      else if(settings.enabled)arm();
      else sendStatus('Off');
    }
  }
}
function loadOverlay(){
  if(overlay&&!overlay.isDestroyed())overlay.destroy();
  overlayReady=false;
  overlay=new BrowserWindow({width:340,height:330,frame:false,transparent:true,alwaysOnTop:true,resizable:false,skipTaskbar:true,show:false,hasShadow:false,webPreferences:{preload:path.join(__dirname,'preload.cjs'),contextIsolation:true,nodeIntegration:false,sandbox:true,backgroundThrottling:false}});
  overlay.setAlwaysOnTop(true,'floating');
  overlay.webContents.setWindowOpenHandler(()=>({action:'deny'}));
  overlay.webContents.on('will-navigate',e=>e.preventDefault());
  overlay.on('closed',()=>{overlay=null;overlayReady=false;if(active)finish();});
  const a=screen.getPrimaryDisplay().workArea;
  const p=settings.position||{x:a.x+a.width-360,y:a.y+a.height-355};
  overlay.setPosition(...clampBounds(p.x,p.y,340,330));
  overlay.loadURL('square://app/echo.html?companion=1&echo='+settings.companion).catch(()=>{if(active)finish();});
}
function wake(source){
  if(quitting||active||live.busy()||faceCheck||faceCheckPending||earsPending||wakePause||ears.state().busy||ears.state().blocked)return false;
  if(source==='voice'&&!settings.enabled)return false;
  stopListener();
  if(!overlay||overlay.isDestroyed())loadOverlay();
  active={id:randomUUID(),camera:settings.camera,voice:source!=='eyes'&&settings.voice,delivered:false,result:false,source};
  if(active.camera)sendEyes('start',active.id,{requested:source==='eyes'});
  sendStatus('Echo is active');
  if(overlayReady)deliverWake();else readyTimer=setTimeout(()=>{if(active&&!active.delivered){finish();sendStatus('Echo could not open. Try again.');}},10000);
  return true;
}
function deliverWake(){
  if(!active||active.delivered||!overlayReady)return;
  clearTimeout(readyTimer);active.delivered=true;
  overlay.showInactive();
  overlay.webContents.send('echo-event',{type:'wake',id:active.id,overlayGranted:true,camera:active.camera,pinned:settings.pinned});
  if(active.camera) cameraTimer=setTimeout(()=>receiveResult(null,'Camera timed out'),12000);
  else receiveResult(null,'Camera disabled');
  endTimer=setTimeout(()=>finish(),90000);
}
function receiveResult(scores,reason){
  if(!active||active.result)return;
  active.result=true;clearTimeout(cameraTimer);
  const cue=active.camera?classify(scores):null;
  const mood=cue||'chill';
  overlay.webContents.send('echo-event',{type:'mood',id:active.id,mood,reason});
  sendStatus('Echo active · '+mood);
  if(active.camera)sendEyes('end',active.id,{mood:cue});
  if(active.source==='eyes'){finish();return;}
  if(win()&&active.voice){speaker=powershell('speak.ps1',['-Companion',settings.companion,'-Mood',mood]);speaker.on('error',()=>{});speaker.on('exit',()=>{speaker=null;});}
}
function finish(){
  if(!active)return;
  const id=active.id;
  if(active.camera&&!active.result)sendEyes('end',id,{mood:null,cancelled:true});
  active=null;drag=null;clearTimeout(cameraTimer);clearTimeout(endTimer);clearTimeout(readyTimer);
  if(speaker){speaker.kill();speaker=null;}
  if(overlay&&!overlay.isDestroyed()){overlay.webContents.send('echo-event',{type:'end',id});overlay.hide();}
  sendStatus(settings.enabled?'Resuming listening…':'Off');arm();
}
function cancelRequestedEyes(){if(active?.source==='eyes')finish();}
// Shared exclusive camera slot. Only the new dedicated modal receives transient labels.
function cancelFaceCheck(){
  faceCheckIntent++;
  if(faceCheck&&!faceCheck.isDestroyed())faceCheck.destroy();
}
async function startFaceCheck(event,args,expression=false,smooth=null){
  const root=legacy.getRoot();
  if(expression&&(!root||!legacyPage(event)||event.senderFrame!==main.webContents.mainFrame))
    return {ok:false,text:'Use full desktop Echo and connect your trusted SQUARE folder in Tools.'};
  if(args.length||!legacyPage(event)||quitting)return {ok:false,text:'Face check is available only in full desktop Echo.'};
  if(active||live.busy()||faceCheck||faceCheckPending||earsPending||wakePause||ears.state().busy||brainConsentPending||pdfConsentPending)return {ok:false,text:'Echo is busy. Finish the current activity first.'};
  faceCheckPending=true;const intent=++faceCheckIntent;
  try{
    const decision=await dialog.showMessageBox(main,expression?{
      type:'question',buttons:['Cancel',smooth?'Start mood sample':'Start live expression'],defaultId:0,cancelId:0,
      message:smooth?'Use the camera to adapt Echo once?':'Use the camera for a local expression estimate?',
      detail:smooth?'Only include yourself. Local ONNX sampling stops after one stable cue or 30 seconds. It can change Echo to Chill, Caring or Playful. Only the selected mood may accompany future AI requests. No microphone, recording or upload of camera data. Estimates can be wrong. Close to cancel.':'Only include yourself. The connected SQUARE Python project will run its local ONNX model for up to 30 seconds including startup. No microphone, recording, upload, identity recognition or mood changes. The estimate may be wrong. Stop or close the window at any time.'
    }:{type:'question',buttons:['Cancel','Open camera check'],defaultId:0,cancelId:0,message:'Run a local webcam face check?',detail:'One camera-only preview for up to 30 seconds, including startup. Face boxes are estimated on this device. No recognition of identity, expression or mood, no microphone, no images or results saved or sent. Only include people who agree to be on camera. Closing the window stops the check. This does not enable wake-word camera sampling.'});
    if(decision.response!==1||intent!==faceCheckIntent||quitting||!legacyPage(event)||active||ears.state().busy)return {ok:false,text:'Camera check cancelled.'};
    if(expression){
      if(!await pauseWakeForEars()||intent!==faceCheckIntent||quitting||!legacyPage(event)||root!==legacy.getRoot())
        return {ok:false,text:'Live expression cancelled.'};
    }else stopListener();
    const w=faceCheck=new BrowserWindow({parent:main,modal:true,width:expression?540:660,height:expression?370:610,minWidth:420,minHeight:expression?350:470,show:false,backgroundColor:'#071426',title:'SQUARE · Eyes',webPreferences:{...(expression?{preload:path.join(__dirname,'live-preload.cjs')}:{}),contextIsolation:true,nodeIntegration:false,sandbox:true,backgroundThrottling:false}});
    const timer=setTimeout(()=>{if(faceCheck===w&&!w.isDestroyed())w.destroy();},FACE_CHECK_MS);
    w.on('closed',()=>{clearTimeout(timer);if(expression)live.stop();if(smooth)smooth.finish(null);if(faceCheck===w){faceCheck=null;if(!quitting)arm();}});
    w.webContents.setWindowOpenHandler(()=>({action:'deny'}));
    w.webContents.on('will-navigate',e=>{e.preventDefault();if(expression&&!w.isDestroyed())w.destroy();});
    if(expression){
      const valid=()=>!quitting&&faceCheck===w&&!w.isDestroyed()&&w.isVisible()&&w.isFocused()&&
        w.webContents.getURL()===LIVE_URL&&root===legacy.getRoot()&&intent===faceCheckIntent;
      const close=()=>{if(!w.isDestroyed())w.destroy();};
      w.on('minimize',close);
      w.on('unresponsive',close);
      w.webContents.once('did-finish-load',()=>{
        w.webContents.on('did-start-navigation',close);
        w.webContents.on('did-navigate-in-page',close);
      });
      w.once('show',()=>{
        const begin=()=>{
          if(!valid())return close();
          const display=value=>{
            if(!valid())return;
            if(smooth&&['chill','caring','playful'].includes(value)){
              smooth.finish(value);close();return;
            }
            w.webContents.send('live-label',value);
          };
          if(!live.start(root,valid,display,()=>{if(!quitting)arm();},!!smooth))display('unavailable');
        };
        if(w.isFocused())begin();else w.once('focus',begin);
      });
    }
    w.webContents.on('render-process-gone',()=>{if(!w.isDestroyed())w.destroy();});
    w.on('hide',()=>{if(!w.isDestroyed())w.destroy();});
    w.on('blur',()=>{if(!w.isDestroyed())w.destroy();});
    w.once('ready-to-show',()=>{if(faceCheck===w&&!w.isDestroyed())w.show();});
    w.loadURL(expression?LIVE_URL:FACE_CHECK_URL).catch(()=>{if(!w.isDestroyed())w.destroy();});
    return {ok:true};
  }catch{cancelFaceCheck();return {ok:false,text:'Could not open the camera check.'};}
  finally{faceCheckPending=false;if(!faceCheck&&!quitting)arm();}
}
function faceCheckPermission(w,permission,details){
  return !!(faceCheck&&!faceCheck.isDestroyed()&&w===faceCheck.webContents&&permission==='media'&&details?.isMainFrame===true&&details.requestingUrl===FACE_CHECK_URL);
}
function createMain(){
  main=new BrowserWindow({width:1000,height:780,minWidth:380,minHeight:620,show:false,backgroundColor:'#070e20',webPreferences:{preload:path.join(__dirname,'preload.cjs'),contextIsolation:true,nodeIntegration:false,sandbox:true}});
  main.webContents.setWindowOpenHandler(({url})=>{
    // External handoffs are opened in the system browser, never in Electron.
    try{
      const u=new URL(url);
      const supabase=u.hostname.endsWith('.supabase.co');
      const google=u.hostname==='www.google.com'&&u.pathname==='/search'&&u.searchParams.has('q');
      const chatgpt=u.hostname==='chatgpt.com'&&u.pathname==='/'&&!u.search;
      if(u.protocol==='https:'&&!u.username&&!u.password&&!u.port&&(supabase||google||chatgpt))shell.openExternal(u.href).catch(()=>{});
    }catch{}
    return {action:'deny'};
  });
  main.webContents.on('will-navigate',(e,url)=>{if(!url.startsWith('square://app/'))e.preventDefault();});
  main.webContents.on('did-start-navigation',()=>{cancelEars();resetBrain();cancelRequestedEyes();cancelFaceCheck();});
  main.webContents.on('render-process-gone',()=>{cancelEars();resetBrain();cancelRequestedEyes();cancelFaceCheck();});
  main.on('hide',()=>{cancelEars();resetBrain();cancelRequestedEyes();cancelFaceCheck();});
  main.on('blur',()=>{if(ears.state().busy)cancelEars();});
  main.on('close',e=>{cancelEars();resetBrain();cancelRequestedEyes();cancelFaceCheck();if(!quitting){e.preventDefault();main.hide();}});
  main.once('ready-to-show',()=>main.show());main.loadURL('square://app/index.html');
}
function configure(data){
  if(!data||typeof data!=='object')return snapshot();
  if(typeof data.companion==='string'&&['boy','girl'].includes(data.companion)&&data.companion!==settings.companion){
    resetBrain();cancelFaceCheck();finish();settings.companion=data.companion;persist();loadOverlay();
  }
  if(typeof data.voice==='boolean')settings.voice=data.voice;
  if(typeof data.camera==='boolean'){settings.camera=data.camera;if(active&&!settings.camera)finish();}
  if(typeof data.enabled==='boolean'){
    settings.enabled=data.enabled;
    if(!settings.enabled){stopListener();finish();sendStatus('Off');}else arm();
  }
  return snapshot();
}
function allowedMedia(w,permission,types){
  return !!(active?.camera&&!active.result&&overlay&&!overlay.isDestroyed()&&w===overlay.webContents&&permission==='media'&&Array.isArray(types)&&types.length===1&&types[0]==='video');
}
const singleInstance=app.requestSingleInstanceLock();
if(!singleInstance)app.quit();
app.whenReady().then(()=>{
  if(!singleInstance)return;
  settingsPath=path.join(app.getPath('userData'),'echo-settings.json');let saved={};
  try{saved=JSON.parse(fs.readFileSync(settingsPath,'utf8'));}catch{}
  settings={companion:saved.companion==='girl'?'girl':'boy',pinned:!!saved.pinned,position:Number.isFinite(saved.position?.x)&&Number.isFinite(saved.position?.y)?saved.position:null,enabled:false,camera:false,voice:true};
  protocol.handle('square',request=>{
    const u=new URL(request.url);if(u.host!=='app')return new Response('Forbidden',{status:403});
    let rel;try{rel=decodeURIComponent(u.pathname).replace(/^\/+/, '')||'index.html';}catch{return new Response('Bad URL',{status:400});}
    const file=path.resolve(ROOT,rel);if(!file.startsWith(ROOT+path.sep))return new Response('Forbidden',{status:403});
    return net.fetch(pathToFileURL(file).href);
  });
  session.defaultSession.setPermissionRequestHandler((wc,permission,cb,details)=>cb(allowedMedia(wc,permission,details.mediaTypes)||(faceCheckPermission(wc,permission,details)&&Array.isArray(details.mediaTypes)&&details.mediaTypes.length===1&&details.mediaTypes[0]==='video')));
  session.defaultSession.setPermissionCheckHandler((wc,permission,_origin,details)=>!!(details.mediaType==='video'&&((active?.camera&&!active.result&&overlay&&!overlay.isDestroyed()&&wc===overlay.webContents&&permission==='media')||faceCheckPermission(wc,permission,details))));
  ipcMain.handle('host-status',event=>localPage(main,event)?snapshot():null);
  ipcMain.handle('host-configure',(event,data)=>localPage(main,event)?configure(data):null);
  ipcMain.handle('host-test',event=>localPage(main,event)?wake('test'):false);
  ipcMain.handle('eyes-smooth',async(event,...args)=>{
    if(args.length||!legacyPage(event)||smoothSession)return null;
    let resolve;
    const result=new Promise(done=>{resolve=done;});
    const session=smoothSession={finish(value){
      if(smoothSession!==session)return;
      smoothSession=null;resolve(value);
    }};
    const opened=await startFaceCheck(event,[],true,session);
    if(!opened.ok)session.finish(null);
    return result;
  });
  ipcMain.handle('eyes-smooth-stop',(event,...args)=>{
    if(args.length||!legacyPage(event)||!smoothSession)return false;
    smoothSession.finish(null);cancelFaceCheck();return true;
  });
  ipcMain.handle('eyes-live',(event,...args)=>startFaceCheck(event,args,true));
  ipcMain.handle('eyes-check',(event,...args)=>startFaceCheck(event,args));
  ipcMain.handle('eyes-sample',event=>{
    if(!legacyPage(event)||quitting)return {ok:false,text:'Eyes is available only in full desktop Echo.'};
    if(!settings.camera)return {ok:false,text:'Enable the optional camera permission on the desktop home screen first.'};
    if(!wake('eyes'))return {ok:false,text:'Echo is busy. Try again after the current activity ends.'};
    return {ok:true,id:active.id};
  });
  ipcMain.handle('eyes-cancel',(event,id)=>{
    if(!legacyPage(event)||active?.source!=='eyes'||active.id!==id)return false;
    finish();return true;
  });
  ipcMain.handle('ears-status',event=>legacyPage(event)?{supported:win(),...ears.state()}:null);
  ipcMain.handle('ears-start',event=>startEars(event));
  ipcMain.handle('ears-cancel',event=>legacyPage(event)?cancelEars():false);
  ipcMain.handle('brain-status',event=>legacyPage(event)?brain.status(legacy.getRoot()):null);
  ipcMain.handle('brain-start',async event=>{
    if(!legacyPage(event)||quitting)return {ok:false,text:'AI chat is unavailable in this view.'};
    if(brainConsentPending||pdfConsentPending||pdf.status(legacy.getRoot()).active||brain.status(legacy.getRoot()).active)return {ok:false,text:'End the existing AI session first.'};
    const root=legacy.getRoot();
    if(!brain.status(root).available)return {ok:false,text:'Connect a trusted SQUARE folder containing Brain Step 1 or later in Tools.'};
    brainConsentPending=true;const intent=++brainIntent;
    try{
      const consent=await dialog.showMessageBox(main,{type:'question',buttons:['Cancel','Enable Gemini chat'],defaultId:0,cancelId:0,message:'Start a private local Brain session?',detail:'Messages you send in this AI session, up to 12 recent AI turns, and the selected mode and mood (including a mood label derived from Eyes if you choose it) are sent to your configured Gemini provider. SQUARE keeps AI chat in local memory only and does not save it to Supabase. The AI provider processes the submitted data under its own service settings. No offline history, Vault, files, or private skills are included. Close the chat, switch accounts, or end the session to clear it. Provider usage or charges may apply.'});
      if(consent.response!==1||intent!==brainIntent||quitting||!legacyPage(event)||root!==legacy.getRoot())return {ok:false,text:'AI session was not started.'};
      return brain.open(root);
    }catch{return {ok:false,text:'Could not start the AI session.'};}
    finally{brainConsentPending=false;}
  });
  ipcMain.handle('brain-ask',(event,id,request)=>legacyPage(event)&&!quitting?brain.ask(id,request):{ok:false,text:'AI chat is unavailable in this view.',reset:true});
  ipcMain.handle('brain-end',(event,id)=>{
    if(!legacyPage(event))return false;
    if(id==null&&brainConsentPending){brainIntent++;return true;}
    return brain.end(id);
  });
  ipcMain.handle('pdf-status',event=>legacyPage(event)?pdf.status(legacy.getRoot()):null);
  ipcMain.handle('pdf-open',async(event,...args)=>{
    if(args.length||!legacyPage(event)||quitting)return {ok:false,text:'PDF Teacher is available only in full desktop Echo.'};
    const root=legacy.getRoot();
    if(!pdf.status(root).available)return {ok:false,text:'Connect a trusted SQUARE folder containing Brain Step 5.'};
    if(pdfConsentPending||brainConsentPending||pdf.status(root).active||brain.status(root).active)return {ok:false,text:'End the existing AI or PDF session first.'};
    pdfConsentPending=true;const intent=++pdfIntent;
    const valid=()=>intent===pdfIntent&&!quitting&&legacyPage(event)&&root===legacy.getRoot();
    try{
      const picked=await dialog.showOpenDialog(main,{title:'Choose one PDF for Teacher',properties:['openFile'],filters:[{name:'PDF',extensions:['pdf']}]});
      if(!valid()||picked.canceled||picked.filePaths.length!==1)return {ok:false,text:'PDF selection cancelled.'};
      const chosen=readPdf(picked.filePaths[0]);if(!chosen.ok)return chosen;
      const decision=await dialog.showMessageBox(main,{type:'question',buttons:['Cancel','Enable PDF Teacher'],defaultId:0,cancelId:0,message:'Study this PDF with Gemini?',detail:chosen.name+' · '+(chosen.data.length/1048576).toFixed(2)+' MiB\n\nEach question sends the entire selected PDF, recent PDF-only conversation and selected mood label to your configured Gemini provider. Do not select sensitive documents you cannot share. No file is sent until you ask a question. SQUARE does not create a reusable Gemini Files API upload or save this PDF or chat to Supabase, Vault, or disk. Provider data policies and charges may apply. Closing or cancelling clears the local session, but cannot recall data already sent.'});
      if(!valid()||decision.response!==1)return {ok:false,text:'PDF Teacher was not started.'};
      const opened=pdf.open(root,chosen.data);
      return opened.ok?{...opened,name:chosen.name,size:chosen.data.length}:opened;
    }catch{return {ok:false,text:'Could not open PDF Teacher.'};}
    finally{pdfConsentPending=false;}
  });
  ipcMain.handle('pdf-ask',(event,id,request)=>legacyPage(event)&&!quitting?pdf.ask(id,request):{ok:false,text:'PDF Teacher is unavailable.',reset:true});
  ipcMain.handle('pdf-end',(event,id)=>{
    if(!legacyPage(event))return false;
    if(id==null&&pdfConsentPending){pdfIntent++;return true;}
    return pdf.end(id);
  });
  ipcMain.handle('legacy-status',event=>legacyPage(event)?legacy.status():null);
  ipcMain.handle('legacy-select',async event=>{
    if(!legacyPage(event))return null;
    const result=await dialog.showOpenDialog(main,{title:'Select your trusted SQUARE project folder',properties:['openDirectory']});
    if(result.canceled||result.filePaths.length!==1)return {ok:false,text:'No project selected.'};
    const confirm=await dialog.showMessageBox(main,{type:'warning',buttons:['Cancel','Trust this SQUARE project'],defaultId:0,cancelId:0,message:'Use this trusted local SQUARE project?',detail:'SQUARE will run its original Python code on your computer only when you explicitly request a tool. Select only your own verified SQUARE repository or installation. Private account access remains in its separate terminal.'});
    if(confirm.response!==1||!legacyPage(event))return {ok:false,text:'Project connection cancelled.'};
    resetBrain();
    return legacy.select(result.filePaths[0])?{ok:true,text:'Original SQUARE project connected.'}:{ok:false,text:'Choose the repository root containing brain, skills, vault and requirements.txt.'};
  });
  ipcMain.handle('legacy-run',async(event,data)=>{
    if(!legacyPage(event))return {ok:false,text:'Workspace is unavailable in this view.'};
    const request=validateRequest(data);if(!request)return {ok:false,text:'Unsupported workspace request.'};
    if(request.kind==='brain'){
      if(pdfConsentPending||pdf.status(legacy.getRoot()).active)return {ok:false,text:'End PDF Teacher first.'};
      const decision=await dialog.showMessageBox(main,{type:'question',buttons:['Cancel','Ask Gemini'],defaultId:0,cancelId:0,message:'Send this question to your configured Gemini Brain?',detail:request.text+'\n\nOnly this question plus the selected mode and mood label are sent, including an Eyes-derived label if selected. No Vault or chat history is attached.'});
      if(decision.response!==1||!legacyPage(event)||pdfConsentPending||pdf.status(legacy.getRoot()).active)return {ok:false,text:'Question was not sent.'};
    }
    return legacy.run(request);
  });
  ipcMain.handle('legacy-cancel',event=>legacyPage(event)?legacy.cancel():false);
  let vaultPrompt=false;
  ipcMain.handle('vault-login',(event,...args)=>launchVault(event,args,'login'));
  ipcMain.handle('vault-setup',(event,...args)=>launchVault(event,args,'setup'));
  ipcMain.handle('vault-security',(event,...args)=>launchVault(event,args,'security'));
  ipcMain.handle('vault-memory',(event,...args)=>launchVault(event,args,'memory'));
  ipcMain.handle('vault-recovery',(event,...args)=>launchVault(event,args,'recovery'));
  async function launchVault(event,args,action){
    const {message,detail}={
      recovery:{message:'Open Vault recovery?',
        detail:'Close other private terminals first. Enter recovery keys only in the private terminal. Press Enter at the passkey prompt for recovery options. Opening this tool does not reset or erase anything. Enabled memory can sync after unlock.'},
      memory:{message:'Open encrypted Vault memory?',
        detail:'Close other private terminals first. Previously enabled memory loads and syncs with Google Drive after unlock. Saved messages can be sent to Gemini during chat. Opening this panel does not enable memory.'},
      security:{message:'Open Vault security controls?',
        detail:'Close other private terminals first. Unlock and manage the passkey or idle timeout in the private terminal. Locking applies only to that terminal.'},
      setup:{message:'Set up your local Vault profile?',
        detail:'Close other private terminals first. Use the signed-in Vault account to choose a name, Echo voice and protection. Enter passkeys only in the private terminal. This does not change your web account.'},
      login:{message:'Sign in to SQUARE Vault with Google?',
        detail:'Use the connected Windows project. Close other private terminals first. Google may request your profile, email and hidden app data folder. Login credentials stay in your Windows user folder. Existing profiles still require their configured unlock. This is separate from the Echo web account.'},
    }[action];
    const root=legacy.getRoot();
    const valid=()=>!quitting&&root&&root===legacy.getRoot()&&legacyPage(event)&&
      event.senderFrame===main.webContents.mainFrame&&legacy.status().privateConsole;
    const cancelled={ok:false,text:'Vault terminal was not launched.'};
    if(args.length||vaultPrompt||!valid())return cancelled;
    vaultPrompt=true;
    try{
      const answer=await dialog.showMessageBox(main,{
        type:'question',buttons:['Cancel','Continue in private terminal'],defaultId:0,cancelId:0,
        message,detail
      });
      if(answer.response!==1||!valid())return cancelled;
      return await legacy.openPrivate(action==='login'?true:action);
    }catch{return cancelled;}
    finally{vaultPrompt=false;}
  }
  ipcMain.handle('legacy-private',async event=>{
    if(!legacyPage(event))return {ok:false,text:'Workspace is unavailable in this view.'};
    const decision=await dialog.showMessageBox(main,{type:'question',buttons:['Cancel','Open trusted terminal'],defaultId:0,cancelId:0,message:'Open the original private SQUARE terminal?',detail:'Use its local Google login, Vault unlock, and private skill confirmations. The Echo panel never receives your passkey, credentials, messages, files, or private results.'});
    if(decision.response!==1||!legacyPage(event))return {ok:false,text:'Private terminal was not opened.'};
    return legacy.openPrivate();
  });
  ipcMain.on('echo-ready',event=>{if(localPage(overlay,event)){overlayReady=true;deliverWake();}});
  ipcMain.on('echo-dismiss',(event,id)=>{if(localPage(overlay,event)&&active?.id===id)finish();});
  ipcMain.on('echo-result',(event,id,scores,reason)=>{if(localPage(overlay,event)&&active?.id===id&&active.delivered&&active.camera)receiveResult(scores,typeof reason==='string'?reason.slice(0,90):'');});
  ipcMain.on('echo-pin',(event,id,value)=>{if(localPage(overlay,event)&&active?.id===id&&typeof value==='boolean'){settings.pinned=value;persist();}});
  ipcMain.on('echo-drag',(event,id,kind,x,y)=>{
    if(!localPage(overlay,event)||active?.id!==id||settings.pinned||!Number.isFinite(x)||!Number.isFinite(y))return;
    if(kind==='start')drag={x,y,base:overlay.getBounds()};
    if(kind==='move'||kind==='end'){if(!drag)return;const b=drag.base;const [nx,ny]=clampBounds(b.x+x-drag.x,b.y+y-drag.y,b.width,b.height);overlay.setPosition(nx,ny);if(kind==='end'){drag=null;settings.position={x:nx,y:ny};persist();}}
    if(kind==='cancel'){if(drag){overlay.setPosition(drag.base.x,drag.base.y);drag=null;}}
  });
  createMain();loadOverlay();
  tray=new Tray(nativeImage.createFromPath(path.join(ROOT,'tray.png')).resize({width:32,height:32}));tray.setToolTip('SQUARE · Echo');tray.setContextMenu(Menu.buildFromTemplate([{label:'Open SQUARE',click:()=>main.show()},{label:'Dismiss Echo',click:finish},{label:'Quit',click:()=>app.quit()}]));tray.on('double-click',()=>main.show());
  globalShortcut.register('CommandOrControl+Shift+E',()=>wake('test'));
});
app.on('second-instance',()=>main?.show());
app.on('before-quit',()=>{quitting=true;cancelFaceCheck();cancelEars();resetBrain();legacy.cancel();stopListener();finish();globalShortcut.unregisterAll();});
app.on('window-all-closed',()=>{});
