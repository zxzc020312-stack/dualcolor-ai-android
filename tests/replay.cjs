const fs=require('fs'),vm=require('vm'),path=require('path');
const html=fs.readFileSync(path.join(__dirname,'../app/src/main/assets/index.html'),'utf8');
const js=html.slice(html.indexOf('<script>')+8,html.indexOf('</script>'));
const els=new Map();
function element(id){if(!els.has(id)){const e={id,innerHTML:'',textContent:'',value:'',checked:false,disabled:false,files:[],dataset:{},style:{},className:'',src:'',onclick:null,onchange:null,addEventListener(){},removeAttribute(){},click(){},classList:{add(){},remove(){},toggle(){},contains(){return id==='view-home'}}};els.set(id,e)}return els.get(id)}
const document={getElementById:element,querySelectorAll(){return []},addEventListener(){},visibilityState:'visible',head:{appendChild(){}},createElement(){return document.getElementById('created')}};
const context={console,document,window:{scrollTo(){}},navigator:{onLine:false},localStorage:{getItem(){return null},setItem(){}},setInterval(){return 1},setTimeout(){return 1},clearTimeout(){},URL:{createObjectURL(){return ''},revokeObjectURL(){}},Blob:function(){},FileReader:function(){},confirm(){return true},Date,Math,JSON,Set,Map,Array,Object,String,Number,RegExp,Error,AbortController:function(){},fetch(){throw Error('no fetch')},Promise};
const [g,file,output]=process.argv.slice(2)
const history=JSON.parse(fs.readFileSync(file,'utf8'))
const work=Function(...Object.keys(context),'history','g','process',js+'\nreturn ('+function(){
 const data=history.map(r=>normalizeDraw(g,r.issue,r.date,r.a,r.b));
 const records=[];
 const match=(bets,t)=>{
  const b=bestHit(g,bets,t);
  return [b.score,Number(b.jackpot),Number(bets.some(p=>{
   const f=p.a.filter(x=>t.a.includes(x)).length,k=p.b.filter(x=>t.b.includes(x)).length;
   return g==='dlt'?f>=3||k===2||f===2&&k===1:k===1||f>=4
  }))]
 };
 for(let i=1;i<data.length;i++)if(data[i].date>=data[i-1].date||Number(data[i].issue)>=Number(data[i-1].issue))throw Error('order')
 for(let i=data.length-51;i>=0;i--){
  const h=data.slice(i+1,i+51),seed='v9p3-'+h[0].issue;
  for(const count of [5,10]){
   const bets=generatePlan(g,h,count,50,false,15,6,'',seed,process.argv[5]==='wide').picks;
   const base=Array.from({length:20},(_,k)=>controlBets(g,count,seed+'-'+k));
   const target=data[i];
   records.push({issue:target.issue,until:h[0].issue,count,m:match(bets,target),r:base.map(x=>match(x,target))})
  }
 }
 return records
}.toString()+')()')
const records=work(...Object.values(context),history,g,process)
fs.writeFileSync(output,JSON.stringify(records))
console.log(g,records.length)
