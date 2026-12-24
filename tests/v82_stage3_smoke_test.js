const fs=require('fs'),vm=require('vm'),path=require('path');
const html=fs.readFileSync(path.join(__dirname,'../app/src/main/assets/index.html'),'utf8');
const js=html.slice(html.indexOf('<script>')+8,html.indexOf('</script>'));
const els=new Map();
function element(id){if(!els.has(id)){const e={id,innerHTML:'',textContent:'',value:'',checked:false,disabled:false,files:[],dataset:{},style:{},className:'',src:'',onclick:null,onchange:null,addEventListener(){},removeAttribute(){},click(){},classList:{add(){},remove(){},toggle(){},contains(){return id==='view-home'}}};els.set(id,e)}return els.get(id)}
const document={getElementById:element,querySelectorAll(){return []},addEventListener(){},visibilityState:'visible',head:{appendChild(){}},createElement(){return document.getElementById('created')}};
const context={console,document,window:{scrollTo(){}},navigator:{onLine:false},localStorage:{getItem(){return null},setItem(){}},setInterval(){return 1},setTimeout(){return 1},clearTimeout(){},URL:{createObjectURL(){return ''},revokeObjectURL(){}},Blob:function(){},FileReader:function(){},confirm(){return true},Date,Math,JSON,Set,Map,Array,Object,String,Number,RegExp,Error,AbortController:function(){},fetch(){throw Error('no fetch')},Promise};
vm.createContext(context);
try{
 vm.runInContext(js+`\nconst out={};
for(const g of ['dlt','ssq']){
 game=g;demoMode=false;
 const data=demoRows(g).slice(0,160);
 const a=buildAnalysis(g,data,50,false,g==='dlt'?15:18,g==='dlt'?7:8);
 const plan=generatePlan(g,data,10,50,false,g==='dlt'?15:18,g==='dlt'?7:8,'');
 if(plan.picks.length!==10)throw Error('plan count '+g);
 if(plan.modelSnapshot.length!==10)throw Error('snapshot should contain six core + ensemble + two challengers + random '+g);
 if(plan.optimization?.method!=='greedy-pair-coverage-v1'||plan.optimization.candidateCount<10)throw Error('portfolio optimizer missing '+g);
 const keys=plan.picks.map(p=>p.a.join('-')+'+'+p.b.join('-'));
 if(new Set(keys).size!==10)throw Error('duplicate complete combination '+g);
 if(g==='dlt'&&plan.picks.some(p=>!validFrontCombination(g,p.a)))throw Error('DLT zone constraint '+g);
 if(plan.snapshotMeta?.fingerprint!==snapshotFingerprint(plan))throw Error('snapshot fingerprint mismatch '+g);
 const stats=portfolioStats(g,plan.picks,plan.pool);
 if(stats.unique!==10||Math.abs(stats.jackpotProbability-10/(choose(SPEC[g].n,SPEC[g].k)*choose(SPEC[g].m,SPEC[g].l)))>1e-15)throw Error('exact jackpot probability mismatch '+g);
 if(stats.frontPairCount<=0||stats.frontPairUniverse!==choose(SPEC[g].n,2))throw Error('front pair coverage mismatch '+g);
 if(g==='ssq'&&stats.backPairUniverse!==16)throw Error('single blue-ball coverage should count numbers '+g);
 const bt=modelBacktest(g,data,50);
 if(bt.models.length!==10||bt.tests!==100)throw Error('backtest model roster '+g);
 const challenger=bt.models.filter(m=>m.kind==='experiment');
 if(challenger.length!==2||challenger.some(m=>!Number.isFinite(m.pairedMean)||!Number.isFinite(m.ciLow)||!Number.isFinite(m.ciHigh)||!Number.isFinite(m.pHolm)))throw Error('challenger paired test fields '+g);
 if(bt.models.find(m=>m.name==='random').pairedMean!==0)throw Error('random baseline paired mean should be zero '+g);
 const board=renderChallengerBoard(bt);
 if(!board.includes('指数衰减趋势挑战者')||!board.includes('Holm'))throw Error('challenger UI missing '+g);
 store.draws[g]=data;store.plans[g]=plan;currentPlan=plan;
 renderPlan(plan);
 if(!document.getElementById('generatedPicks').innerHTML.includes('本组一等奖理论概率'))throw Error('plan exact coverage UI missing '+g);
 renderResearch();
 if(!document.getElementById('challengerBoard').innerHTML.includes('短长周期偏离挑战者'))throw Error('research challenger board missing '+g);
 if(!document.getElementById('coverageBoard').innerHTML.includes('一等奖精确理论概率'))throw Error('research exact coverage UI missing '+g);
 // Freeze and verify the immutable prediction fingerprint is persisted with the lock.
 plan.locked=true;plan.lockMeta={lockedAt:new Date().toISOString(),fingerprint:plan.snapshotMeta.fingerprint,dataIssue:plan.issue,windowSize:plan.analysis.window};
 store.locked[g]=[JSON.parse(JSON.stringify(plan))];
 const next={issue:String(Number(plan.issue)+1),date:'2026-12-25',a:sort(range(SPEC[g].n).slice(0,SPEC[g].k)),b:sort(range(SPEC[g].m).slice(0,SPEC[g].l))};
 store.draws[g]=[next,...data];autoReviewPlans(g);
 if(!store.locked[g][0].reviewed||store.locked[g][0].reviewed.modelResults.length!==10)throw Error('ten model snapshot review mismatch '+g);
 // Regression: old saved plans may store frontPool/backPool, while a fresh analysis exposes those keys directly.
 store.tickets[g]=[{id:'ticket-'+g,game:g,issue:'',a:plan.picks[0].a,b:plan.picks[0].b,cost:2,createdAt:new Date().toISOString()}];
 store.plans[g]=null;currentPlan=null;renderTickets();
 if(!document.getElementById('ticketList').innerHTML.includes('第 1 注'))throw Error('ticket list render failed without saved plan '+g);
 if(document.getElementById('renewalList').innerHTML.includes('undefined'))throw Error('ticket renewal rendered undefined pool '+g);
 store.plans[g]={pool:{frontPool:a.frontPool,backPool:a.backPool}};renderTickets();
 if(document.getElementById('renewalList').innerHTML.includes('待数据'))throw Error('legacy frontPool/backPool shape was not recognized '+g);
 store.tickets[g]=[{id:'bad-'+g,a:null,b:undefined,cost:2}];renderTickets();
 if(!document.getElementById('ticketList').innerHTML.includes('数据格式不完整'))throw Error('malformed legacy ticket was not safely preserved '+g);
 out[g]={picks:plan.picks.length,candidates:plan.optimization.candidateCount,modelSnapshots:plan.modelSnapshot.length,walkForwardTests:bt.tests,challengers:challenger.map(m=>({name:m.name,mean:m.pairedMean,pHolm:m.pHolm})),coverage:{unique:stats.unique,jackpotProbability:stats.jackpotProbability,frontPairCount:stats.frontPairCount,backPairCount:stats.backPairCount},ticketRegression:'passed'};
}
// Verify Holm adjusted p-values are monotone in sorted raw p-values.
const synthetic=[{pRaw:.01,pHolm:null},{pRaw:.03,pHolm:null},{pRaw:.02,pHolm:null}];holmAdjust(synthetic);const sorted=[...synthetic].sort((a,b)=>a.pRaw-b.pRaw);if(sorted[0].pHolm>sorted[1].pHolm||sorted[1].pHolm>sorted[2].pHolm)throw Error('Holm adjustment monotonicity failed');
out.holm='ok';
console.log(JSON.stringify(out,null,2));`,context);
}catch(e){console.error(e.stack||e);process.exit(1)}
