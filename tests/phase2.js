const fs=require('fs'),vm=require('vm'),path=require('path');
const html=fs.readFileSync(path.join(__dirname,'../app/src/main/assets/index.html'),'utf8');
const js=html.slice(html.indexOf('<script>')+8,html.indexOf('</script>'));
const els=new Map();
function element(id){if(!els.has(id)){const e={id,innerHTML:'',textContent:'',value:'',checked:false,disabled:false,files:[],dataset:{},style:{},className:'',src:'',onclick:null,onchange:null,addEventListener(){},removeAttribute(){},click(){},classList:{add(){},remove(){},toggle(){},contains(){return id==='view-home'}}};els.set(id,e)}return els.get(id)}
const document={getElementById:element,querySelectorAll(){return []},addEventListener(){},visibilityState:'visible',head:{appendChild(){}},createElement(){return document.getElementById('created')}};
const context={console,document,window:{scrollTo(){}},navigator:{onLine:false},localStorage:{getItem(){return null},setItem(){}},setInterval(){return 1},setTimeout(){return 1},clearTimeout(){},URL:{createObjectURL(){return ''},revokeObjectURL(){}},Blob:function(){},FileReader:function(){},confirm(){return true},Date,Math,JSON,Set,Map,Array,Object,String,Number,RegExp,Error,AbortController:function(){},fetch(){throw Error('no fetch')},Promise};
vm.createContext(context);
context.assert=require('node:assert/strict')
vm.runInContext(js+'\n('+async function(){
 // 独立动态规划。按抽取个数和各注命中数聚合，不使用生产端位掩码。
 function crossCheck(g,bets){
  const s=SPEC[g];
  function side(key,n,k){
   const rows=Array.from({length:k+1},()=>new Map());
   rows[0].set(bets.map(()=>0).join(''),1)
   for(let x=1;x<=n;x++)for(let i=k;i>0;i--)for(const [v,c] of rows[i-1]){
    const next=[...v].map((y,j)=>+y+Number(bets[j][key].includes(x))).join('')
    rows[i].set(next,(rows[i].get(next)||0)+c)
   }
   return rows[k]
  }
  const rear=side('b',s.m,s.l);let base=0,all=0,total=0;
  for(const [a,n] of side('a',s.n,s.k))for(const [b,m] of rear){
   const hit=bets.some((_,i)=>g==='ssq'?+b[i]===1||+a[i]>=4:+a[i]>=3||+b[i]===2||+a[i]===2&&+b[i]===1)
   if(hit)base+=n*m;
   if(hit||g==='ssq'&&a.includes('3'))all+=n*m;
   total+=n*m
  }
  return {base,all,total}
 }
 for(const g of ['dlt','ssq']){
  game=g;const s=SPEC[g],p=prizeMath(g);
  const bets=controlBets(g,3,'test');
  bets[0].a=range(s.n).slice(-s.k);bets[0].b=range(s.m).slice(-s.l);
  bets[1].b=bets[0].b;
  const one=await exactCoverage(g,[bets[0]]);
  assert.equal(one.base,p.base);assert.equal(one.all,p.all)
  const r=await exactCoverage(g,[...bets,bets[0]]);
  assert.equal(r.unique,3);
  const independent=crossCheck(g,bets);
  for(const key of Object.keys(independent))assert.equal(r[key],independent[key])
  await assert.rejects(exactCoverage(g,[{a:[0],b:[]}]))
  const data=demoRows(g),v=await tournament(g,data,5)
  assert.equal(v.audit.length,100);assert.equal(v.models.length,9)
  assert(v.audit.every(a=>+a.until<+a.issue))
  const copy=JSON.parse(JSON.stringify(data));copy[0].a=range(s.k)
  assert.notEqual(trialStamp(g,copy),v.stamp)
  const models=MODEL_KEYS.map((name,i)=>({name,first:trialBlock(Array(50).fill(i===0?-1:0)),hold:trialBlock(Array(50).fill(i===0?-1:0))}))
  decideTrial(models);assert.equal(models.filter(m=>m.pause).length,1)
  store.trials={[g]:{...v,models}}
  assert.equal(buildAnalysis(g,data,50,true).paused.length,1)
  assert.equal(buildAnalysis(g,data,50,false).paused.length,0)
  assert.equal(buildAnalysis(g,copy,50,true).paused.length,0)
  const target={a:range(s.k),b:range(s.l)}
  const top=bestHit(g,[{a:range(s.k),b:range(s.m).slice(-s.l)},{a:range(s.n).slice(-s.k),b:range(s.l)}],target)
  assert(!top.jackpot&&top.front===s.k&&top.back===0)
  console.log(g,p.levels.map(x=>x.cases),one,r,'PASS')
 }
}.toString()+')()',context).catch(e=>{console.error(e);process.exitCode=1})
