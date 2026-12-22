(() => {
  if (!['https:', 'http:'].includes(location.protocol) || (typeof standalone!=='undefined'&&standalone) || window.top !== window) return;
  const landing=!!document.getElementById('landingHome');
  // Public Web OAuth ID only. Never include a Google client secret here.
  const driveClientId="73927625990-tj1jb34d0g65crd7do0i1bvvf0fbousv.apps.googleusercontent.com";
  if(driveClientId){
    const sdk=document.createElement("script");
    sdk.src="https://accounts.google.com/gsi/client";sdk.async=true;document.head.append(sdk);
  }
  const gate=document.createElement('dialog');
  gate.id='accessGate';
  gate.setAttribute('aria-labelledby','accessTitle');
  const items=[
    ['camera','Camera','Check camera access','#86e9ff','M3 6h11v12H3z M14 10l7-4v12l-7-4'],
    ['location','Location','Match your season','#96efbd','M20 10c0 5-8 12-8 12S4 15 4 10a8 8 0 0 1 16 0 M15 10a3 3 0 1 1-6 0 3 3 0 1 1 6 0'],
    ['drive','Google Drive','App data consent check','#ffda92','M8 3h8l6 11-4 7H6l-4-7z M8 3l6 11h8 M6 21l6-11 M10 14h4'],
    ['microphone','Microphone','Check voice access','#d0b3ff','M9 5a3 3 0 1 1 6 0v7a3 3 0 1 1-6 0z M5 11a7 7 0 0 0 14 0 M12 18v4 M9 22h6']
  ];
  gate.innerHTML=`
    <div class="accessBrand"><i></i>SQUARE</div>
    ${landing?'<div class="accessHalo" aria-hidden="true"><i></i></div>':'<div class="aura" aria-hidden="true"><canvas width="580" height="440"></canvas></div>'}
    <h1 id="accessTitle">${landing?'Your permissions':('Meet Echo '+(girl?'Girl':'Boy'))}</h1>
    <p>Choose what Echo can access. Everything is optional.</p>
    <div class="accessGrid">${items.map(([id,name,hint,ink,path])=>`
      <button class="accessItem" type="button" data-permission="${id}" style="--ink:${ink}">
        <svg viewBox="0 0 24 24" aria-hidden="true"><path d="${path}"/></svg>
        ${name}<span class="mark" aria-hidden="true">+</span><small>${hint}</small>
      </button>`).join('')}</div>
    <p role="status" id="accessNote"></p>
    <button type="button" id="accessDone">Continue without access<span>→</span></button>`;
  document.body.append(gate);
  const note=gate.querySelector('#accessNote'),done=gate.querySelector('#accessDone');
  const buttons=[...gate.querySelectorAll('.accessItem')];
  if(!driveClientId)gate.querySelector('[data-permission="drive"] small').textContent="Setup pending";
  const again=document.createElement('button');
  again.id='accessAgain';again.textContent='Echo permissions';
  if(!landing)document.getElementById('controls').append(again);

  // Use the original mood renderer as an alpha mask. No face or camera pixels.
  const screen=gate.querySelector('canvas'),out=screen?.getContext('2d');
  const masks=[];
  function silhouette(k){
    if(masks[k])return masks[k];
    const shape=screen.cloneNode(),paint=shape.getContext('2d');
    const saved=[c,W,H];
    try{
      c=paint;W=415;H=610;
      Object.defineProperty(paint,'shadowBlur',{set(){}});
      paint.translate(290,220);paint.scale(1.16,1.16);
      paint.translate(-W/2,k===1?-320:-265);
      robot(k,1);
    }finally{[c,W,H]=saved;}
    paint.resetTransform();
    paint.globalCompositeOperation='source-in';
    paint.fillStyle='#070f26';paint.fillRect(0,0,580,440);
    const rim=screen.cloneNode(),r=rim.getContext('2d');
    for(let j=0;j<16;j++)r.drawImage(shape,3*Math.cos(j*Math.PI/8),3*Math.sin(j*Math.PI/8));
    r.globalCompositeOperation='source-in';
    const line=r.createLinearGradient(100,20,450,400);
    line.addColorStop(0,'#fff');line.addColorStop(.5,scenes[k][1]);line.addColorStop(1,'#fbeaff');
    r.fillStyle=line;r.fillRect(0,0,580,440);
    r.globalCompositeOperation='source-over';r.drawImage(shape,0,0);
    return masks[k]=rim;
  }
  let frame=0,lastMood=-1;
  function animate(now){
    if(!gate.open)return;
    const still=matchMedia('(prefers-reduced-motion: reduce)').matches;
    const tick=still?0:now/3500,k=Math.floor(tick)%5;
    const blend=Math.max(0,(tick%1-.75)*4),v=blend*blend*(3-2*blend);
    if(k!==lastMood){gate.style.setProperty('--glow',scenes[k][1]);lastMood=k;}
    out.clearRect(0,0,580,440);
    out.save();out.translate(290,220+(still?0:Math.sin(now/675)*8));
    const scale=1-.12*Math.sin(Math.PI*v);out.scale(scale,scale);
    out.globalAlpha=1-v;out.drawImage(silhouette(k),-290,-220);
    if(v){out.globalAlpha=v;out.drawImage(silhouette((k+1)%5),-290,-220);}
    out.restore();
    if(!still)frame=requestAnimationFrame(animate);
  }
  let epoch=0,after=null,completed=false;
  function open(onDone=null){
    if(gate.open)return;
    after=typeof onDone==='function'?onDone:null;completed=false;
    note.textContent='Camera and microphone checks stop immediately. Location only sets your seasonal hemisphere.';
    gate.showModal();done.focus({preventScroll:true});if(!landing)animate(performance.now());
  }
  gate.onclose=()=>{epoch++;cancelAnimationFrame(frame);buttons.forEach(b=>b.disabled=false);const next=completed?after:null;if(landing&&!completed){try{sessionStorage.removeItem('square-launch-hemisphere');}catch{}}after=null;completed=false;next?.();};
  done.onclick=()=>{completed=true;gate.close();};
  again.onclick=()=>open();
  window.EchoAccess={open};
  async function request(kind,active){
    if(kind==='location'){
      if(!navigator.geolocation)throw Error('unsupported');
      const pos=await new Promise((ok,no)=>navigator.geolocation.getCurrentPosition(ok,no,{timeout:10000,maximumAge:300000,enableHighAccuracy:false}));
      if(active()){
        const hem=pos.coords.latitude<0?-1:1;
        if(typeof landing!=='undefined'&&landing){try{sessionStorage.setItem('square-launch-hemisphere',String(hem));}catch{}}
        else {latitude=hem;applyTheme();}
      }
      return 'Hemisphere set';
    }
    if(kind==='drive'){
      const id=driveClientId;
      if(!id)throw Error('drive');
      const oauth=window.google?.accounts?.oauth2;
      if(!oauth)throw Error('unavailable');
      const scope='https://www.googleapis.com/auth/drive.appdata';
      await new Promise((ok,no)=>{
        const client=oauth.initTokenClient({client_id:id,scope,include_granted_scopes:false,
          callback:r=>r?.access_token&&!r.error&&oauth.hasGrantedAllScopes(r,scope)?ok():no(Error('denied')),
          error_callback:()=>no(Error('denied'))});
        client.requestAccessToken();
      });
      return 'Permission checked';
    }
    if(!navigator.mediaDevices?.getUserMedia)throw Error('unsupported');
    const stream=await navigator.mediaDevices.getUserMedia({video:kind==='camera',audio:kind==='microphone'});
    for(const track of stream.getTracks())track.stop();
    return 'Checked · stopped';
  }
  for(const b of buttons)b.onclick=async()=>{
    const current=++epoch,active=()=>gate.open&&current===epoch;
    buttons.forEach(el=>el.disabled=true);
    const kind=b.dataset.permission;
    note.textContent='Check the permission prompt. You can continue without granting access.';
    try{
      const result=await request(kind,active);
      if(!active())return;
      b.classList.add('approved');b.querySelector('.mark').textContent='✓';
      b.querySelector('small').textContent=result;
      note.textContent=kind==='location'?'Only the hemisphere is kept for this setup.':kind==='drive'?'Google approved app data access. This check keeps no token and reads no files.':'Check complete. Nothing was recorded or uploaded.';
    }catch(err){
      if(!active())return;
      b.classList.remove('approved');b.querySelector('.mark').textContent='↻';
      b.querySelector('small').textContent=err.message==='drive'?'Setup pending':'Try again';
      note.textContent=err.message==='drive'?'Drive needs a Google web client. No files have been accessed.':
        err.name==='NotAllowedError'||err.code===1?'Access declined. You can change this in browser settings.':'Access unavailable. Check your browser or device, or continue without it.';
    }finally{
      if(active()){
        buttons.forEach(el=>el.disabled=false);
        done.firstChild.textContent=gate.querySelector('.approved')?'Continue with Echo':'Continue without access';
      }
    }
  };
  if(!landing&&new URLSearchParams(location.search).get('access')==='1'){
    const url=new URL(location.href);url.searchParams.delete('access');history.replaceState(history.state,'',url);
    open();
  }
})();
