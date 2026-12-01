// Bounded retry, with the original input and identical safety criteria.
function psWithSegment(model,src,fn,onStatus){
 let first;
 for(let attempt=0;attempt<2;attempt++){
  let r;
  try{r=segmentChecked(model,src);return fn(r);}
  catch(e){if(attempt===1)throw Error('Elaborazione non affidabile dopo due tentativi. '+(e?.message||first?.message||'Conserva l’originale.'));first=e;}
  finally{releaseResult(r);}
  onStatus('Secondo tentativo AI, senza modificare l’originale…');
 }
}
// Pure shutter gate: suppress accidental repeat clicks, without changing the existing handlers.
function psShutterGate(){
 let until=0,stream=null;
 return {allow(now,current){if(!current||!Number.isFinite(now))return false;if(current===stream&&now<until)return false;stream=current;until=now+2500;return true;},reset(){until=0;stream=null;}};
}
function psInstallShutterGuard(){
 const button=document.getElementById('takePhoto'),video=document.getElementById('cameraVideo'),panel=document.getElementById('cameraPanel'),root=document.getElementById('captureScreen');
 const page=panel?.closest?.('.capture-step');
 if(!button||!video||!panel||!root||!page||typeof button.addEventListener!=='function'||typeof video.addEventListener!=='function')return;
 const gate=psShutterGate();
 const visible=()=>![root,page,panel].some(n=>n.classList.contains('hidden'));
 button.addEventListener('click',e=>{
  if(!visible()||button.disabled||!video.srcObject||video.readyState<2||!video.videoWidth||!video.videoHeight||!gate.allow(performance.now(),video.srcObject)){e.preventDefault();e.stopImmediatePropagation();}
 },true);
 for(const name of ['emptied','ended'])video.addEventListener(name,()=>gate.reset());
 let resuming=false;
 document.addEventListener('visibilitychange',async()=>{
  if(document.hidden||resuming||!visible()||!video.srcObject||!video.paused)return;
  const stream=video.srcObject,tracks=typeof stream.getVideoTracks==='function'?stream.getVideoTracks():[];
  if(!tracks.some(t=>t.readyState==='live'&&t.enabled))return;
  resuming=true;try{await video.play();}catch(_){}finally{resuming=false;}
 });
}
