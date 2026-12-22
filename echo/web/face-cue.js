(function(root,factory){const api=factory();if(typeof module==='object'&&module.exports)module.exports=api;else root.EchoFaceCue=api;})(typeof window!=='undefined'?window:globalThis,()=>{
// Expression cues are approximate. No identity, diagnosis, or emotion claim.
// A missing, invalid or incomplete sample must not masquerade as neutral.
function classify(scores) {
  if (!scores || typeof scores!=='object' || Array.isArray(scores)) return null;
  const valid=name=>Number.isFinite(scores[name])&&scores[name]>=0&&scores[name]<=1;
  const avg=(l,r)=>valid(l)&&valid(r)?(scores[l]+scores[r])/2:null;
  const smile=avg('mouthSmileLeft','mouthSmileRight');
  const frown=avg('mouthFrownLeft','mouthFrownRight');
  const brow=avg('browDownLeft','browDownRight');
  if(smile===null&&frown===null&&brow===null)return null;
  if(smile!==null&&smile>=.55)return 'playful';
  if((frown!==null&&frown>=.40)||(brow!==null&&brow>=.65&&smile!==null&&smile<.20))return 'caring';
  return 'chill';
}
return {classify};
});
