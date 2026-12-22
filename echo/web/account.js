(() => {
  const $=id=>document.getElementById(id);
  const desktop=window.squareHost&&location.protocol==='square:'?window.squareHost:null;
  const config=window.SQUARE_CONFIG;
  const sb=window.supabase&&config?window.supabase.createClient(config.url,config.key,{auth:{persistSession:true,autoRefreshToken:true,detectSessionInUrl:location.protocol==='https:'}}):null;
  let signup=true,user=null,guest=sessionStorage.getItem("square-guest")==="1",busy=false,companion=localStorage.getItem('square-companion')==='girl'?'girl':'boy';
  let signedVersion=0,initialSession=Promise.resolve();
  const status=msg=>$('authStatus').textContent=msg;
  const reveal=()=>{
    $('hero').textContent='Meet your Echo.';$('intro').textContent='Choose a companion, then start chatting.';
    $('choices').hidden=false;$('desktopPanel').hidden=!desktop;
  };
  function hide(){
    $('hero').textContent='Meet your Echo.';$('intro').textContent='Choose a companion, then start chatting.';$('choices').hidden=false;$('desktopPanel').hidden=!desktop;
  }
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
  async function enterSession(session){
    const version=++signedVersion;
    user=session?.user||null;$('accountSigned').hidden=!user;$('authForm').hidden=!!user;$('authToggle').hidden=!!user;$('accountOpen').textContent=user?'Account':'Sign up';$('guestMode').textContent=user?'Continue to Echo →':'Chat with Echo →';$('guestNote').textContent=user?'Choose an Echo or continue with your saved preference.':'No account needed · Guest quota applies.';
    if(!user){hide();return;}
    guest=false;sessionStorage.removeItem('square-guest');$('accountTitle').textContent='Your account';$('signedIn').textContent=user.email||'Signed in';$('password').value='';
    reveal();
    const {data,error}=await sb.from('echo_preferences').select('companion').eq('user_id',user.id).maybeSingle();
    if(version!==signedVersion)return;
    if(error){status('Could not load preference. Choose Echo to save again.');return;}
    if(data?.companion){companion=data.companion;localStorage.setItem('square-companion',companion);status('Saved companion: Echo '+(companion==='girl'?'Girl':'Boy'));}
    else status('Choose Echo to complete setup.');
    if(desktop)displayHost(await desktop.configure({companion}));
  }
  $('accountOpen').onclick=()=>{if(!user)setMode(true);$('account').showModal();if(!user)$('email').focus();};
  $('accountClose').onclick=()=>$('account').close();
  $('authToggle').onclick=()=>{setMode(!signup);status('');};
  async function enterEcho(chosen){
    if(busy)return;busy=true;$('guestMode').disabled=true;
    try{
      await initialSession;
      companion=chosen||companion;
      if(user){
        const {error}=await sb.from('echo_preferences').upsert({user_id:user.id,companion,updated_at:new Date().toISOString()});
        if(error){status('Could not save preference: '+error.message);$('account').showModal();return;}
        sessionStorage.removeItem('square-guest');
      }else{guest=true;sessionStorage.setItem('square-guest','1');}
      localStorage.setItem('square-companion',companion);
      if(desktop)await desktop.configure({companion});
      const target=new URL('echo.html?echo='+companion,location.href);
      if(!desktop)target.searchParams.set('access','1');
      location.assign(target.href);
    }catch{status('Could not open Echo. Try again.');$('account').showModal();}
    finally{busy=false;$('guestMode').disabled=false;}
  }
  $('guestMode').onclick=()=>enterEcho();
  $('authForm').onsubmit=async event=>{
    event.preventDefault();if(busy)return;
    if(!sb){status('Account service unavailable. Guest mode is available.');return;}
    busy=true;$('authSubmit').disabled=true;status(signup?'Creating account…':'Signing in…');
    try{
      const email=$('email').value.trim(),password=$('password').value;
      const {data,error}=signup?await sb.auth.signUp({email,password}):await sb.auth.signInWithPassword({email,password});
      if(error)throw error;
      if(data.session){await enterSession(data.session);$('account').close();}
      else{setMode(false);status('Check your email and confirm the account, then return here and sign in.');}
    }catch(e){status(e.message||'Account request failed.');}
    finally{busy=false;$('authSubmit').disabled=false;$('password').value='';}
  };
  $('logout').onclick=async()=>{
    if(!sb)return;const {error}=await sb.auth.signOut();if(error){status(error.message);return;}
    guest=false;sessionStorage.removeItem('square-guest');user=null;++signedVersion;hide();$('accountSigned').hidden=true;$('authForm').hidden=false;$('authToggle').hidden=false;$('guestMode').hidden=false;$('accountOpen').textContent='Sign up';$('guestMode').textContent='Chat with Echo →';$('guestNote').textContent='No account needed · Guest quota applies.';setMode(false);status('Signed out.');
    if(desktop)displayHost(await desktop.configure({enabled:false,camera:false}));
  };
  document.querySelectorAll('#choices a').forEach((link,i)=>link.onclick=e=>{e.preventDefault();enterEcho(i?'girl':'boy');});
  if(desktop){
    for(const [id,key] of [['listen','enabled'],['cameraConsent','camera'],['voiceConsent','voice']])$(id).onchange=async()=>displayHost(await desktop.configure({[key]:$(id).checked}));
    $('testEcho').onclick=async()=>{displayHost(await desktop.configure({companion,camera:$('cameraConsent').checked,voice:$('voiceConsent').checked}));await desktop.test();};
  }
  reveal();
  if(sb){initialSession=sb.auth.getSession().then(({data,error})=>{if(error)status('Session unavailable. Sign in or explore as guest.');else if(data.session)return enterSession(data.session);}).catch(()=>status('Session unavailable. Guest mode is available.'));sb.auth.onAuthStateChange((event,session)=>{if(event==='PASSWORD_RECOVERY'||event==='SIGNED_IN'||event==='SIGNED_OUT')setTimeout(()=>{if(event==='SIGNED_OUT'&&!user)return;enterSession(session);},0);});}
})();

