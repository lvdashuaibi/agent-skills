'use strict'
const {createCanvas, loadImage} = require('@napi-rs/canvas')
const fs = require('node:fs'), sp = require('node:child_process'), {once} = require('node:events')
const SQUARE = process.argv.includes('--square'), preview = process.argv.includes('--proof')
const TITLE = '从两帧画面判断移动方向'
// Timed mode uses seconds on the output clock. Its cues belong to this scene.
const take = process.env.NARRATION_DIR
const path = require('node:path')
const track = take ? JSON.parse(fs.readFileSync(path.join(take,'timeline.json'),'utf8')) : null
const cues = track?.cues
if (track && !(0 <= cues.open && cues.open < cues.reveal && cues.reveal < cues.travel &&
               cues.travel < cues.result && cues.result <= track.duration)) {
  throw new Error('Expected open, reveal, travel, result in speech order')
}
const W = SQUARE ? 1440 : 1920, H = SQUARE ? 1440 : 1080, FPS = 60, D = track ? track.duration + 1.5 : 12
const N = Math.round(D * FPS)
const blurWindows = track ? [] : [[1.45,2.42],[3.7,5.02],[6.3,7.7],[10.45,11.65]]
let t = 0, g, pin, greenPin, frame
const main=createCanvas(W,H),ctx=main.getContext('2d'),plate=createCanvas(W,H),bg=plate.getContext('2d');
const blk='#111211',gr='#10b981',grass='#007e56',milk='#f5f5f0',ash='#7c807c',cloud='#e6e7e3',type='"Hiragino Sans GB","Heiti SC"',sans='"Helvetica Neue","Hiragino Sans GB"',mono='Menlo';
const pi=Math.PI, tau=pi*2,{sin,cos,exp,min,max,hypot,abs}=Math,cl=(x,a=0,b=1)=>min(max(a,x),b),mix=(x,y,v)=>x+(y-x)*v,sm=(x)=>{x=cl(x);return x*x*x*(10+x*(-15+6*x))},ease=x=>1-(1-cl(x))**4;
const q=(a,b)=>sm((t-a)/(b-a)),ex=(a,b)=>ease((t-a)/(b-a)),win=(a,b,k=.36,m=k)=>q(a,a+k)*(1-q(b-m,b));
function spring(a,secs=1,rate=7.4,freq=6.3){let v=cl((t-a)/secs,0,1.6);return 1-exp(-rate*v)*(cos(freq*v)+rate/freq*sin(freq*v))}
function tr(fn){g.save();fn();g.restore()}
function layer(x,y,sz,angle,fn){if(sz<.0001)return;tr(()=>{g.translate(x,y);g.rotate(angle);g.scale(sz,sz);fn()})}
function op(f,fn){if(f>.0001)tr(()=>{g.globalAlpha*=cl(f);fn()})}
function rr(x,y,w,h,r){g.beginPath();g.roundRect(x,y,w,h,min(w/2,h/2,max(0,r)))}
function fill(c){g.fillStyle=c;g.fill()}
function stroke(col,l){g.lineCap='round';g.lineJoin='round';g.lineWidth=l;g.strokeStyle=col;g.stroke()}
function box(x,y,w,h,r,col,z,l=1){if(w<.001||h<.001)return;rr(x,y,w,h,r);if(col)fill(col);if(z)stroke(z,l)}
function center(w,h,r,col,z,l){box(-w/2,-h/2,w,h,r,col,z,l)}
function clip(x,y,w,h,r,fun){if(w<=0||h<=0)return;tr(()=>{rr(x,y,w,h,r);g.clip();fun()})}
function circle(x,y,r,col,z,l=1){if(r<.001)return;g.beginPath();g.arc(x,y,r,0,tau);if(col)fill(col);if(z)stroke(z,l)}
function oval(x,y,rx,ry,col,z,l=1){if(rx<.001||ry<.001)return;g.beginPath();g.ellipse(x,y,rx,ry,0,0,tau);if(col)fill(col);if(z)stroke(z,l)}
function line(arr,col,l=2,dots=[],of=0){g.beginPath();arr.forEach(([x,y],i)=>i?g.lineTo(x,y):g.moveTo(x,y));g.setLineDash(dots);g.lineDashOffset=of;stroke(col,l);g.setLineDash([])}
function arc(x,y,r,a,b,col,l){g.beginPath();g.arc(x,y,r,a,b);stroke(col,l)}
function arrow(x,y,u,v,col,w=5,head=17){if(hypot(u-x,v-y)<2)return;let k=Math.atan2(v-y,u-x);line([[x,y],[u,v]],col,w);let m=min(head,.35*hypot(u-x,v-y));line([[u-m*cos(k-.66),v-m*sin(k-.66)],[u,v],[u-m*cos(k+.66),v-m*sin(k+.66)]],col,w)}
function grad(o,colors){colors.forEach((x,i)=>Array.isArray(x)?o.addColorStop(...x):o.addColorStop(i/(colors.length-1),x));return o}
function lin(x,y,a,b,cs){return grad(g.createLinearGradient(x,y,a,b),cs)}
function rad(x,y,r,cs){return grad(g.createRadialGradient(x,y,0,x,y,r),cs)}
function txt(str,x,y,size,col=blk,bold=600,face=type,align='center',track=0,limit=0){
 g.save();g.font=bold+' '+size+'px '+face;g.textAlign=align;g.textBaseline='middle';g.fillStyle=col;
 if(track)g.letterSpacing=track+'px';if(limit)g.fillText(str,x,y,limit);else g.fillText(str,x,y);g.restore()
}
function textIn(s,x,y,sz,a,b,color=blk,wt=600,font=type,tracking=-1.2,limit=0){
 if(t<a||t>b)return;let prog=ex(a,a+.70),v=q(b-.39,b)
 clip(x-900,y-sz*.79,1800,sz*1.61,0,()=>op(prog*(1-v),()=>txt(s,x,y+(1-prog)*sz*1.3-v*sz*.75,sz,color,wt,font,'center',tracking,limit)))
}
function shade(w,h,r,o=1,d=1){
 if(o<.001)return
 op(o,()=>{for(let [blur,dy,col,k] of [[61,39,'#181D2134',.043],[16,10,'#21241E25',.012]]){
  tr(()=>{g.shadowBlur=blur*d;g.shadowColor=col;g.shadowOffsetY=dy*d;center(w*(1-k),h*(1-k),r,'#c9c9c4')})}})
}
function paintBG(){
 g=bg;g.fillStyle=rad(W*.46,H*.38,W*.73,['#FCFCF9','#F6F6F2','#EDEEE9']);g.fillRect(0,0,W,H);
 let p=g.getImageData(0,0,W,H);let seed=1221;
 for(let j=0;j<p.data.length;j+=4){seed=(Math.imul(1664525,seed)+1013904223)>>>0;let a=(seed/4294967296-.5)*3;for(let k=0;k<3;k++)p.data[j+k]+=a}
 g.putImageData(p,0,0);g=ctx
}
function raster(n,fn,k=2){let f=createCanvas(n*k,n*k);let old=g;g=f.getContext('2d');g.scale(k,k);g.translate(n/2,n/2);fn();g=old;return f}
function textures(){
 for(let h=0;h<2;h++){
 let pic=raster(150,()=>{
 tr(()=>{g.shadowColor='#28332D52';g.shadowOffsetY=10;g.shadowBlur=16;circle(0,1,44,'#292c2b')})
 circle(0,2,45,h?'#00684b':'#151717')
 circle(0,0,45,lin(-30,-39,48,35,h?['#d3fdea','#34ce94','#007554']:['#888D8B','#303132','#181B19']))
 circle(0,-1,43,rad(-15,-32,85,h?['#52e0b1','#14c58c','#05a472']:['#565A59','#303435','#222525']))
 },2);if(h)greenPin=pic;else pin=pic
 }
}
function card(w,h,r,theme=0){
 shade(w,h,r,1,cl(w/700,.3,1));
 center(w,h,r,theme?lin(0,-h/2,0,h/2,['#fff','#f8f8f5']):lin(-w*.32,-h/2,w*.22,h/2,['#252627','#111313','#0A0B0C']))
 center(w-3,h-3,r-1,null,theme?'#fff':'#ffffff21',2)
}
function dot(x,y,r,on=1){if(r<=0)return;g.drawImage(on?greenPin:pin,x-r*1.667,y-r*1.667,r*3.334,r*3.334)}
function shell(w,h,r,dim=1){
 shade(w,h,r,.91*dim,1.12);
 center(w+14,h+14,r+7,lin(-w*.54,-h*.1,w*.56,h*.25,['#4B4B4C','#EEF0ED','#909493','#E3E4E2','#595B5A']));
 center(w+9,h+9,r+4.5,'#0B0D0E')
}
function windowAt(img,w,h,r,cx,cy,z,br=0){
 clip(-w/2,-h/2,w,h,r,()=>{g.imageSmoothingEnabled=true;g.imageSmoothingQuality='high';g.drawImage(img,-z*cx,-z*cy,540*z,984*z)
 if(br>0){let l=lin(-w/2,0,w/2,-h*.34,['#ffffff00','#ffffff24','#ffffff00']);op(br,()=>center(w,h,r,l))}
 })
}
function phone(img,sz,x,y,angle=0,fn=null){
 layer(x,y,sz,angle,()=>{
 box(-290,-241,7,100,3,'#868886');box(283,-192,7,138,3,'#858887')
 shell(566,1010,64)
 windowAt(img,540,984,51,270,492,1,.18);if(fn)fn()
 })
}
function caption(s,y,a,b,sz=43,color=blk){textIn(s,0,y,sz,a,b,color,500,type,-1.4,1200)}

