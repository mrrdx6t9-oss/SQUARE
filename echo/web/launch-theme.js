// Home landscape uses the original seasonal atlas; no location request on load.
(() => {
  const $=id=>document.getElementById(id),names=['Spring','Summer','Autumn','Winter'];
  const dialog=$('themeDialog'),options=[...document.querySelectorAll('[data-theme]')];
  let choice='Auto';const atlas=new Image();
  try{const saved=localStorage.getItem('square-launch-theme');if(['Auto',...names].includes(saved))choice=saved;}catch{}
  function render(){
    const now=new Date(),zone=Intl.DateTimeFormat().resolvedOptions().timeZone;
    const south=/^(Australia|Antarctica)\/|^(Pacific\/(Auckland|Fiji|Tongatapu|Chatham|Apia|Port_Moresby)|America\/(Argentina\/.*|Sao_Paulo|Santiago|Lima|Montevideo|Buenos_Aires)|Asia\/Jakarta|Africa\/(Johannesburg|Harare|Maputo|Nairobi)|Indian\/Mauritius)$/.test(zone);
    const idx=choice==='Auto'?(Math.floor((now.getMonth()+1)/3)+3+(south?2:0))%4:names.indexOf(choice);
    const scene=$('landscape');
    // Crop the selected quadrant to cover the viewport without stretching art.
    if(atlas.naturalWidth&&atlas.naturalHeight&&scene.clientWidth&&scene.clientHeight){
      const qW=atlas.naturalWidth/2,qH=atlas.naturalHeight/2,scale=Math.max(scene.clientWidth/qW,scene.clientHeight/qH);
      const w=qW*scale,h=qH*scale;
      scene.style.backgroundSize=`${w*2}px ${h*2}px`;
      scene.style.backgroundPosition=`${-(idx%2)*w-(w-scene.clientWidth)/2}px ${-Math.floor(idx/2)*h-(h-scene.clientHeight)/2}px`;
    }else scene.style.backgroundPosition=`${(idx%2)*100}% ${Math.floor(idx/2)*100}%`;
    $('homeDate').textContent=names[idx]+' · '+now.toLocaleDateString(undefined,{weekday:'long',month:'long',day:'numeric'});
    options.forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.theme===choice)));
  }
  options.forEach(b=>b.onclick=()=>{choice=b.dataset.theme;try{localStorage.setItem('square-launch-theme',choice);}catch{}render();});
  $('landingThemes').onclick=()=>dialog.showModal();$('themeClose').onclick=()=>dialog.close();
  atlas.onload=render;atlas.src='art/seasons.webp';window.addEventListener('resize',render);render();
})();
