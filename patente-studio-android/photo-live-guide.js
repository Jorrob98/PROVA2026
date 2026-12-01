// Passive camera guidance. Never changes the capture, camera stream or stored image.
function psGuideClassify(d,w,h,detail){
 if(!Number.isFinite(w)||!Number.isFinite(h)||w<=0||h<=0)return 'waiting';
 if(d&&d.count>1)return 'multiple';
 const f=d&&typeof d==='object'&&('count' in d||'face' in d)?(d.count===1?d.face:null):d;
 if(!f||![f.x,f.y,f.w,f.h].every(Number.isFinite)||f.x<0||f.y<0||f.w<=0||f.h<=0||f.x+f.w>1||f.y+f.h>1)return 'notfound';
 if(f.x<.025||f.y<.025||1-f.x-f.w<.025||1-f.y-f.h<.025)return 'edge';
 const cropW=Math.min(w,h*260/315),cropH=cropW*315/260;
 if(f.w*w/cropW<.27||f.h*h/cropH<.30)return 'far';
 if(f.w*w/cropW>.68||f.h*h/cropH>.78)return 'near';
 if(Math.abs(f.x+f.w/2-.5)>.14||Math.abs(f.y+f.h/2-.45)>.16)return 'center';
 if(Number.isFinite(detail)&&detail<12)return 'detail';
 return 'ready';
}
function psGuideDetail(im,w,h,f){
 if(!im||!im.data||im.data.length!==w*h*4||!validFace(f))return NaN;
 const l=Math.max(1,Math.ceil((f.x+f.w*.18)*w)),r=Math.min(w-1,Math.floor((f.x+f.w*.82)*w));
 const t=Math.max(1,Math.ceil((f.y+f.h*.18)*h)),b=Math.min(h-1,Math.floor((f.y+f.h*.82)*h));
 const d=im.data,gray=i=>.299*d[i*4]+.587*d[i*4+1]+.114*d[i*4+2];
 let n=0,s=0,q=0;for(let y=t;y<b;y++)for(let x=l;x<r;x++){const i=y*w+x,v=4*gray(i)-gray(i-1)-gray(i+1)-gray(i-w)-gray(i+w);s+=v;q+=v*v;n++;}
 return n>=80?Math.max(0,q/n-(s/n)**2):NaN;
}
function psInstallLiveGuide(){
 const video=document.getElementById('cameraVideo'),panel=document.getElementById('cameraPanel'),root=document.getElementById('captureScreen');
 const page=panel?.closest?.('.capture-step'),label=panel?.querySelector?.('.guide-label');
 if(!video||!panel||!root||!page||!label||typeof video.addEventListener!=='function'||typeof MutationObserver!=='function'||typeof engine.detectFace!=='function')return;
 const original=label.textContent,oldColor=label.style.color,oldBg=label.style.backgroundColor;
 const messages={waiting:'INQUADRA IL VISO',notfound:'Viso non rilevato: inquadra il cliente',multiple:'Inquadra una sola persona',edge:'Lascia spazio intorno alla testa',far:'Avvicina il tablet',near:'Allontana leggermente il tablet',center:'Centra il viso',detail:'Possibile scarsa nitidezza: tieni fermo il tablet',ready:'Inquadratura corretta · puoi scattare'};
 let timer=null,running=false,epoch=0,last='',streak=0,sample=null,ctx=null;
 const hidden=e=>e.classList.contains('hidden');
 const active=()=>!document.hidden&&!hidden(root)&&!hidden(page)&&!hidden(panel)&&!!video.srcObject&&!video.paused&&!video.ended&&video.readyState>=2&&video.videoWidth>0&&video.videoHeight>0;
 function paint(k){label.textContent=messages[k];label.style.color='#fff';label.style.backgroundColor=k==='ready'?'#166534':k==='waiting'?'#334155':'#92400e';}
 function stop(){epoch++;if(timer!==null){clearTimeout(timer);timer=null;}last='';streak=0;label.textContent=original;label.style.color=oldColor;label.style.backgroundColor=oldBg;sample=null;ctx=null;}
 function schedule(delay=1250){if(timer===null&&!running&&active())timer=setTimeout(tick,delay);}
 async function tick(){timer=null;if(!active()){stop();return;}if(inFlight){schedule();return;}
  running=true;const e=epoch,stream=video.srcObject,w0=video.videoWidth,h0=video.videoHeight;
  try{
   if(!sample){sample=document.createElement('canvas');ctx=sample.getContext('2d',{willReadFrequently:true});}
   const scale=Math.min(1,320/Math.max(w0,h0));sample.width=Math.max(1,Math.round(w0*scale));sample.height=Math.max(1,Math.round(h0*scale));
   ctx.drawImage(video,0,0,sample.width,sample.height);
   const frame=sample,g=ctx,w=frame.width,h=frame.height;
   const d=await engine.detectFace(frame);
   if(e!==epoch||!active()||video.srcObject!==stream||video.videoWidth!==w0||video.videoHeight!==h0||inFlight)return;
   const f=singleFace(d),detail=f?psGuideDetail(g.getImageData(0,0,w,h),w,h,f):NaN,k=psGuideClassify(d,w,h,detail);
   streak=k===last?streak+1:1;last=k;
   if(k!=='ready'||streak>=2)paint(k);else paint('waiting');
  }catch(_){if(e===epoch&&active()){last='';streak=0;paint('waiting');}}
  finally{running=false;if(active())schedule();else stop();}
 }
 function refresh(){if(!active())stop();else schedule(50);}
 for(const name of ['pause','ended','emptied'])video.addEventListener(name,refresh);
 for(const name of ['playing','loadeddata','resize'])video.addEventListener(name,()=>{stop();if(active())paint('waiting');refresh();});
 document.addEventListener('visibilitychange',refresh);
 const observer=new MutationObserver(refresh);for(const node of [root,page,panel])observer.observe(node,{attributes:true,attributeFilter:['class']});
 refresh();
}
