const fs=require('fs'),vm=require('vm'),path=require('path');
const html=fs.readFileSync(path.join(__dirname,'../app/src/main/assets/index.html'),'utf8');
const js=html.slice(html.indexOf('<script>')+8,html.indexOf('</script>'));
const els=new Map();
function element(id){if(!els.has(id)){const e={id,innerHTML:'',textContent:'',value:'',checked:false,disabled:false,files:[],dataset:{},style:{},className:'',src:'',onclick:null,onchange:null,addEventListener(){},removeAttribute(){},click(){},classList:{add(){},remove(){},toggle(){},contains(){return false}}};els.set(id,e)}return els.get(id)}
const document={getElementById:element,querySelectorAll(){return []},addEventListener(){},visibilityState:'visible',head:{appendChild(){}},createElement(){return element('created')}};
const context={console,document,window:{scrollTo(){}},navigator:{onLine:false},localStorage:{getItem(){return null},setItem(){}},setInterval(){return 1},setTimeout(){return 1},clearTimeout(){},URL:{createObjectURL(){return ''},revokeObjectURL(){}},Blob:function(){},FileReader:function(){},confirm(){return true},Date,Math,JSON,Set,Map,Array,Object,String,Number,RegExp,Error,AbortController:function(){},fetch(){throw Error('no fetch')},Promise};
vm.createContext(context);
const testCode = [
"for(const g of ['dlt','ssq']){",
" game=g;demoMode=false;const data=demoRows(g).slice(0,100);store.draws[g]=data;",
" const plan=generatePlan(g,data,5,50,false,g==='dlt'?15:18,g==='dlt'?7:8,'');",
" store.tickets[g]=[{id:'ticket-'+g,a:plan.picks[0].a,b:plan.picks[0].b,cost:2,createdAt:new Date().toISOString()}];",
" store.plans[g]=null;currentPlan=null;renderTickets();",
" if(!document.getElementById('ticketList').innerHTML.includes('第 1 注'))throw Error('ticket rendering failed without stored plan: '+g);",
" if(document.getElementById('renewalList').innerHTML.includes('undefined'))throw Error('undefined candidate pool: '+g);",
" store.plans[g]={pool:{frontPool:plan.pool.front,backPool:plan.pool.back}};renderTickets();",
" if(document.getElementById('renewalList').innerHTML.includes('待数据'))throw Error('legacy pool fields not recognized: '+g);",
" store.tickets[g]=[{id:'bad-'+g,a:null,b:undefined,cost:2}];renderTickets();",
" if(!document.getElementById('ticketList').innerHTML.includes('数据格式不完整'))throw Error('malformed old record not preserved: '+g);",
"}",
"console.log('purchase-record regression: PASS (SSQ + DLT; missing plan; legacy pool shape; malformed record)');"
].join('\n');
vm.runInContext(js+'\n'+testCode,context);
