// A second framing pass only for small faces, using the detected head and hair.
// This works on the current editor crop, not the original camera sensor pixels.
function planFrame(W,H,f,r){
 if(!Number.isInteger(W)||!Number.isInteger(H)||W<1||H<1||!validFace(f))throw Error('Ritaglio non valido.');
 if(f.w>=.34&&f.h>=.35)return null;
 const a=260/315,fx=f.x*W,fy=f.y*H,fw=f.w*W,fh=f.h*H;
 let L=fx-fw*.22,R=fx+fw*1.22,T=fy-fh*.45,B=fy+fh*1.05;
 const hair=r?.confidenceMasks?.[1];
 if(!hair||!Number.isInteger(hair.width)||!Number.isInteger(hair.height)||hair.width<1||hair.height<1||hair.width*hair.height>2000000)throw Error('Contorno capelli non disponibile.');
 const d=hair.getAsFloat32Array();if(d.length!==hair.width*hair.height)throw Error('Contorno capelli incompleto.');
 for(let y=0;y<hair.height;y++)for(let x=0;x<hair.width;x++){
  const v=d[y*hair.width+x];if(!Number.isFinite(v)||v<-.00001||v>1.00001)throw Error('Contorno capelli non valido.');
  if(v<.25)continue;
  const px=(x+.5)*W/hair.width,py=(y+.5)*H/hair.height;
  if(px<fx-fw*.9||px>fx+fw*1.9||py<fy-fh*.9||py>fy+fh*1.12)continue;
  L=Math.min(L,px-W/hair.width);R=Math.max(R,px+W/hair.width);T=Math.min(T,py-H/hair.height);B=Math.max(B,py+H/hair.height);
 }
 // Never tighten a crop if head bounds or their safety margins are outside the source.
 L-=fw*.08;R+=fw*.08;T-=fh*.08;B+=fh*.03;
 if(L<0||R>W||T<0||B>H)throw Error('Testa troppo vicina al bordo: ripeti lo scatto.');
 const limit=Math.min(W,H*a),cw=Math.max(limit/2,fw*2.05,fh*1.95*a,R-L,(B-T)*a);
 if(cw>limit+1e-8)throw Error('Non è possibile ritagliare il volto senza perdere i margini.');
 const ch=cw/a,loX=Math.max(0,R-cw),hiX=Math.min(L,W-cw),loY=Math.max(0,B-ch),hiY=Math.min(T,H-ch);
 if(loX>hiX+1e-8||loY>hiY+1e-8)throw Error('Ritaglio non sicuro: ripeti lo scatto.');
 if(fw/cw<.25||fh/ch<.27)throw Error('Volto troppo lontano: avvicina il tablet e ripeti lo scatto.');
 if(cw>=limit*.98)return null;
 return {x:Math.max(loX,Math.min(hiX,fx+fw/2-cw/2)),y:Math.max(loY,Math.min(hiY,fy-fh*.50)),w:cw,h:ch};
}
function verifyFrame(d,p){
 if(!d||d.count!==1||!validFace(d.face))throw Error('Volto non confermato dopo il ritaglio.');
 const f=d.face;
 if(Math.abs(f.x+f.w/2-p.x-p.w/2)>.12||Math.abs(f.y+f.h/2-p.y-p.h/2)>.12||f.w/p.w<.65||f.w/p.w>1.45||f.h/p.h<.65||f.h/p.h>1.45)throw Error('Ritaglio non coerente: conserva l’originale.');
 return f;
}
