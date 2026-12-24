const fs=require('fs'),vm=require('vm'),path=require('path');
const html=fs.readFileSync(path.join(__dirname,'../app/src/main/assets/index.html'),'utf8');
const js=html.slice(html.indexOf('<script>')+8,html.indexOf('</script>'));
const els=new Map();
function element(id){if(!els.has(id)){const e={id,innerHTML:'',textContent:'',value:'',checked:false,disabled:false,files:[],dataset:{},style:{},className:'',src:'',onclick:null,onchange:null,addEventListener(){},removeAttribute(){},click(){},classList:{add(){},remove(){},toggle(){},contains(){return id==='view-home'}}};els.set(id,e)}return els.get(id)}
const document={getElementById:element,querySelectorAll(){return []},addEventListener(){},visibilityState:'visible',head:{appendChild(){}},createElement(){return document.getElementById('created')}};
const context={console,document,window:{scrollTo(){}},navigator:{onLine:false},localStorage:{getItem(){return null},setItem(){}},setInterval(){return 1},setTimeout(){return 1},clearTimeout(){},URL:{createObjectURL(){return ''},revokeObjectURL(){}},Blob:function(){},FileReader:function(){},confirm(){return true},Date,Math,JSON,Set,Map,Array,Object,String,Number,RegExp,Error,AbortController:function(){},fetch(){throw Error('no fetch')},Promise};
vm.createContext(context);
context.assert=require('node:assert/strict')
vm.runInContext(js+'\n('+function(){
 const db=new Map()
 localStorage.getItem=k=>db.get(k)||null
 localStorage.setItem=(k,v)=>db.set(k,v)
 for(const g of ['dlt','ssq']){
  game=g
  const src=g==='dlt'?'体彩官网':'福彩官网',mirror='备用历史镜像'
  const prefix=g==='dlt'?'':'20'
  const hist=demoRows(g).slice(0,51).map((t,i)=>({...t,issue:prefix+String(26150-i),date:new Date(Date.UTC(2026,11,30)-i*2*86400000).toISOString().slice(0,10)}))
  const clock=()=>Date.parse('2026-12-31T12:00:00+08:00')
  const reviewed=()=>Date.parse('2027-01-02T22:00:00+08:00')
  const raw=()=>readStudy(g)
  syncStudy(g,hist,src,clock)
  assert(!raw().entries.length)
  writeStudy(g,{enabled:true,entries:[]})
  syncStudy(g,hist.slice(1,30),src,clock)
  syncStudy(g,hist,'CSV',clock)
  syncStudy(g,hist.filter((_,i)=>i!==12),src,clock)
  assert(!raw().entries.length)
  assert.throws(()=>syncStudy(g,[hist[0],...hist],src,clock))
  syncStudy(g,hist,src,clock)
  const e=raw().entries[0]
  assert(e,raw().note)
  assert(e.packet.arms.every(b=>b.length===10&&new Set(b.map(comboKey)).size===10))
  assert.equal(e.packet.locked,'2026-12-31 12:00:00')
  assert.equal(store.tickets[g].length,0)
  assert.equal(store.locked[g].length,0)
  syncStudy(g,hist,src,clock)
  assert.equal(raw().entries.length,1)
  const t={issue:prefix+'27001',date:'2027-01-02',...e.packet.arms[0][0]}
  const data=[t,...hist]
  assert(adjacentDraw(hist[0],t))
  const late=JSON.parse(JSON.stringify(e))
  late.packet.locked='2027-01-02 18:00:00';late.code=studyCode(late.packet)
  auditEntry(g,late,data,true,beijing(reviewed()))
  assert(late.bad&&!late.draw)
  const edit=JSON.parse(JSON.stringify(e));edit.packet.arms[0].pop()
  auditEntry(g,edit,data,true,beijing(reviewed()))
  assert(edit.bad)
  const paused=raw();paused.enabled=false;writeStudy(g,paused)
  syncStudy(g,data,mirror,reviewed)
  assert(!raw().entries[0].draw)
  syncStudy(g,data,src,reviewed)
  const done=raw().entries[0]
  assert(done.stats[0].first&&done.stats[0].any)
  assert.equal(done.code,e.code)
  assert.equal(raw().entries.length,1)
  renderStudy()
  assert($('studyBoard').innerHTML.includes('有效 1 期'))
  syncStudy(g,[{...t,...e.packet.arms[0][1]},...hist],src,reviewed)
  assert(raw().entries[0].bad)
  assert.equal(store.tickets[g].length,0)
  console.log('PASS',g,'dedup, rollover, late locks, source checks, correction, isolation')
 }
}.toString()+')()',context)
