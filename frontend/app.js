const $=id=>document.getElementById(id), defaultURL=window.AGRISENSE_API_URL||location.origin
let t,ds=[],rows=[],api='',mode='',file,current,busy=false,rev=0,connection=0
let historyRows=JSON.parse(localStorage.scans||'[]')
const text=(el,value)=>$(el).textContent=value
function options(id,values){
 const e=$(id),old=e.value
 e.replaceChildren(...values.map(v=>new Option(t[v]||v,v)))
 if(values.includes(old))e.value=old
}
function update(){
 text('state',api?t.online+' · '+api+' · '+(mode==='demo'?t.demo+' '+t.warning:mode):t.offline)
 $('go').disabled=!api||!file||busy
}
function guide(d){
 const box=document.createElement('div')
 box.textContent=t.guide+' · '+(d.signs?.[$('lang').value]||d.symptoms)+' · '+(d.care?.[$('lang').value]?.join(' · ')||t.care+' '+t.prevent)
 const lang=$('lang').value
 for(const line of [d.possible_agent&&t.agent+' · '+d.possible_agent,d.field_checks?.[lang],
    d.compare?.length?t.compare+' · '+d.compare.map(id=>ds.find(x=>x.id===id)?.names?.[lang]).join(', '):null]){
    if(line){const p=document.createElement('p');p.textContent=line;box.append(p)}
 }
 const a=document.createElement('a');a.href=d.source;a.textContent=' ↗'
 if(a.protocol==='https:')box.append(a)
 return box
}
function filter(list,id){return list.filter(x=>JSON.stringify(x).toLowerCase().includes($(id).value.trim().toLowerCase()))}
function lists(){
 const cards=filter(ds,'q').filter(d=>['filter','type'].every(k=>$(k).value==='all'||$(k).value===d[k==='filter'?'crop':'type'])).map(d=>{
 const el=document.createElement('details'),s=document.createElement('summary')
 s.textContent=t[d.crop]+' · '+(d.names?.[$('lang').value]||d.name)+' · '+t[d.type];el.append(s,guide(d));return el})
 $('cards').replaceChildren(...(cards.length?cards:[t.none]))
 const logs=filter(historyRows,'find').filter(r=>$('historyCrop').value==='all'||r.crop===$('historyCrop').value).map(r=>{const p=document.createElement('pre');p.textContent=describe(r);return p})
 $('log').replaceChildren(...(logs.length?logs:[t.none]))
 drawMetrics()
}
function describe(r){
 return [new Date(r.date).toLocaleString($('lang').value),r.mode==='demo'?t.warning:r.mode,t[r.crop],r.status==='rejected'?t.reject:ds.find(d=>d.id===r.disease_id)?.names?.[$('lang').value]||r.disease,r.confidence==null?'':(100*r.confidence).toFixed(1)+'%',r.model,r.model_version,r.inference_time_ms+' ms',t.cam,r.gradcam?'':'Grad-CAM —'].filter(Boolean).join(' · ')
}
function render(){
 document.querySelectorAll('[data-t]').forEach(e=>e.textContent=t[e.dataset.t])
 for(const k of ['q','find','experiment'])$(k).placeholder=t.search
 options('historyCrop',['all','Cotton','Soybean']);options('crop',['Auto','Cotton','Soybean']);options('filter',['all','Cotton','Soybean']);options('type',['all',...new Set(ds.map(d=>d.type))])
 update();lists()
 $('result').hidden=!current
 if(current){
 text('report',document.title+'\n'+describe(current)+'\n'+t.review)
 $('advice').replaceChildren(...(current.advisory?[guide(current.advisory)]:[]))
 $('heat').hidden=!current.heatmap
 if(current.heatmap?.startsWith('data:image/png;base64,'))$('heat').src=current.heatmap
 $('cam').hidden=!current.gradcam
 if(current.gradcam?.startsWith('data:image/png;base64,'))$('cam').src=current.gradcam
 }
}
async function json(url,opts={}){
 const res=await fetch(url,{...opts,redirect:'error',signal:AbortSignal.timeout(opts.method==='POST'?35000:90000)})
 if(!res.ok)throw Error(res.status)
 return res.json()
}
function clearResult(){rev++;current=null;busy=false;$('result').hidden=true;text('message','');update()}
async function connect(value,test=false){
 const n=test?connection:++connection
 if(!test){api='';clearResult()}
 text('check',t.busy);if(!test)text('state',t.busy)
 try{
 const u=new URL(value)
 if(u.protocol!=='https:'&&!(u.protocol==='http:'&&['localhost','127.0.0.1'].includes(u.hostname)))throw Error()
 const [h,r,d,m,b]=await Promise.all(['health','ready','diseases','models','benchmarks'].map(p=>json(u.origin+'/'+p)))
 if(n!==connection)return
 if(!r.ready||h.mode!==r.mode||!Array.isArray(d)||!Array.isArray(b))throw Error()
 text('check',t.online)
 if(!test){api=u.origin;mode=h.mode;ds=d;rows=b;drawFilters();render()}
 }catch{if(n===connection){text('check',t.offline);update()}}
}
function choose(f){
 clearResult();file=null;URL.revokeObjectURL($('preview').src);$('preview').hidden=true
 if(f){
 if(!['image/jpeg','image/png','image/webp'].includes(f.type)||f.size>10485760)text('message',t.invalid)
 else{file=f;$('preview').src=URL.createObjectURL(f);$('preview').hidden=false}
 }
 update()
}
$('preview').onerror=()=>{choose();text('message',t.invalid)}
for(const k of ['file','capture'])$(k).onchange=e=>{choose(e.target.files[0]);e.target.value=''}
$('drop').ondragover=e=>e.preventDefault()
$('drop').ondrop=e=>{e.preventDefault();choose(e.dataTransfer.files[0])}
$('camera').onclick=()=>$('capture').click()
$('clear').onclick=()=>choose()
$('crop').onchange=clearResult
$('sample').onclick=async()=>{
 const img=new Image();img.src='assets/'+($('crop').value==='Soybean'?'soybean':'cotton')+'.svg';await img.decode()
 const c=document.createElement('canvas');c.width=720;c.height=500;c.getContext('2d').drawImage(img,0,0,720,500);c.toBlob(choose)
}
$('go').onclick=async()=>{
 if(api!==location.origin&&!confirm(t.send+' '+api))return
 clearResult();const n=rev;busy=true;update();text('message',t.busy)
 const body=new FormData();body.append('image',file,'leaf');body.append('crop',$('crop').value)
 try{
 body.append('check_quality','true')
 const r=await json(api+'/predict',{method:'POST',body})
 if(n!==rev)return
 if(r.mode!==mode)throw Error()
 current={...r,date:new Date().toISOString()}
 const {heatmap,gradcam,advisory,...record}=current
 historyRows=[record,...historyRows].slice(0,100);localStorage.scans=JSON.stringify(historyRows)
 text('message','');render()
 }catch(e){if(n===rev)text('message',['422','413'].includes(e.message)?t.invalid:t.offline)}
 finally{if(n===rev){busy=false;update()}}
}
function save(data){
 const a=document.createElement('a');a.download='AgriSense.json';a.href=URL.createObjectURL(new Blob([JSON.stringify({title:document.title,data},null,2)],{type:'application/json'}));a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000)
}
$('json').onclick=()=>save({summary:describe(current),id:current.prediction_id,notice:t.review,guide:$('advice').innerText,source:current.advisory?.source})
$('print').onclick=()=>window.print()
$('export').onclick=()=>save(historyRows)
$('delete').onclick=()=>{if(confirm(t.delete)){historyRows=[];localStorage.removeItem('scans');lists()}}
$('feedback').onsubmit=async e=>{
 e.preventDefault();const form=e.target
 try{await json(api+'/feedback',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({message:form.elements[0].value,prediction_id:current.prediction_id})});form.reset();form.lastElementChild.textContent=t.saved}
 catch{form.lastElementChild.textContent=t.offline}
}
for(const id of ['historyCrop','q','filter','type','find','experiment'])$(id).oninput=lists
$('disconnect').onclick=()=>{connection++;api='';clearResult();text('check',t.offline)}
$('reset').onclick=()=>connect($('url').value=defaultURL)
$('connect').onclick=()=>connect($('url').value)
$('test').onclick=()=>connect($('url').value,true)
$('lang').onchange=async()=>{
 const l=$('lang').value;t=await json('locales/'+l+'.json');document.documentElement.lang=localStorage.language=l;render()
}
$('lang').value=localStorage.language||'en'
$('lang').onchange().then(async()=>{ds=await json('diseases.json');render();$('reset').click()})
function drawFilters(){
 $('facets').replaceChildren()
 for(const key of ['crop','architecture','dataset','experiment']){
  const values=[...new Set(rows.map(r=>r[key]))]
  if(!values.length)continue
  const e=document.createElement('select')
  e.dataset.key=key;e.setAttribute('aria-label',key)
  e.add(new Option(t.all+' · '+key,''))
  values.forEach(v=>e.add(new Option(v,v)))
  e.onchange=drawMetrics;$('facets').append(e)
 }
}
function drawMetrics(){
 const matching=filter(rows,'experiment').filter(r=>[...$('facets').children].every(e=>!e.value||String(r[e.dataset.key])===e.value))
 $('metrics').replaceChildren(...(matching.length?[]:[rows.length?t.none:t.pending]))
 for(const r of matching){
  const card=document.createElement('article')
  const add=(tag,value)=>{const e=document.createElement(tag);e.textContent=value;card.append(e);return e}
  add('h3',[r.crop,r.architecture,r.dataset,r.experiment].join(' · '))
  for(const [key,v] of Object.entries({accuracy:r.report?.accuracy,'Macro F1':r.report?.['macro avg']?.['f1-score'],coverage:r.coverage,rejection:r.rejection,cpu_ms:r.cpu_ms})){
   const pct=key!=='cpu_ms'
   add('div',(t[key]||key)+' · '+(Number.isFinite(v)?(pct?(100*v).toFixed(2)+'%':v.toFixed(2)):t.missing))
   if(pct&&Number.isFinite(v))add('meter','').value=v
  }
  if(r.loss_curves?.length){
   add('p','Loss · train / validation')
   const c=add('canvas','');const ctx=c.getContext('2d'),max=Math.max(...r.loss_curves.flat(),.001)
   for(const i of [0,1]){
    ctx.beginPath();ctx.strokeStyle=['#267538','#ad5713'][i];ctx.lineWidth=3
    r.loss_curves.forEach((pair,j)=>ctx.lineTo(300*j/Math.max(1,r.loss_curves.length-1),148-145*pair[i]/max));ctx.stroke()
   }
  }
  const detail=add('details',''),summary=document.createElement('summary'),data=document.createElement('pre')
  summary.textContent=t.research;data.textContent=JSON.stringify(r,null,2);detail.append(summary,data)
  $('metrics').append(card)
 }
}
