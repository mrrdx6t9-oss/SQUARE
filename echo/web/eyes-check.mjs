import {createCapture,MAX_FACES} from './eyes-check-core.mjs';
const video=document.createElement('video');
video.muted=true;video.playsInline=true;
const preview=document.querySelector('#preview'),ctx=preview.getContext('2d'),status=document.querySelector('#status'),count=document.querySelector('#count');
const start=document.querySelector('#start'),stop=document.querySelector('#stop');
const capture=createCapture({
  loadModel:async()=>{
    const {FaceLandmarker,FilesetResolver}=await import('./vision/vision_bundle.mjs');
    const files=await FilesetResolver.forVisionTasks(new URL('./vision/wasm',location.href).href);
    return FaceLandmarker.createFromOptions(files,{
      baseOptions:{modelAssetPath:new URL('./vision/face_landmarker.task',location.href).href,delegate:'CPU'},
      runningMode:'VIDEO',numFaces:MAX_FACES,outputFaceBlendshapes:false,outputFacialTransformationMatrixes:false,
      minFaceDetectionConfidence:.65,minFacePresenceConfidence:.65,minTrackingConfidence:.6
    });
  },
  getStream:()=>navigator.mediaDevices.getUserMedia({audio:false,video:{width:{ideal:640,max:960},height:{ideal:480,max:720},facingMode:'user'}}),
  video,
  onStatus:text=>{status.textContent=text;status.classList.toggle('live',text.startsWith('Camera on'));},
  onClear:()=>{ctx.clearRect(0,0,preview.width,preview.height);count.textContent='—';preview.hidden=true;stop.disabled=true;},
  onFrame:(frame,boxes)=>{
    if(preview.width!==frame.videoWidth||preview.height!==frame.videoHeight){preview.width=frame.videoWidth;preview.height=frame.videoHeight;}
    const {width:w,height:h}=preview;
    ctx.drawImage(frame,0,0,w,h);ctx.lineWidth=Math.max(2,w/240);
    boxes.forEach((b,i)=>{ctx.strokeStyle=i===0?'#62f0b7':'#6bd9ff';ctx.strokeRect(b.x*w,b.y*h,b.w*w,b.h*h);});
    preview.hidden=false;count.textContent=String(boxes.length);
  }
});
start.onclick=()=>{if(document.hidden||!document.hasFocus())return;start.disabled=true;stop.disabled=false;void capture.start();};
stop.onclick=()=>capture.stop('Camera off · Check ended.');
document.querySelector('#close').onclick=()=>{capture.stop();window.close();};
window.addEventListener('pagehide',()=>capture.stop());
window.addEventListener('blur',()=>capture.stop());
document.addEventListener('visibilitychange',()=>{if(document.hidden)capture.stop();});
