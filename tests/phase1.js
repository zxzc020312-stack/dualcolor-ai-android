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
 let saved=''
 localStorage.setItem=(key,val)=>{saved=val}
 localStorage.getItem=()=>saved
 for(const g of ['dlt','ssq']){
  game=g;demoMode=false;currentPlan=null
  const issue=g==='dlt'?'26124':'2026124',total=g==='dlt'?21425712:17721088
  assert.equal(odds().total,total)
  for(const count of [0,-1,1.5,101,NaN])assert.throws(()=>estimatedCost(count,500,issue))
  assert.throws(()=>estimatedCost(7,10,issue))
  assert.throws(()=>issueCode(g,g==='ssq'?'26124':'2026124'))
  for(const [key,v] of Object.entries({targetIssue:issue,budgetCap:14,pickCount:7,lookback:50,poolSize:15,backPoolSize:6}))$(key).value=String(v)
  $('generateBtn').onclick()
  assert.equal(currentPlan?.count,7,$('pickStatus').textContent)
  const frozen=JSON.stringify(currentPlan.picks)
  $('lockBtn').onclick();$('lockBtn').onclick()
  assert.equal(store.locked[g].length,1)
  assert.equal(store.tickets[g].length,0)
  let p=store.locked[g][0]
  assert.equal(purchaseState(p),'待确认购买')
  p.skipped=true;assert.equal(purchaseState(p),'未购买')
  const line=g==='dlt'?'1 2 3 4 5 + 1 2':'1 2 3 4 5 6 + 1'
  assert.throws(()=>confirmActual(p,line+' 8',issue))
  const ok=localStorage.setItem
  localStorage.setItem=()=>{throw Error('full')}
  assert.throws(()=>confirmActual(p,line,issue))
  assert.equal(store.tickets[g].length,0);assert.equal(purchaseState(p),'未购买')
  localStorage.setItem=ok
  confirmActual(p,line+'\n'+line.replace('1 2','2 1'),issue)
  loadStore();renderTickets()
  p=store.locked[g][0]
  assert.equal(store.tickets[g].length,1)
  assert.equal(purchaseState(p),'已购买')
  assert.equal(JSON.stringify(p.picks),frozen)
  assert.ok($('actualOdds').innerHTML.includes('1 / '+total.toLocaleString('zh-CN')))
  assert.throws(()=>estimatedCost(7,14,issue))
  assert.throws(()=>confirmActual(p,line,issue))
  const many=generatePlan(g,[],100,50,true,15,6,issue)
  assert.equal(new Set(many.picks.map(comboKey)).size,100)
  assert.equal(many.renewedCount,0)
  assert.equal(many.portfolio.jackpotProbability,100/total)
  assert.ok(!many.picks.some(x=>comboKey(x)===comboKey(store.tickets[g][0])))
  console.log('PASS',g,total)
 }
}.toString()+')()',context)
