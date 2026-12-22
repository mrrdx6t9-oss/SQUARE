'use strict';
const {createHmac}=require('node:crypto');
const {isIP}=require('node:net');
const {generate,validated}=require('../server/groq.cjs');
const QUOTA_URL='https://gvsjzyssvdhtszgfxfqk.supabase.co/rest/v1/rpc/square_consume_guest_quota';
function network(ip){
  if(typeof ip!=='string'||ip!==ip.trim()||!isIP(ip))return null;
  if(isIP(ip)===4)return ip;
  let v=ip.toLowerCase();
  if(v.includes('.')){
    const i=v.lastIndexOf(':'),n=v.slice(i+1).split('.').map(Number);
    v=v.slice(0,i+1)+((n[0]<<8)|n[1]).toString(16)+':'+((n[2]<<8)|n[3]).toString(16);
  }
  const [left,right]=v.split('::'),a=left?left.split(':'):[],b=right?right.split(':'):[];
  const parts=(right===undefined?a:[...a,...Array(8-a.length-b.length).fill('0'),...b]).map(x=>parseInt(x,16));
  if(parts.length!==8)return null;
  if(parts.slice(0,5).every(n=>n===0)&&parts[5]===65535)return [(parts[6]>>8)&255,parts[6]&255,(parts[7]>>8)&255,parts[7]&255].join('.');
  return parts.slice(0,4).map(x=>x.toString(16)).join(':')+'::/64';
}
function guestBody(body){
  if(!body||Object.keys(body).sort().join(',')!=='history,mode,mood,text'||!validated(body))return false;
  if(body.text.length>800||body.history.length>3)return false;
  return body.history.every(x=>!Object.hasOwn(x,'attachment')&&x.prompt.length<=800)&&body.history.reduce((n,x)=>n+x.prompt.length+x.reply.length,0)<=2400;
}
function createHandler({env=process.env,fetcher=fetch}={}){
  return async function handler(req,res){
    res.setHeader('Cache-Control','no-store');
    if(req.method!=='POST'){res.setHeader('Allow','POST');return res.status(405).json({ok:false,text:'POST required.'});}
    const key=env.GROQ_API_KEY,quotaKey=env.SQUARE_GUEST_QUOTA_KEY,salt=env.SQUARE_GUEST_IP_SALT;
    if(env.VERCEL!=='1'||env.SQUARE_GUEST_ENABLED!=='1'||!key||!quotaKey?.startsWith('sb_secret_')||typeof salt!=='string'||salt.length<32)return res.status(503).json({ok:false,text:'Guest AI is not enabled yet. Please try again later.'});
    // Only trust the platform-provided header, not a body field or forwarded chain.
    const ip=network(req.headers['x-vercel-forwarded-for']);
    if(!ip)return res.status(503).json({ok:false,text:'Could not establish a guest quota. Please try again later.'});
    let body=req.body;
    if(typeof body==='string'){if(body.length>18000)return res.status(413).json({ok:false,text:'Guest message too large.'});try{body=JSON.parse(body);}catch{return res.status(400).json({ok:false,text:'Invalid JSON.'});}}
    if(!guestBody(body))return res.status(400).json({ok:false,text:'Guest chat supports short text messages and recent text context only.'});
    const bucket=createHmac('sha256',salt).update(ip).digest('hex');
    try{
      const r=await fetcher(QUOTA_URL,{method:'POST',headers:{apikey:quotaKey,'Content-Type':'application/json'},body:JSON.stringify({p_bucket:bucket}),signal:AbortSignal.timeout(5000)});
      if(!r.ok)throw Error('quota');
      const quota=await r.json();
      if(quota?.allowed===false){
        if(quota.reason==='cooldown'){const wait=Math.max(1,Math.min(30,Number(quota.retry_after)||30));res.setHeader('Retry-After',String(wait));return res.status(429).json({ok:false,text:'Wait '+wait+' seconds before your next guest message.'});}
        if(quota.reason==='daily'||quota.reason==='global')return res.status(429).json({ok:false,text:quota.reason==='daily'?'Guest daily limit reached (4 messages per network). Sign in or return tomorrow.':'The shared guest AI quota is used up for today. Try tomorrow.'});
        throw Error('invalid quota');
      }
      if(quota?.allowed!==true||!Number.isInteger(quota.remaining)||quota.remaining<0||quota.remaining>3)throw Error('invalid quota');
      const result=await generate(body,key,fetcher,{maxCompletionTokens:768});
      return res.status(result.status).json({ok:result.status===200,text:result.text,remaining:quota.remaining});
    }catch{return res.status(503).json({ok:false,text:'Guest quota could not be verified. No AI request was made. Try again later.'});}
  };
}
module.exports=createHandler();
module.exports.createHandler=createHandler;
module.exports.network=network;
module.exports.guestBody=guestBody;
