'use strict';
const {generate,validated}=require('../server/groq.cjs');
// The published URL and public Supabase key are configuration, never secrets.
const AUTH_URL='https://gvsjzyssvdhtszgfxfqk.supabase.co/auth/v1/user';
const PUBLIC_KEY='sb_publishable_bP1yxd7DvDPuV8M0JjwDVA_qjqRtmWe';
function createHandler({env=process.env,fetcher=fetch}={}){
  return async function handler(req,res){
    res.setHeader('Cache-Control','no-store');
    if(req.method!=='POST'){res.setHeader('Allow','POST');return res.status(405).json({ok:false,text:'POST required.'});}
    const key=env.GROQ_API_KEY, allowed=(env.SQUARE_AI_ALLOWED_USER_IDS||'').split(',').map(v=>v.trim()).filter(Boolean);
    if(!key||!allowed.length)return res.status(503).json({ok:false,text:'Groq is not configured for this deployment.'});
    const auth=req.headers.authorization;
    if(typeof auth!=='string'||!/^Bearer [A-Za-z0-9_.-]{20,8192}$/.test(auth))return res.status(401).json({ok:false,text:'Sign in to SQUARE to use AI.'});
    let body=req.body;
    if(typeof body==='string'){if(body.length>90000)return res.status(413).json({ok:false,text:'Request too large.'});try{body=JSON.parse(body);}catch{return res.status(400).json({ok:false,text:'Invalid JSON.'});}}
    if(!validated(body))return res.status(400).json({ok:false,text:'Unsupported chat request.'});
    try{
      const verified=await fetcher(AUTH_URL,{headers:{apikey:PUBLIC_KEY,Authorization:auth},signal:AbortSignal.timeout(5000)});
      if(!verified.ok)return res.status(401).json({ok:false,text:'Session expired. Sign in again.'});
      const user=await verified.json();
      if(!allowed.includes(user?.id))return res.status(403).json({ok:false,text:'This free-tier AI is limited to approved SQUARE accounts.'});
    }catch{return res.status(503).json({ok:false,text:'Could not verify your SQUARE account. Try again.'});}
    const result=await generate(body,key,fetcher);
    return res.status(result.status).json({ok:result.status===200,text:result.text});
  };
}
module.exports=createHandler();
module.exports.createHandler=createHandler;
