const fs=require('fs'),vm=require('vm'),path=require('path');
const html=fs.readFileSync(path.join(__dirname,'../app/src/main/assets/index.html'),'utf8');
const js=html.slice(html.indexOf('<script>')+8,html.indexOf('</script>'));
const els=new Map();
function element(id){if(!els.has(id)){const e={id,innerHTML:'',textContent:'',value:'',checked:false,disabled:false,files:[],dataset:{},style:{},className:'',src:'',onclick:null,onchange:null,addEventListener(){},removeAttribute(){},click(){},classList:{add(){},remove(){},toggle(){},contains(){return id==='view-home'}}};els.set(id,e)}return els.get(id)}
const document={getElementById:element,querySelectorAll(){return []},addEventListener(){},visibilityState:'visible',head:{appendChild(){}},createElement(){return document.getElementById('created')}};
const context={console,document,window:{scrollTo(){}},navigator:{onLine:false},localStorage:{getItem(){return null},setItem(){}},setInterval(){return 1},setTimeout(){return 1},clearTimeout(){},URL:{createObjectURL(){return ''},revokeObjectURL(){}},Blob:function(){},FileReader:function(){},confirm(){return true},Date,Math,JSON,Set,Map,Array,Object,String,Number,RegExp,Error,AbortController:function(){},fetch(){throw Error('no fetch')},Promise};
vm.createContext(context);
try{
 vm.runInContext(js+`\nconst results={};
for(const g of ['dlt','ssq']){
 const data=demoRows(g).slice(0,160);
 const a=buildAnalysis(g,data,50,false,g==='dlt'?15:18,g==='dlt'?7:8);
 const votes=buildVoteReport(g,a);
 const plan=generatePlan(g,data,10,50,false,g==='dlt'?15:18,g==='dlt'?7:8,'');
 if(MODEL_KEYS.length!==6||votes.keys.length!==6)throw Error('model roster mismatch '+g);
 if(votes.front.some(x=>x.modelVotes.length!==6||x.votes+x.against+x.neutral!==6))throw Error('vote accounting mismatch '+g);
 if(plan.picks.length!==10||plan.modelSnapshot.length!==10)throw Error('plan snapshot mismatch '+g);
 const comboKeys=plan.picks.map(x=>x.a.join('-')+'+'+x.b.join('-'));
 if(new Set(comboKeys).size!==10)throw Error('duplicate plan '+g);
 if(g==='dlt'&&plan.picks.some(x=>!validFrontCombination(g,x.a)))throw Error('DLT zone rule failed');
 if(g==='dlt'){
   const zd=zoneDiagnostics(g,data,'a');
   if(zd.zones.length!==7||zd.thirds.length!==3||zd.selected.length<4||zd.selected.length>5)throw Error('seven-zone diagnostics mismatch');
   if(!a.modelMeta.zone.front||!a.modelMeta.thermal.front.length)throw Error('missing model metadata');
 }
 const rendered=renderVoteSummary(a,g);
 if(!rendered.includes('赞成')||!rendered.includes('反对'))throw Error('vote UI missing');
 const agreement=renderModelAgreement(a,g);
 if(!agreement.includes('重合'))throw Error('agreement UI missing');
 results[g]={frontPool:a.frontPool.length,backPool:a.backPool.length,modelKeys:votes.keys.length,frontVoteExample:votes.front[0],picks:plan.picks.length,snapshots:plan.modelSnapshot.length,portfolio:plan.portfolio};
 store.locked[g]=[plan];
 const next={issue:String(Number(plan.issue)+1),date:'2026-12-25',a:sort(range(SPEC[g].n).slice(0,SPEC[g].k)),b:sort(range(SPEC[g].m).slice(0,SPEC[g].l))};
 const later={...next,issue:String(Number(next.issue)+1),date:'2026-12-26'};store.draws[g]=[later,next,...data];autoReviewPlans(g);
 results[g].review=!!store.locked[g][0].reviewed;results[g].reviewModels=store.locked[g][0].reviewed?.modelResults?.length||0;
 if(!results[g].review||results[g].reviewModels!==10)throw Error('review mismatch '+g);
 store.draws[g]=data;game=g;demoMode=false;renderPlan(plan);if(!document.getElementById('generatedPicks').innerHTML.includes('赞成'))throw Error('plan reason rendering failed '+g);renderResearch();if(!document.getElementById('zoneResearchBoard').innerHTML.includes('区间'))throw Error('zone report rendering failed '+g);if(!document.getElementById('thermalResearchBoard').innerHTML.includes('热号'))throw Error('thermal report rendering failed '+g);if(!document.getElementById('modelBoard').innerHTML.includes('锁定预测真实开奖累计榜'))throw Error('locked leaderboard rendering failed '+g);showNumberDetail('front',1);if(!document.getElementById('modalBody').innerHTML.includes('data-open-number-center'))throw Error('number detail shortcut missing '+g);openNumberDrawer();if(!document.getElementById('drawerNumbers').innerHTML.includes('data-drawer-number'))throw Error('number drawer rendering failed '+g);closeNumberDrawer();
}
// Stress test 30-line plans and confirm personal fixed/avoid preferences do not contaminate model votes.
for(const g of ['dlt','ssq']){const data=demoRows(g).slice(0,120);game=g;const before=buildAnalysis(g,data,50,false,g==='dlt'?15:18,g==='dlt'?7:8);store.fixed[g].front=[1,2];store.avoid[g].front=[3,4];const after=buildAnalysis(g,data,50,true,g==='dlt'?15:18,g==='dlt'?7:8);if(JSON.stringify(before.models)!==JSON.stringify(after.models))throw Error('personal preference contaminated votes '+g);const many=generatePlan(g,data,30,50,true,g==='dlt'?15:18,g==='dlt'?7:8,'');if(many.picks.length!==30||new Set(many.picks.map(x=>x.a.join('-')+'+'+x.b.join('-'))).size!==30)throw Error('30-line generation failed '+g);store.fixed[g].front=[];store.avoid[g].front=[];}
// Pure-random no-history path still obeys DLT's per-ticket zone guard.
for(const g of ['dlt','ssq']){game=g;const noHist=generatePlan(g,[],5,50,true,g==='dlt'?15:18,g==='dlt'?7:8,'');if(noHist.picks.length!==5)throw Error('random path failed '+g);if(g==='dlt'&&noHist.picks.some(x=>!validFrontCombination(g,x.a)))throw Error('random DLT zone guard failed');}
const bt=modelBacktest('dlt',demoRows('dlt'),50);
if(bt.models.length!==10||bt.tests<10)throw Error('backtest model count mismatch');
results.backtest={tests:bt.tests,models:bt.models.map(x=>x.name)};
console.log(JSON.stringify(results,null,2));`,context);
}catch(e){console.error(e.stack||e);process.exit(1)}