// Replace this section for a new film. Use seconds, not incremental state.
async function prepare(seconds) {
  // Load optional footage here once per output frame.
}
function scene() {
  const open = track ? q(cues.open, min(cues.reveal,cues.open+0.97)) : q(1.45,2.42)
  const reveal = track ? q(cues.reveal, min(cues.travel,cues.reveal+1.32)) : q(3.7,5.02)
  const travel = track ? q(cues.travel, min(cues.result,cues.travel+1.4)) : q(6.3,7.7)
  const close = track ? q(D-1.4,D-.2) : q(10.45,11.65)
  const visibility = open * (1-close)
  const row = -32 * visibility
  const span = SQUARE ? 313 : 360
  const a = -span, b = span
  const x = mix(0, mix(0, mix(a, b, travel), reveal), visibility)
  const y = mix(132, row, visibility) - 85*sin(pi*travel)
  const accent = '#65efbc'

  op(1-visibility, () => layer(0, -44, 1-visibility*.12, 0, () => {
    txt(TITLE, 0, 0, 94, blk, 600, type, 'center', -3, 1160)
  }))
  layer(0, row, visibility, 0, () => {
    const w = mix(730, 1130, reveal), h = mix(365, 610, reveal)
    card(w, h, 58)
    op(1-reveal, () => {
      txt('目标颜色', 0, -100, 34, '#d6dcd8', 400)
      txt('#10b981', 0, 103, 52, accent, 600, mono)
    })
    op(reveal, () => clip(-w/2, -h/2, w, h, 58, () => {
      for(let i=-5;i<=5;i++) for(let j=-2;j<=2;j++) circle(i*94,j*89,2,'#ffffff24')
      for(const [px,py] of [[-155,153],[195,-198],[85,160],[-359,-140]]) dot(px,py,35,0)
      txt('位置示意', -485, -239, 28, '#c0c5c1', 400, type, 'left')
      txt('前一帧', a, 119, 34, '#e4e6e1', 500)
      op(travel, () => {
        circle(a, 0, 43, null, accent, 3)
        txt('后一帧', b, 119, 34, accent, 500)
      })
      const drawArrow = track ? q(cues.result,min(track.duration+.08,cues.result+.75)) : q(7.65,8.5)
      op(drawArrow, () => arrow(a+78,0,mix(a+78,b-78,drawArrow),0,accent,7,22))
    }))
  })
  dot(x, y, mix(29, 43, visibility))
  if (track) {
    const active = track.captions.find(([a,b]) => t >= a && t < b)
    if (active) txt(active[2],0,388,42,blk,500,type,'center',-1,1200)
    return
  }
  caption('先记住目标的颜色。', 388, 1.97, 4.25)
  caption('在画面里找到这个绿色圆点。', 388, 4.18, 7.05)
  caption('下一帧的圆点在右边，说明目标向右移动了。', 388, 7.02, 10.76)
}
function draw(seconds) {
  t = seconds
  g = ctx
  g.drawImage(plate, 0, 0)
  layer(W/2, H/2, SQUARE ? 1.07 : 1, 0, scene)
}
async function init() {
  paintBG()
  textures()
}
async function run(){
 await init()
 if(preview){
 const moments=process.argv.slice(2).filter(x=>!x.startsWith('--')).map(Number)
 for(let u of moments){t=u;await prepare(u);draw(u)
 let smol=createCanvas(800,Math.round(800*H/W));let sg=smol.getContext('2d');sg.imageSmoothingQuality='high';sg.drawImage(main,0,0,800,smol.height)
 fs.writeFileSync((SQUARE?'sq':'p')+u+'.jpg',smol.toBuffer('image/jpeg',94))}
 return
 }
 let target=process.env.SAVE||(SQUARE?'explainer-square.mp4':'explainer.mp4')
 const audio = track ? ['-i',path.join(take,'narration.wav'),'-map','0:v','-map','1:a',
   '-af','atempo='+track.speed+',apad','-shortest','-c:a','aac','-b:a','160k'] : ['-an']
 const ff=sp.spawn('ffmpeg',['-nostdin','-loglevel','error','-y','-f','rawvideo','-pix_fmt','rgba','-s:v',W+'x'+H,'-framerate',String(FPS),'-i','pipe:0',...audio,'-vf','scale=out_color_matrix=bt709:out_range=tv,format=yuv420p','-c:v','libx264','-crf','15','-threads','5','-profile:v','high','-level','5.1','-preset','veryfast','-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709','-metadata','title='+TITLE,'-movflags','+faststart',target],{stdio:['pipe','inherit','inherit']})
 let accum=createCanvas(W,H),gc=accum.getContext('2d')
 for(let i=0;i<N;i++){
 let u=i/FPS;t=u;await prepare(u)
 let ns=blurWindows.some(([a,b])=>u>a&&u<b)?3:1;
 for(let j=0;j<ns;j++){
 draw(u+(j-(ns-1)/2)/ns*.60/FPS)
 if(ns>1){gc.globalAlpha=1/(j+1);gc.drawImage(main,0,0)}
 }
 if(!ff.stdin.write(Buffer.from((ns>1?accum:main).data())))await once(ff.stdin,'drain')
 if(!(i%240))console.log(i,u)
 }
 ff.stdin.end();let [exit]=await once(ff,'close');if(exit)process.exitCode=exit
}
run().catch(err=>{console.error(err);process.exitCode=1})
