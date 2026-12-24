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
 for(const g of ['ssq','dlt']){
  game=g;const data=demoRows(g);store.draws[g]=data.slice(5)
  markChoice(g,'front',3,'fixed')
  assert.equal(cycleList(g)[0].elapsed,0)
  store.draws[g]=data;assert(cycleList(g)[0].due)
  markChoice(g,'front',3,'avoid')
  assert(!store.fixed[g].front.includes(3))
  assert(!cycleList(g)[0].due)
  const p=generatePlan(g,data,10,50,true,15,6,'','test',true)
  assert(!p.picks.some(x=>x.a.includes(3)))
  assert.equal(new Set(p.picks.map(comboKey)).size,10)
  assert.equal(p.portfolio.backCount,g==='ssq'?10:12)
  assert.equal(p.modelSnapshot.find(x=>x.name==='ensemble').front.length,15)
  assert.equal(p.snapshotMeta.fingerprint,snapshotFingerprint(p))
  renderNumbers();renderPlan(p)
  markChoice(g,'front',3,'avoid')
  assert.equal(cycleList(g).length,0)
  const t=data[0],mirror={issue:t.issue.slice(-5),date:t.date,front:t.a,back:t.b,red:t.a,blue:t.b}
  assert.equal(normalizeArchive(g,[mirror])[0].issue,t.issue)
  assert.throws(()=>normalizeArchive(g,[mirror,mirror]))
  const win={wins:33,losses:4,pHolm:.01},weak={wins:20,losses:18,pHolm:.8}
  assert.equal(modelWeights({models:[{name:'frequency',first:win,hold:win}]})[0],1.15)
  assert.equal(modelWeights({models:[{name:'frequency',first:win,hold:weak}]})[0],1)
  console.log('PASS',g)
 }
}.toString()+')()',context)
