import {FaceLandmarker, FilesetResolver} from './vision/vision_bundle.mjs';
const cueNames=new Set(["mouthSmileLeft","mouthSmileRight","mouthFrownLeft","mouthFrownRight","browDownLeft","browDownRight"]);
let epoch=0, currentStream=null, landmarker=null, loading=null;
function getModel() {
  if(landmarker)return Promise.resolve(landmarker);
  if(!loading)loading=(async()=>{
    const files=await FilesetResolver.forVisionTasks(new URL('./vision/wasm',location.href).href);
    landmarker=await FaceLandmarker.createFromOptions(files,{
      baseOptions:{modelAssetPath:new URL('./vision/face_landmarker.task',location.href).href,delegate:'CPU'},
      runningMode:'VIDEO',numFaces:1,outputFaceBlendshapes:true,
      minFaceDetectionConfidence:.65,minFacePresenceConfidence:.65,minTrackingConfidence:.6
    });return landmarker;
  })().catch(e=>{loading=null;throw e});
  return loading;
}
export function stop(){epoch++;if(currentStream){currentStream.getTracks().forEach(t=>t.stop());currentStream=null;}}
export async function sample() {
  stop();const id=epoch;const video=document.createElement('video');video.muted=true;video.playsInline=true;
  let stream;
  try{
    const model=await getModel();if(id!==epoch)return {scores:null,reason:'Cancelled'};
    stream=await navigator.mediaDevices.getUserMedia({audio:false,video:{width:{ideal:640},height:{ideal:480},facingMode:'user'}});
    if(id!==epoch){stream.getTracks().forEach(t=>t.stop());return {scores:null,reason:'Cancelled'};}
    currentStream=stream;video.srcObject=stream;
    let playTimer;try{await Promise.race([video.play(),new Promise((_,reject)=>{playTimer=setTimeout(()=>reject(Error("Camera playback timeout")),3000)})]);}finally{clearTimeout(playTimer);}
    const sums={};let frames=0;const started=performance.now();
    while(id===epoch&&performance.now()-started<2600){
      if(video.readyState>=2){
        const result=model.detectForVideo(video,performance.now());
        const categories=result.faceBlendshapes?.[0]?.categories;
        if(categories){
          const frame=Object.fromEntries(categories.filter(c=>cueNames.has(c.categoryName)&&Number.isFinite(c.score)&&c.score>=0&&c.score<=1).map(c=>[c.categoryName,c.score]));
          if(Object.keys(frame).length===cueNames.size){frames++;for(const [name,score] of Object.entries(frame))sums[name]=(sums[name]||0)+score;}
        }
      }
      await new Promise(resolve=>setTimeout(resolve,140));
    }
    if(id!==epoch)return {scores:null,reason:'Cancelled'};
    return frames>=3?{scores:Object.fromEntries(Object.entries(sums).map(([k,v])=>[k,v/frames])),reason:'Expression sampled'}:{scores:null,reason:'No clear face'};
  }catch(e){return {scores:null,reason:e.name==='NotAllowedError'?'Camera permission denied':'Camera unavailable'};}
  finally{video.pause();video.srcObject=null;if(stream)stream.getTracks().forEach(t=>t.stop());if(currentStream===stream)currentStream=null;}
}
