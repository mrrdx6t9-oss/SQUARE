(() => {
  const $=id=>document.getElementById(id);
  const desktop=window.squareHost&&location.protocol==='square:'?window.squareHost:null;
  const config=window.SQUARE_CONFIG;
  const sb=window.supabase&&config?window.supabase.createClient(config.url,config.key,{auth:{persistSession:true,autoRefreshToken:true,detectSessionInUrl:location.protocol==='https:'}}):null;
  let signup=true,user=null,busy=false,launch=false,entry=null,companion=localStorage.getItem('square-companion')==='girl'?'girl':'boy';
  let signedVersion=0,initialSession=Promise.resolve();
  const status=msg=>$('authStatus').textContent=msg;
  function displayHost(state){
    if(!state)return;
    $('listen').checked=state.enabled;$('cameraConsent').checked=state.camera;$('voiceConsent').checked=state.voice;$('desktopStatus').textContent=state.status;
  }
  if(desktop){desktop.status().then(displayHost);desktop.onStatus(displayHost);}
  function setMode(isSignup){
    signup=isSignup;$('accountTitle').textContent=signup?'Create your account':'Sign in';
    $('authSubmit').textContent=signup?'Create account':'Sign in';$('authToggle').textContent=signup?'Already have an account? Sign in':'New here? Create an account';
    $('password').autocomplete=signup?'new-password':'current-password';
  }
  function updateOptions(){
    $('accountSigned').hidden=!user;$('authForm').hidden=!!user;$('authToggle').hidden=!!user;
    $('accountOpen').textContent=user?'Account':'Sign up';
    $('guestNote').textContent=user?'Continue with your account and choose your Echo.':'Continue with an account or explore as a guest.';
    $('launchOptions').hidden=!launch;
    $('continueAccount').hidden=!user;
    // A signed-in user can sign out to enter as a guest instead.
    $('continueGuest').hidden=!!user;$('launchNote').hidden=!!user;
    if(user){$('accountTitle').textContent='Your account';$('signedIn').textContent=user.email||'Signed in';}
    else setMode(signup);
  }
  async function enterSession(session){
    const version=++signedVersion;user=session?.user||null;updateOptions();
    if(!user)return;
    sessionStorage.removeItem('square-guest');$('password').value='';
    const {data,error}=await sb.from('echo_preferences').select('companion').eq('user_id',user.id).maybeSingle();
    if(version!==signedVersion)return;
    if(error){status('Could not load preference. Choose Echo to save again.');return;}
    if(data?.companion){companion=data.companion;localStorage.setItem('square-companion',companion);status('Saved companion: Echo '+(companion==='girl'?'Girl':'Boy'));}
    else status('Choose Echo to complete setup.');
    if(desktop)displayHost(await desktop.configure({companion}));
  }
  function openAccount(forLaunch){
    launch=forLaunch;entry=null;status('');
    if(!user)setMode(true);
    updateOptions();if(!$('account').open)$('account').showModal();
    if(!user)$('email').focus();
  }
  $('accountOpen').onclick=()=>openAccount(false);
  $('accountClose').onclick=()=>$('account').close();
  $('authToggle').onclick=()=>{setMode(!signup);status('');};
  $('guestMode').onclick=async()=>{await initialSession;openAccount(true);};
  function chooseAvatar(){
    $('avatarStatus').textContent='';if(!$('avatarDialog').open)$('avatarDialog').showModal();
  }
  function beginPermissions(kind){
    if(!launch||busy||(kind==='account'&&!user)||(kind==='guest'&&user))return;
    entry=kind;
    $('account').close();
    try{sessionStorage.removeItem('square-launch-hemisphere');}catch{}
    if(desktop){$('nativeAccess').showModal();}
    else if(window.EchoAccess){window.EchoAccess.open(chooseAvatar);}
    else {entry=null;openAccount(true);status('Permissions screen is unavailable. Please reload to continue.');}
  }
  $('continueGuest').onclick=()=>beginPermissions('guest');
  $('continueAccount').onclick=()=>beginPermissions('account');
  $('nativeAccessDone').onclick=()=>{$('nativeAccess').close();chooseAvatar();};
  $('nativeAccessClose').onclick=()=>{$('nativeAccess').close();entry=null;};
  $('avatarClose').onclick=()=>{$('avatarDialog').close();entry=null;try{sessionStorage.removeItem('square-launch-hemisphere');}catch{}};
  $('avatarDialog').addEventListener('close',()=>{window.speechSynthesis?.cancel();entry=null;try{sessionStorage.removeItem('square-launch-hemisphere');}catch{}});
  async function enterEcho(chosen){
    if(busy||!entry)return;
    busy=true;$('guestMode').disabled=true;
    try{
      await initialSession;
      if(!entry||!$('avatarDialog').open)return;
      if((entry==='account'&&!user)||(entry==='guest'&&user)){
        $('avatarDialog').close();openAccount(true);status('Account state changed. Please continue again.');return;
      }
      companion=chosen;
      if(user){
        const {error}=await sb.from('echo_preferences').upsert({user_id:user.id,companion,updated_at:new Date().toISOString()});
        if(error){$('avatarStatus').textContent='Could not save preference. Try again.';return;}
        sessionStorage.removeItem('square-guest');
      }else sessionStorage.setItem('square-guest','1');
      localStorage.setItem('square-companion',companion);
      if(desktop)await desktop.configure({companion});
      if(!entry||!$('avatarDialog').open)return;
      const target=new URL('echo.html?echo='+companion,location.href);
      target.searchParams.set('launch','1');
      location.assign(target.href);
    }catch{$('avatarStatus').textContent='Could not open Echo. Try again.';}
    finally{busy=false;$('guestMode').disabled=false;}
  }
  $('authForm').onsubmit=async event=>{
    event.preventDefault();if(busy)return;
    if(!sb){status('Account service unavailable. Guest mode is available.');return;}
    busy=true;$('authSubmit').disabled=true;status(signup?'Creating account…':'Signing in…');
    try{
      const email=$('email').value.trim(),password=$('password').value;
      const {data,error}=signup?await sb.auth.signUp({email,password}):await sb.auth.signInWithPassword({email,password});
      if(error)throw error;
      if(data.session){await enterSession(data.session);if(!launch)$('account').close();}
      else{setMode(false);status('Check your email and confirm the account, then return here and sign in.');}
    }catch(e){status(e.message||'Account request failed.');}
    finally{busy=false;$('authSubmit').disabled=false;$('password').value='';}
  };
  $('logout').onclick=async()=>{
    if(!sb)return;const {error}=await sb.auth.signOut();if(error){status(error.message);return;}
    sessionStorage.removeItem('square-guest');user=null;++signedVersion;setMode(false);updateOptions();status('Signed out.');
    if(desktop)displayHost(await desktop.configure({enabled:false,camera:false}));
  };
  document.querySelectorAll('#choices a').forEach((link,i)=>link.onclick=e=>{e.preventDefault();if($('avatarDialog').open)enterEcho(i?'girl':'boy');});
  if(desktop){
    for(const [id,key] of [['listen','enabled'],['cameraConsent','camera'],['voiceConsent','voice']])$(id).onchange=async()=>displayHost(await desktop.configure({[key]:$(id).checked}));
    $('testEcho').onclick=async()=>{displayHost(await desktop.configure({companion,camera:$('cameraConsent').checked,voice:$('voiceConsent').checked}));await desktop.test();};
  }
  updateOptions();
  if(sb){initialSession=sb.auth.getSession().then(({data,error})=>{if(error)status('Session unavailable. Sign in or explore as guest.');else if(data.session)return enterSession(data.session);}).catch(()=>status('Session unavailable. Guest mode is available.'));sb.auth.onAuthStateChange((event,session)=>{if(event==='PASSWORD_RECOVERY'||event==='SIGNED_IN'||event==='SIGNED_OUT')setTimeout(()=>{if(event==='SIGNED_OUT'&&!user)return;enterSession(session).catch(()=>status('Account service unavailable.'));},0);});}
})();
