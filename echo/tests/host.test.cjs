const {test}=require('node:test');const assert=require('node:assert/strict');const {EventEmitter}=require('node:events');const Module=require('node:module');const fs=require('node:fs');const os=require('node:os');const path=require('node:path');
test('desktop host gates wake session, camera, movement and dismissal',async()=>{
  const root=fs.mkdtempSync(path.join(os.tmpdir(),'square-test-'));
  const handlers={},events={},windows=[];
  let permissionRequest, consent=0;
  class WC extends EventEmitter{constructor(){super();this.sent=[];}setWindowOpenHandler(){}send(...a){this.sent.push(a);}}
  class Window extends EventEmitter{constructor(opts){super();this.webContents=new WC();this.bounds={x:0,y:0,width:opts.width,height:opts.height};this.showing=false;windows.push(this);}setAlwaysOnTop(){}setPosition(x,y){Object.assign(this.bounds,{x,y});}getBounds(){return {...this.bounds};}show(){this.showing=true;}showInactive(){this.show();}hide(){this.showing=false;}loadURL(u){this.url=u;return Promise.resolve();}isDestroyed(){return false;}destroy(){this.emit('closed');}}
  class Tray extends EventEmitter{setToolTip(){}setContextMenu(){}}
  const app=new EventEmitter();Object.assign(app,{requestSingleInstanceLock:()=>true,whenReady:()=>Promise.resolve(),getPath:()=>root,quit(){}});
  const area={workArea:{x:0,y:0,width:1600,height:900}};
  const electron={app,dialog:{showMessageBox:async()=>({response:consent})},BrowserWindow:Window,ipcMain:{handle:(name,fn)=>handlers[name]=fn,on:(name,fn)=>events[name]=fn},session:{defaultSession:{setPermissionRequestHandler:f=>permissionRequest=f,setPermissionCheckHandler(){}}},screen:{getDisplayNearestPoint:()=>area,getPrimaryDisplay:()=>area},Tray,Menu:{buildFromTemplate:x=>x},nativeImage:{createFromPath:()=>({resize:()=>null})},protocol:{registerSchemesAsPrivileged(){},handle(){}},net:{},shell:{},globalShortcut:{register(){},unregisterAll(){}}};
  const original=Module._load;Module._load=function(name,...args){if(name==='electron')return electron;return original.call(this,name,...args);};
  try{
    require('../desktop/main.cjs');
    await new Promise(resolve=>setImmediate(resolve));
    const [main,overlay]=windows;const event=w=>({sender:w.webContents,senderFrame:{url:w.url}});
    const appEvt=event(main), overEvt=event(overlay);
    assert.equal(handlers['host-status'](appEvt).camera,false);
    assert.equal(handlers['eyes-sample'](appEvt).ok,false);
    assert.equal(handlers['eyes-sample'](overEvt).ok,false);
    assert.equal(handlers['legacy-status'](appEvt),null);
    assert.equal(handlers['legacy-status'](overEvt),null);
    assert.equal(handlers['ears-status'](appEvt),null);
    assert.equal(handlers['ears-status'](overEvt),null);
    assert.equal(handlers['brain-status'](overEvt),null);
    assert.equal((await handlers['brain-start'](overEvt)).ok,false);
    assert.equal((await handlers['ears-start'](overEvt)).ok,false);
    assert.equal(handlers['ears-cancel'](overEvt),false);
    const echoEvt={sender:main.webContents,senderFrame:{url:'square://app/echo.html?echo=girl'}};
    main.webContents.mainFrame=echoEvt.senderFrame;
    assert.equal(typeof handlers['legacy-status'](echoEvt).available,'boolean');
    assert.equal(handlers['eyes-sample'](echoEvt).ok,false);
    assert.match(handlers['eyes-sample'](echoEvt).text,/camera permission/);
    assert.equal(handlers['ears-status'](echoEvt).supported,process.platform==='win32');
    assert.equal(handlers['ears-status']({...echoEvt,senderFrame:{url:echoEvt.senderFrame.url}}),null);
    assert.equal(handlers['legacy-status']({...echoEvt,senderFrame:{url:echoEvt.senderFrame.url}}),null);
    assert.equal(handlers['brain-status']({...echoEvt,senderFrame:{url:echoEvt.senderFrame.url}}),null);
    assert.equal((await handlers['brain-ask'](echoEvt,'unapproved',{text:'hello',mode:'friendly',mood:'chill'})).ok,false);
    assert.equal((await handlers['brain-start'](echoEvt)).ok,false);
    consent=1;const brainSession=await handlers['brain-start'](echoEvt);assert.equal(brainSession.ok,true);
    assert.equal(handlers['brain-end'](overEvt,brainSession.id),false);
    main.webContents.emit('did-start-navigation');
    assert.equal((await handlers['brain-ask'](echoEvt,brainSession.id,{text:'hello',mode:'friendly',mood:'chill'})).reset,true);

    assert.equal(await handlers['legacy-run'](overEvt,{kind:'skill',name:'time',text:''}).then(x=>x.ok),false);
    assert.equal(await handlers['legacy-run'](echoEvt,{kind:'skill',name:'gmail',text:''}).then(x=>x.ok),false);
    events['echo-ready'](overEvt);
    assert.equal(overlay.showing,false);
    assert.equal(handlers['host-test'](overEvt),false);
    assert.equal(handlers['host-test'](appEvt),true);
    assert.equal(overlay.showing,true);
    const wake=overlay.webContents.sent.find(e=>e[1].type==='wake')[1];assert.equal(wake.camera,false);
    assert.equal(overlay.webContents.sent.find(e=>e[1].type==='mood')[1].mood,'chill');
    const b=overlay.getBounds();
    events['echo-drag'](overEvt,'stale','start',5,5);events['echo-drag'](overEvt,'stale','move',-70,-45);assert.deepEqual(overlay.getBounds(),b);
    events['echo-drag'](overEvt,wake.id,'start',100,100);events['echo-drag'](overEvt,wake.id,'end',20,40);assert.equal(overlay.getBounds().x,b.x-80);
    events['echo-dismiss'](overEvt,wake.id);assert.equal(overlay.showing,false);
    handlers['host-configure'](appEvt,{camera:true,voice:false});assert.equal(handlers['host-test'](appEvt),true);
    const wake2=overlay.webContents.sent.filter(e=>e[1].type==='wake').at(-1)[1];
    assert.equal(wake2.camera,true);
    const permits=(wc,types)=>{let allowed;permissionRequest(wc,'media',r=>allowed=r,{mediaTypes:types});return allowed;};
    assert.equal(permits(main.webContents,['video']),false);assert.equal(permits(overlay.webContents,['audio']),false);assert.equal(permits(overlay.webContents,['video']),true);
    events['echo-result'](overEvt,wake2.id,{mouthSmileLeft:.8,mouthSmileRight:.8},'test');assert.equal(overlay.webContents.sent.filter(e=>e[1].type==='mood').at(-1)[1].mood,'playful');assert.equal(permits(overlay.webContents,['video']),false);
    events['echo-dismiss'](overEvt,wake2.id);assert.equal(overlay.showing,false);
    // The full desktop may request a single sample using the existing camera permission.
    const sample=handlers['eyes-sample'](echoEvt);assert.equal(sample.ok,true);
    assert.equal(handlers['eyes-sample'](echoEvt).ok,false);
    assert.equal(handlers['eyes-cancel'](overEvt,sample.id),false);
    assert.equal(handlers['eyes-cancel'](echoEvt,'wrong-id'),false);
    assert.equal(permits(main.webContents,['video']),false);assert.equal(permits(overlay.webContents,['video']),true);
    events['echo-result'](overEvt,'stale',{mouthFrownLeft:.8,mouthFrownRight:.8},'ignored');
    assert.equal(overlay.showing,true);
    events['echo-result'](overEvt,sample.id,{mouthFrownLeft:.8,mouthFrownRight:.8,privateValue:123},'private reason');
    assert.equal(overlay.showing,false);assert.equal(permits(overlay.webContents,['video']),false);
    const cue=main.webContents.sent.filter(e=>e[0]==='eyes-state').at(-1)[1];
    assert.deepEqual(cue,{phase:'end',id:sample.id,mood:'caring'});
    const absent=handlers['eyes-sample'](echoEvt);events['echo-result'](overEvt,absent.id,{},'no face');
    assert.deepEqual(main.webContents.sent.filter(e=>e[0]==='eyes-state').at(-1)[1],{phase:'end',id:absent.id,mood:null});
    const cancelled=handlers['eyes-sample'](echoEvt);assert.equal(handlers['eyes-cancel'](echoEvt,cancelled.id),true);
    assert.equal(main.webContents.sent.filter(e=>e[0]==='eyes-state').at(-1)[1].cancelled,true);
    const navigation=handlers['eyes-sample'](echoEvt);assert.equal(navigation.ok,true);
    main.webContents.emit('did-start-navigation');assert.equal(overlay.showing,false);
    assert.equal(permits(overlay.webContents,['video']),false);
    app.emit('before-quit');
  }finally{Module._load=original;fs.rmSync(root,{recursive:true,force:true});}
});
