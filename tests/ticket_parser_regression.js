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
 ['第8行：０４ ０９ １１ １３ ２４ ２７ ＋ １６',[4,9,11,13,24,27],[16]],
 ['2.\u00a005\u00a007\u00a009\u00a018\u00a019\u00a030 + 15',[5,7,9,18,19,30],[15]],
 ['2.\u300005 07 09 18 19 30 ＋ 15',[5,7,9,18,19,30],[15]],
 ['2.\u200b 05 07 09 18 19 30 + 15',[5,7,9,18,19,30],[15]],
 ['序号2：05 07 09 18 19 30 + 15',[5,7,9,18,19,30],[15]]
];
for(const [line,a,b] of ssq){const got=parse('ssq',line);assert.deepEqual(got.a,a,line);assert.deepEqual(got.b,b,line);}
const dlt=[
 ['8. 04 09 11 13 24 + 02 11',[4,9,11,13,24],[2,11]],
 ['第9注：01 08 13 22 31 + 03 09',[1,8,13,22,31],[3,9]],
 ['（10）04 09 11 13 24 ＋ 02 11',[4,9,11,13,24],[2,11]],
 ['第2注：０４\u00a009 11 13 24 + 02\u300011',[4,9,11,13,24],[2,11]]
];
for(const [line,a,b] of dlt){const got=parse('dlt',line);assert.deepEqual(got.a,a,line);assert.deepEqual(got.b,b,line);}
assert.throws(()=>vm.runInContext(`parseTicketLine('ssq','1. 02 06 14 + 04',1)`,context),/第 1 行号码无法识别/);
assert.throws(()=>vm.runInContext(`parseTicketLine('dlt','1. 02 06 14 16 23 + 04 05 06',1)`,context),/第 1 行号码无法识别/);
// Check mobile textarea newline variants.
const lineBreaks=['\r\n','\r','\n','\u2028','\u2029'].map(x=>'1. 02 06 14 16 23 25 + 04'+x+'2. 05 07 09 18 19 30 + 15');
for(const sample of lineBreaks){
 const rows=sample.split(/\r\n?|\n|\u2028|\u2029/g).filter(x=>x.trim());
 assert.equal(rows.length,2);
 assert.equal(parse('ssq',rows[1]).a.join(','),'5,7,9,18,19,30');
}

const extraSsq=[
 ['02 06 14 16 23 25 04',[2,6,14,16,23,25],[4]],
 ['2. 05 07 09 18 19 30 15',[5,7,9,18,19,30],[15]],
 ['05,07,09,18,19,30 / 15',[5,7,9,18,19,30],[15]],
 ['第2注：05 07 09 18 19 30＋15',[5,7,9,18,19,30],[15]],
 ['03 11 14 20 27 33｜16',[3,11,14,20,27,33],[16]]
];
for(const [line,a,b] of extraSsq){const got=parse('ssq',line);assert.deepEqual(got.a,a,line);assert.deepEqual(got.b,b,line);}
const extraDlt=[
 ['01 08 13 22 31 03 09',[1,8,13,22,31],[3,9]],
 ['4. 04,09,11,13,24,02,11',[4,9,11,13,24],[2,11]]
];
for(const [line,a,b] of extraDlt){const got=parse('dlt',line);assert.deepEqual(got.a,a,line);assert.deepEqual(got.b,b,line);}
// Exercise the complete save path with three spaced rows and blank lines.
const saveText='1. 02 06 14 16 23 25 + 04\\n\\n2. 05 07 09 18 19 30 + 15\\n\\n3. 01 17 20 21 30 32 + 03';
vm.runInContext(`game='ssq';$('ticketInput').value=${JSON.stringify(saveText)};$('ticketIssue').value='';$('ticketCost').value='2';saveTicketLines()`,context);
const saved=JSON.parse(vm.runInContext('JSON.stringify(store.tickets.ssq)',context));
assert.equal(saved.length,3,'complete save flow should save all three spaced rows');
assert.deepEqual(saved.map(x=>x.a.join(' ')),['2 6 14 16 23 25','5 7 9 18 19 30','1 17 20 21 30 32']);
console.log('PASS ticket parser: numbered rows, Chinese prefixes, parentheses, full-width digits/plus, NBSP/ideographic/zero-width spaces, SSQ, DLT, newline variants, invalid rows');
