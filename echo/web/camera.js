import {FaceLandmarker, FilesetResolver} from './vision/vision_bundle.mjs';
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
    stream=await navigator.mediaDevices.getUserMedia({audio:false,video:{width:{ideal:640},height:{ideal:480},facingMode:'user'}});
    if(id!==epoch){stream.getTracks().forEach(t=>t.stop());return {scores:null,reason:'Cancelled'};}
    currentStream=stream;video.srcObject=stream;await video.play();
    const model=await getModel();if(id!==epoch)return {scores:null,reason:'Cancelled'};
    const sums={};let frames=0;const started=performance.now();
    while(id===epoch&&performance.now()-started<2600){
      if(video.readyState>=2){
        const result=model.detectForVideo(video,performance.now());
        const categories=result.faceBlendshapes?.[0]?.categories;
        if(categories){frames++;for(const c of categories)sums[c.categoryName]=(sums[c.categoryName]||0)+c.score;}
      }
      await new Promise(resolve=>setTimeout(resolve,140));
    }
    if(id!==epoch)return {scores:null,reason:'Cancelled'};
    return frames>=3?{scores:Object.fromEntries(Object.entries(sums).map(([k,v])=>[k,v/frames])),reason:'Expression sampled'}:{scores:null,reason:'No clear face · neutral mood'};
  }catch(e){return {scores:null,reason:e.name==='NotAllowedError'?'Camera permission denied':'Camera unavailable · neutral mood'};}
  finally{video.pause();video.srcObject=null;if(stream)stream.getTracks().forEach(t=>t.stop());if(currentStream===stream)currentStream=null;}
}
