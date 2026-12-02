// 1.0.14: bounded, coordinate-preserving lighting normalization ONLY for inference.
function psRetryInput(src){
 if(!src||!Number.isInteger(src.width)||!Number.isInteger(src.height)||src.width*src.height>2000000||src.width<1||src.height<1)return src;
 const c=document.createElement('canvas');c.width=src.width;c.height=src.height;
 const g=c.getContext('2d',{willReadFrequently:true});g.drawImage(src,0,0);
 const im=g.getImageData(0,0,c.width,c.height),d=im.data,hist=new Uint32Array(256);
 let n=0;
 for(let i=0;i<d.length;i+=4){hist[Math.round(.299*d[i]+.587*d[i+1]+.114*d[i+2])]++;n++;}
 let count=0,median=0;for(;median<255;median++){count+=hist[median];if(count>=n*.5)break;}
 // Lift shadows modestly on dark images; on bright images gently compress highlights.
 const gamma=median<115?.83:median>190?1.12:.94;
 const lut=new Uint8Array(256);for(let i=0;i<256;i++)lut[i]=Math.round(255*Math.pow(i/255,gamma));
 for(let i=0;i<d.length;i+=4)for(let k=0;k<3;k++)d[i+k]=lut[d[i+k]];
 g.putImageData(im,0,0);return c;
}
// Advisory measurements. Do not equate naturally dark skin with underexposure.
function psPhotoMetrics(src,face){
 if(!validFace(face)||!src||src.width<4||src.height<4)return null;
 const w=src.width,h=src.height,d=src.getContext('2d',{willReadFrequently:true}).getImageData(0,0,w,h).data;
 let n=0,dark=0,clip=0,left=0,right=0,nl=0,nr=0,bright=0;
 const x0=Math.max(0,Math.floor((face.x+face.w*.18)*w)),x1=Math.min(w,Math.ceil((face.x+face.w*.82)*w));
 const y0=Math.max(0,Math.floor((face.y+face.h*.18)*h)),y1=Math.min(h,Math.ceil((face.y+face.h*.82)*h));
 const mid=(x0+x1)/2;
 for(let y=y0;y<y1;y++)for(let x=x0;x<x1;x++){const i=4*(y*w+x),v=.299*d[i]+.587*d[i+1]+.114*d[i+2];n++;dark+=v<18;clip+=v>249;bright+=v;if(x<mid){left+=v;nl++;}else{right+=v;nr++;}}
 if(n<80||!nl||!nr)return null;
 const warnings=[];
 if(dark/n>.18)warnings.push('Possibile sottoesposizione');
 if(clip/n>.04)warnings.push('Possibili zone sovraesposte o riflessi');
 if(Math.abs(left/nl-right/nr)>42)warnings.push('Illuminazione non uniforme');
 const detail=psGuideDetail({data:d},w,h,face);
 if(Number.isFinite(detail)&&detail<12)warnings.push('Possibile scarsa nitidezza');
 return {darkFraction:dark/n,clippedFraction:clip/n,mean:bright/n,detail:Number.isFinite(detail)?detail:null,warnings};
}
