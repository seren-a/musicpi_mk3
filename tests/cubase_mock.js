// Lädt das echte Cubase-Skript mit einer nachgebauten MIDI-Remote-API und
// spricht über stdin/stdout (JSON-Zeilen mit MIDI-Bytes) mit dem Test.
const Module=require('module'),path=require('path'),rl=require('readline');
const log=(o)=>process.stdout.write(JSON.stringify(o)+'\n');
console.log=(...a)=>log({log:a.join(' ')});
const cc=new Map(),notes=new Map();let uid=0;
function surfaceValue(){const v={id:++uid,val:0,bind:null,targets:[],
  mMidiBinding:{setInputPort(){return this},setOutputPort(p){v.out=1;return this},setIsConsuming(){return this},
   bindToControlChange(ch,n){v.bind=[0xB0|ch,n];add(cc,(0xB0|ch)+':'+n,v);return this},
   bindToNote(ch,n){v.bind=[0x90|ch,n];add(notes,(0x90|ch)+':'+n,v);return this},
   setTypeAbsolute(){return this},setTypeRelativeTwosComplement(){v.rel=1;return this},setTypeRelativeBinaryOffset(){v.rel=1;return this},setTypeRelativeSignedBit(){v.rel=1;return this}},
  setProcessValue(d,x){set(v,x)},getProcessValue(){return v.val},setDisplayValue(){},getDisplayValue(){return ''}};return v}
function add(m,k,v){if(!m.has(k))m.set(k,[]);m.get(k).push(v)}
function set(v,x){const diff=x-v.val;v.val=x;for(const t of v.targets){if(t.cmd){if(x===1)log({cmd:t.cmd})}else hostSet(t,x,diff)}
  if(v.mOnProcessValueChange)v.mOnProcessValueChange(dev,x,diff)}
function hostSet(b,x,diff){log({host:b.host.path,value:Math.round(x*1000)/1000});if(b.mOnValueChange)b.mOnValueChange(dev,map,x,diff)}
const dev={},map={};
function host(p){return new Proxy(function(){}, {get(t,k){if(k==='path')return p;if(k===Symbol.toPrimitive)return()=>p;if(k==='then')return undefined;if(k in t&&k!=='name'&&k!=='length')return t[k];
   if(/^(get|make|is|convert)/.test(String(k))||typeof k==='symbol')return (...a)=>/^(getNumber|getBase|getIndex|getSize)/.test(k)?0:host(p+'.'+String(k)+'('+a.filter(x=>typeof x!=='object'&&typeof x!=='function').join(',')+')');
   t[k]=t[k]||(/^(mOn(Title|Color|Process|Display|Object|Param|Activate|Deactivate|Idle|Change))/.test(k)?undefined:host(p+'.'+String(k)));return t[k]},
   set(t,k,v){t[k]=v;return true},apply(){return host(p)}})}
const el=()=>({mSurfaceValue:surfaceValue(),setShapeCircle(){return this},setTypeRelative(){return this}});
const surface=new Proxy({},{get(t,k){if(String(k).startsWith('makeCustomValueVariable'))return()=>surfaceValue();if(/^make/.test(String(k)))return el;return undefined}});
const pages=[];
function makePage(n){const pg={name:n,mHostAccess:host('host'),mCustom:host('custom'),mAction:host('action'),
  makeValueBinding(sv,h){const b={host:h};b.mOnValueChange=null;for(const m of ['setTypeToggle','setTypeDefault','setValueTakeOverModeJump','setValueTakeOverModeScaled','setValueTakeOverModePickup','setSubPage','filterByValue','filterByValueRange'])b[m]=()=>b;sv.targets.push(b);return b},
  makeCommandBinding(sv,c,n){const b={cmd:c+' / '+n,setSubPage(){return b},filterByValue(){return b}};sv.targets.push(b);return b},
  makeActionBinding(sv,a){return this.makeValueBinding(sv,a)},
  makeSubPageArea(n){return {makeSubPage(s){return {name:s,mAction:{mActivate:host('sub.'+s)},mOnActivate:null}},mAction:{mNext:host('n'),mPrev:host('p')}}},
  setLabelFieldText(){},setLabelFieldHostObject(){},setLabelFieldSubPageArea(){}};pages.push(pg);return pg}
const driver={mPorts:{makeMidiInput:(n)=>({name:n,mOnSysex:null}),makeMidiOutput:(n)=>({name:n,sendMidi(d,m){log({midi:m.map(x=>x&255)})}})},
  mSurface:surface,mMapping:{makePage},makeDetectionUnit(){const u={detectPortPair(){return u},mPlatformFilter:{}};for(const a of ['expectInputNameContains','expectOutputNameContains','expectInputNameEquals','expectOutputNameEquals'])u[a]=()=>u;return u},setUserGuide(){}};
const load=Module._load;Module._load=function(r,...a){return r==='midiremote_api_v1'?{makeDeviceDriver:(v,d)=>{log({driver:v+' / '+d});return driver}}:load.call(this,r,...a)};
try{require(path.resolve(process.argv[2]))}catch(e){log({fatal:e.stack});process.exit(1)}
const guard=(f)=>{try{f&&f()}catch(e){log({error:String(e.stack).split('\n').slice(0,3).join(' | ')})}};
guard(()=>driver.mOnActivate&&driver.mOnActivate(dev));pages.forEach(p=>guard(()=>p.mOnActivate&&p.mOnActivate(dev,map)));
setInterval(()=>{guard(()=>driver.mOnIdle&&driver.mOnIdle(dev));pages.forEach(p=>guard(()=>p.mOnIdle&&p.mOnIdle(dev,map)))},50);
log({ready:cc.size+notes.size});
rl.createInterface({input:process.stdin}).on('line',l=>{const m=JSON.parse(l);const isN=(m[0]&0xF0)===0x90||(m[0]&0xF0)===0x80;
  const list=(isN?notes.get((0x90|(m[0]&15))+':'+m[1]):cc.get(m[0]+':'+m[1]))||[];guard(()=>list.forEach(v=>set(v,m[2]/127)))});
