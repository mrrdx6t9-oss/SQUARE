const {test}=require('node:test'),assert=require('node:assert/strict');
const {EventEmitter}=require('node:events'),{PassThrough}=require('node:stream');
const Module=require('node:module'),fs=require('node:fs'),os=require('node:os'),path=require('node:path');
test('native Ears confirmation and wake-word microphone handoff (mocked Windows host)',async()=>{
  const root=fs.mkdtempSync(path.join(os.tmpdir(),'square-ears-host-'));
  const handlers={},windows=[],children=[];let choice=0,prompts=0;
  class WC extends EventEmitter{constructor(){super();this.sent=[];}setWindowOpenHandler(){}send(...a){this.sent.push(a);}}
  class Window extends EventEmitter{constructor(opts){super();this.webContents=new WC();windows.push(this);}setAlwaysOnTop(){}setPosition(){}show(){}hide(){}loadURL(url){this.url=url;return Promise.resolve();}isDestroyed(){return false;}}
  class Tray extends EventEmitter{setToolTip(){}setContextMenu(){}}
  class Child extends EventEmitter{
    constructor(args){super();this.script=path.basename(args[args.indexOf('-File')+1]);this.stdout=new PassThrough();this.stderr=new PassThrough();this.killed=false;children.push(this);}
    kill(){this.killed=true;setImmediate(()=>this.emit('close',1));return true;}
    finish(text){this.stdout.write(text);this.emit('close',0);}
  }
  const app=new EventEmitter();Object.assign(app,{requestSingleInstanceLock:()=>true,whenReady:()=>Promise.resolve(),getPath:()=>root,quit(){}});
  const electron={app,BrowserWindow:Window,ipcMain:{handle:(n,f)=>handlers[n]=f,on(){}},session:{defaultSession:{setPermissionRequestHandler(){},setPermissionCheckHandler(){}}},screen:{getPrimaryDisplay:()=>({workArea:{x:0,y:0,width:1600,height:900}}),getDisplayNearestPoint:()=>({workArea:{x:0,y:0,width:1600,height:900}})},Tray,Menu:{buildFromTemplate:x=>x},nativeImage:{createFromPath:()=>({resize:()=>null})},protocol:{registerSchemesAsPrivileged(){},handle(){}},net:{},shell:{},globalShortcut:{register(){},unregisterAll(){}},dialog:{showMessageBox:async()=>{prompts++;return {response:choice};}}};
  const load=Module._load,platform=Object.getOwnPropertyDescriptor(process,'platform');
  Module._load=function(name,...args){if(name==='electron')return electron;if(name==='node:child_process')return {spawn:(_,argv)=>new Child(argv)};return load.call(this,name,...args);};
  Object.defineProperty(process,'platform',{...platform,value:'win32'});
  try{
    require('../desktop/main.cjs');await new Promise(r=>setImmediate(r));
    const [main,overlay]=windows;
    const index={sender:main.webContents,senderFrame:{url:'square://app/index.html'}};
    const page={sender:main.webContents,senderFrame:{url:'square://app/echo.html?echo=boy'}};
    main.webContents.mainFrame=page.senderFrame;
    const over={sender:overlay.webContents,senderFrame:{url:overlay.url}};
    assert.equal((await handlers['ears-start'](over)).ok,false);assert.equal(prompts,0);
    handlers['host-configure'](index,{enabled:true,voice:false});assert.equal(children[0].script,'reco.ps1');
    assert.equal((await handlers['ears-start'](page)).status,'cancelled');assert.equal(children.length,1);assert.equal(children[0].killed,false);
    choice=1;const pending=handlers['ears-start'](page);assert.equal((await handlers['ears-start'](page)).status,'busy');
    for(let n=0;n<20&&!children.some(c=>c.script==='dictate.ps1');n++)await new Promise(r=>setImmediate(r));
    assert.equal(children[0].killed,true);assert.equal(children[1].script,'dictate.ps1');
    // No new overlay or wake listener may start during dictation.
    assert.equal(handlers['host-test'](index),false);
    children[1].finish('READY\n{"status":"ok","text":"Hello Echo"}\n');
    assert.deepEqual(await pending,{ok:true,status:'ok',text:'Hello Echo'});
    assert.equal(children[2].script,'reco.ps1');
    // Navigation aborts the request and restarts only the previously enabled wake listener.
    const p2=handlers['ears-start'](page);
    for(let n=0;n<20&&children.length<4;n++)await new Promise(r=>setImmediate(r));
    assert.equal(children[3].script,'dictate.ps1');
    main.webContents.emit('did-start-navigation');
    assert.equal((await p2).status,'cancelled');
    assert.equal(children[4].script,'reco.ps1');
    app.emit('before-quit');assert.equal(children[4].killed,true);
  }finally{Module._load=load;Object.defineProperty(process,'platform',platform);fs.rmSync(root,{recursive:true,force:true});}
});
