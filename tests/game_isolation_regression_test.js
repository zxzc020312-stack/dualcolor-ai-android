const fs=require('fs'),vm=require('vm'),path=require('path'),assert=require('assert');
const project=path.join(__dirname,'..');
const html=fs.readFileSync(path.join(project,'app/src/main/assets/index.html'),'utf8');
const js=html.slice(html.indexOf('<script>')+8,html.indexOf('</script>'));
const dlt={issue:'26147',date:'2026-12-23',a:[2,17,18,23,32],b:[5,12]};
const ssq={issue:'2026147',date:'2026-12-22',a:[9,10,17,19,29,33],b:[12]};
const legacy={
  draws:{dlt:[],ssq:[ssq,dlt]},
  tickets:{dlt:[],ssq:[]},
  fixed:{dlt:{front:[],back:[]},ssq:{front:[],back:[]}},
  avoid:{dlt:{front:[],back:[]},ssq:{front:[],back:[]}},
  plans:{dlt:null,ssq:null},locked:{dlt:[],ssq:[]},
  updated:{dlt:null,ssq:null},settings:{autoSync:false}
};
const els=new Map();
function element(id){
  if(!els.has(id)){
    const e={id,innerHTML:'',textContent:'',value:'',checked:false,disabled:false,files:[],dataset:{},style:{},className:'',src:'',onclick:null,onchange:null,
      addEventListener(){},removeAttribute(){},click(){},
      classList:{add(){},remove(){},toggle(){},contains(){return id==='view-home'}}};
    els.set(id,e);
  }
  return els.get(id);
}
let saved=null;
const localStorage={
  getItem(k){return k==='dualcaiv8.store.v1'?JSON.stringify(legacy):null;},
  setItem(k,v){if(k==='dualcaiv8.store.v1')saved=v;}
};
const document={getElementById:element,querySelectorAll(){return [];},addEventListener(){},visibilityState:'visible',
  head:{appendChild(){}},createElement(){return element('created');}};
const context={console,document,window:{scrollTo(){}},navigator:{onLine:false},localStorage,
  setInterval(){return 1;},setTimeout(){return 1;},clearTimeout(){},URL:{createObjectURL(){return '';},revokeObjectURL(){}},
  Blob:function(){},FileReader:function(){},confirm(){return true;},Date,Math,JSON,Set,Map,Array,Object,String,Number,RegExp,Error,
  AbortController:function(){this.signal={};},fetch:async()=>{throw Error('fetch stub not configured');},Promise};
vm.createContext(context);
(async()=>{
  vm.runInContext(js,context);
  const boot=vm.runInContext(`({
    dltCount:store.draws.dlt.length,
    ssqCount:store.draws.ssq.length,
    dltIssue:store.draws.dlt[0]&&store.draws.dlt[0].issue,
    ssqIssue:store.draws.ssq[0]&&store.draws.ssq[0].issue,
    quarantined:store.quarantineDraws.length
  })`,context);
  assert.deepStrictEqual(JSON.parse(JSON.stringify(boot)),{
    dltCount:1,ssqCount:1,dltIssue:'26147',ssqIssue:'2026147',quarantined:0
  },'cross-contaminated DLT row must be moved out of SSQ bucket during load');
  assert(saved,'repaired local store should be persisted');
  assert.throws(()=>vm.runInContext(`normalizeDraw('ssq','26147','2026-12-23',[2,17,18,23,32],[5,12])`,context));
  assert.throws(()=>vm.runInContext(`mergeDraws('ssq',[{issue:'26147',date:'2026-12-23',a:[2,17,18,23,32],b:[5,12]}])`,context));

  // Verify a real SSQ refresh only stores the 6+1 record and reports the correct official source.
  context.fetch=async(url)=>{
    assert(url.includes('name=ssq'),'SSQ mode must call the welfare lottery endpoint');
    return {ok:true,json:async()=>({result:[{code:'2026147',date:'2026-12-22',red:'09,10,17,19,29,33',blue:'12'}]})};
  };
  await vm.runInContext(`game='ssq'; syncDraws()`,context);
  const after=vm.runInContext(`({
    dlt:store.draws.dlt.map(x=>x.issue),
    ssq:store.draws.ssq.map(x=>x.issue),
    latest:rows()[0],
    status:document.getElementById('dataStatus').textContent
  })`,context);
  assert.deepStrictEqual(JSON.parse(JSON.stringify(after.dlt)),['26147']);
  assert.deepStrictEqual(JSON.parse(JSON.stringify(after.ssq)),['2026147']);
  assert.strictEqual(after.latest.issue,'2026147');
  assert.strictEqual(after.latest.a.length,6);
  assert.strictEqual(after.latest.b.length,1);
  assert(after.status.includes('福彩官网'),'SSQ refresh status must name 福彩官网');

  // A slow SSQ request must not be written to DLT if the user switches tabs mid-request.
  let release;
  context.fetch=()=>new Promise(resolve=>{release=resolve;});
  const pending=vm.runInContext(`game='ssq'; syncDraws()`,context);
  vm.runInContext(`game='dlt'`,context);
  release({ok:true,json:async()=>({result:[{code:'2026147',date:'2026-12-22',red:'09,10,17,19,29,33',blue:'12'}]})});
  await pending;
  const finalState=vm.runInContext(`({
    dlt:store.draws.dlt.map(x=>x.issue),
    ssq:store.draws.ssq.map(x=>x.issue)
  })`,context);
  assert.deepStrictEqual(JSON.parse(JSON.stringify(finalState.dlt)),['26147']);
  assert.deepStrictEqual(JSON.parse(JSON.stringify(finalState.ssq)),['2026147']);
  console.log('PASS: cross-game local-data repair, strict game formats, SSQ source label, and async tab-switch isolation.');
})().catch(e=>{console.error(e.stack||e);process.exit(1);});
