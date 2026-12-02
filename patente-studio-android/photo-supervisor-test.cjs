// Actual generated asset with synthetic Canvas and masks; no inference claims.
const fs=require('fs'),assert=require('node:assert/strict');
function canvas(w=1,h=1,pixels){let data=pixels?new Uint8ClampedArray(pixels):new Uint8ClampedArray(w*h*4);const c={width:w,height:h};c.getContext=()=>({drawImage(src){data=src.getContext().getImageData().data},getImageData(){return{data:new Uint8ClampedArray(data)}},createImageData(w,h){return{data:new Uint8ClampedArray(w*h*4)}},putImageData(im){data=new Uint8ClampedArray(im.data)}});return c;}
const window={PSLocalPhoto:{advanced(){},segmenter(){},detectFace(){}}};window.top=window;const document={getElementById:id=>id==='photoEditor'?{}:null,createElement:()=>canvas()};const s=fs.readFileSync(process.argv[2],'utf8');new Function('window','document',s.replace('engine.psTablet108=true;','window.test={psRetryInput,psPhotoMetrics,psWithSegment};engine.psTablet108=true;'))(window,document);
const {psRetryInput,psPhotoMetrics,psWithSegment}=window.test;
const w=64,h=78,face={x:.25,y:.25,w:.5,h:.4};
function make(fn){const d=new Uint8ClampedArray(w*h*4);for(let y=0;y<h;y++)for(let x=0;x<w;x++){let i=4*(y*w+x);d[i]=d[i+1]=d[i+2]=fn(x,y);d[i+3]=255;}return canvas(w,h,d);}
const pixels=c=>c.getContext().getImageData().data;
for(const value of [0,30,110,150,210,255]){const src=make(()=>value),before=pixels(src),c=psRetryInput(src);assert.notEqual(c,src);assert.equal(c.width,w);assert.equal(c.height,h);assert.deepEqual(pixels(src),before);assert.equal(pixels(c)[3],255);if(value===30||value===110)assert(pixels(c)[0]>value);if(value===210)assert(pixels(c)[0]<value);}
const dark=make(()=>5),light=make(()=>255),uneven=make(x=>x<32?30:190),flat=make(()=>110),texture=make((x,y)=>(x+y)%2?50:180);
assert(psPhotoMetrics(dark,face).warnings.includes('Possibile sottoesposizione'));assert(psPhotoMetrics(light,face).warnings.includes('Possibili zone sovraesposte o riflessi'));assert(psPhotoMetrics(uneven,face).warnings.includes('Illuminazione non uniforme'));assert(psPhotoMetrics(flat,face).warnings.includes('Possibile scarsa nitidezza'));assert(!psPhotoMetrics(texture,face).warnings.includes('Possibile scarsa nitidezza'));assert.equal(psPhotoMetrics(flat,null),null);
let inputs=[],closed=0;const good={confidenceMasks:Array.from({length:6},()=>({getAsFloat32Array(){return new Float32Array(1)}})),close(){closed++}};const src=make(()=>60);const before=pixels(src);
let attempts=0;const r=psWithSegment({segment(input){inputs.push(input);return good}},src,()=>{if(++attempts===1)throw Error('test');return 'ok'},()=>{});
assert.equal(r,'ok');assert.equal(inputs.length,2);assert.equal(inputs[0],src);assert.notEqual(inputs[1],src);assert(pixels(inputs[1])[0]>60);assert.deepEqual(pixels(src),before);assert.equal(closed,2);
console.log(JSON.stringify({normalization:6,qualityChecks:6,retryChecks:1,result:'PASS'}));
