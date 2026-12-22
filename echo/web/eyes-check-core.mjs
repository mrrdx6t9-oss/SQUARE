// Face presence and geometry only. No expression, identity, or mood inference.
export const MAX_FACES=4;
const clamp=n=>Math.max(0,Math.min(1,n));
export function faceBoxes(result){
  if(!Array.isArray(result?.faceLandmarks))return [];
  const boxes=[];
  for(const points of result.faceLandmarks.slice(0,MAX_FACES)){
    if(!Array.isArray(points)||points.length<8)continue;
    const valid=points.filter(p=>Number.isFinite(p?.x)&&Number.isFinite(p?.y));
    if(valid.length!==points.length)continue;
    let loX=1,loY=1,hiX=0,hiY=0;
    for(const p of valid){loX=Math.min(loX,p.x);hiX=Math.max(hiX,p.x);loY=Math.min(loY,p.y);hiY=Math.max(hiY,p.y);}
    const x=clamp(loX),y=clamp(loY),w=clamp(hiX)-x,h=clamp(hiY)-y;
    if(w>=.025&&h>=.025)boxes.push({x,y,w,h});
  }
  return boxes.sort((a,b)=>b.w*b.h-a.w*a.h);
}
const release=s=>{try{s?.getTracks().forEach(t=>t.stop());}catch{}};
const close=m=>{try{m?.close();}catch{}};
// Dependency injection keeps hardware-free lifecycle tests deterministic.
export function createCapture({loadModel,getStream,video,onStatus,onFrame,onClear,now=()=>performance.now(),schedule=fn=>setTimeout(fn,150),cancel=clearTimeout}){
  let running=false,used=false,model=null,stream=null,timer=null,lastTime=-1;
  function stop(message='Camera off'){
    if(!running)return;
    running=false;if(timer!==null)cancel(timer);
    release(stream);stream=null;close(model);model=null;
    try{video.pause();video.srcObject=null;}catch{}
    onClear();onStatus(message);
  }
  function loop(){
    if(!running)return;
    try{
      if(video.readyState>=2&&video.videoWidth&&video.videoHeight&&video.currentTime!==lastTime){
        lastTime=video.currentTime;
        onFrame(video,faceBoxes(model.detectForVideo(video,now())));
      }
      timer=schedule(loop);
    }catch{stop('Face detection unavailable. Camera off.');}
  }
  async function start(){
    if(used)return false;
    used=true;running=true;onStatus('Loading local face model…');
    try{
      const loaded=await loadModel();
      if(!running){close(loaded);return false;}
      model=loaded;onStatus('Opening camera…');
      const acquired=await getStream();
      if(!running){release(acquired);return false;}
      stream=acquired;
      for(const track of stream.getTracks())track.addEventListener?.('ended',()=>stop('Camera disconnected.'));
      video.srcObject=stream;await video.play();
      if(!running)return false;
      onStatus('Camera on · Live face detection');loop();return true;
    }catch(error){
      if(running)stop(error?.name==='NotAllowedError'?'Camera permission denied. Camera off.':'Camera or face model unavailable. Camera off.');
      return false;
    }
  }
  return {start,stop};
}
