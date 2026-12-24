const fs=require('fs'),vm=require('vm'),path=require('path'),assert=require('node:assert/strict');
const html=fs.readFileSync(path.join(__dirname,'../app/src/main/assets/index.html'),'utf8');
const js=html.slice(html.indexOf('<script>')+8,html.indexOf('</script>'));
const els=new Map();
function element(id){if(!els.has(id)){const e={id,innerHTML:'',textContent:'',value:'',checked:false,disabled:false,files:[],dataset:{},style:{},className:'',src:'',onclick:null,onchange:null,addEventListener(){},removeAttribute(){},click(){},classList:{add(){},remove(){},toggle(){},contains(){return id==='view-home'}}};els.set(id,e)}return els.get(id)}
const document={getElementById:element,querySelectorAll(){return []},addEventListener(){},visibilityState:'visible',head:{appendChild(){}},createElement(){return document.getElementById('created')}};
const context={console,document,window:{scrollTo(){}},navigator:{onLine:false},localStorage:{getItem(){return null},setItem(){}},setInterval(){return 1},setTimeout(){return 1},clearTimeout(){},URL:{createObjectURL(){return ''},revokeObjectURL(){}},Blob:function(){},FileReader:function(){},confirm(){return true},Date,Math,JSON,Set,Map,Array,Object,String,Number,RegExp,Error,AbortController:function(){},fetch(){throw Error('no fetch')},Promise};
vm.createContext(context);vm.runInContext(js,context);
function parse(game,line){return JSON.parse(JSON.stringify(vm.runInContext(`parseTicketLine(${JSON.stringify(game)},${JSON.stringify(line)})`,context)))}
const ssq=[
 ['8. 04 09 11 13 24 27 + 16',[4,9,11,13,24,27],[16]],
 ['9. 07 10 14 18 29 31 + 14',[7,10,14,18,29,31],[14]],
 ['10. 13 16 20 29 31 33 + 02',[13,16,20,29,31,33],[2]],
 ['1. 02 06 14 16 23 25 +04',[2,6,14,16,23,25],[4]],
 ['第8注：04 09 11 13 24 27 + 16',[4,9,11,13,24,27],[16]],
 ['（8）04 09 11 13 24 27 ＋ 16',[4,9,11,13,24,27],[16]],
 ['第8行：０４ ０９ １１ １３ ２４ ２７ ＋ １６',[4,9,11,13,24,27],[16]]
];
for(const [line,a,b] of ssq){const got=parse('ssq',line);assert.deepEqual(got.a,a,line);assert.deepEqual(got.b,b,line);}
const dlt=[
 ['8. 04 09 11 13 24 + 02 11',[4,9,11,13,24],[2,11]],
 ['第9注：01 08 13 22 31 + 03 09',[1,8,13,22,31],[3,9]],
 ['（10）04 09 11 13 24 ＋ 02 11',[4,9,11,13,24],[2,11]]
];
for(const [line,a,b] of dlt){const got=parse('dlt',line);assert.deepEqual(got.a,a,line);assert.deepEqual(got.b,b,line);}
assert.throws(()=>vm.runInContext(`parseTicketLine('ssq','1. 02 06 14 + 04',1)`,context),/第 1 行号码无法识别/);
assert.throws(()=>vm.runInContext(`parseTicketLine('dlt','1. 02 06 14 16 23 + 04 05 06',1)`,context),/第 1 行号码无法识别/);
console.log('PASS ticket parser: numbered rows, Chinese prefixes, parentheses, full-width digits/plus, SSQ, DLT, invalid rows');
