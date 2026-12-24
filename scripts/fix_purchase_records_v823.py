#!/usr/bin/env python3
import pathlib, re, sys
p = pathlib.Path(sys.argv[1])
s = p.read_text(encoding="utf-8")
pattern = r"function renderTickets\(\)\{[\s\S]*?(?=\nfunction openPhoto\()"
replacement = r'''function resolveTicketCandidatePool(g,data,plan){
 const saved=plan?.pool||{},analysisPool=plan?.analysis||{};
 let front=Array.isArray(saved.front)?saved.front:Array.isArray(saved.frontPool)?saved.frontPool:Array.isArray(analysisPool.frontPool)?analysisPool.frontPool:null;
 let back=Array.isArray(saved.back)?saved.back:Array.isArray(saved.backPool)?saved.backPool:Array.isArray(analysisPool.backPool)?analysisPool.backPool:null;
 if((!front||!back)&&Array.isArray(data)&&data.length>=5){const a=buildAnalysis(g,data,Math.min(50,data.length),true);front=front||a.frontPool;back=back||a.backPool;}
 return {front:Array.isArray(front)?front:[],back:Array.isArray(back)?back:[],available:Array.isArray(front)&&Array.isArray(back)};
}
function renderTickets(){
 const list=Array.isArray(store.tickets?.[game])?store.tickets[game]:[];
 const data=Array.isArray(store.draws?.[game])?store.draws[game]:[];
 const plan=store.plans?.[game]||currentPlan;
 const pool=resolveTicketCandidatePool(game,data,plan);
 if(!list.length){$('ticketList').innerHTML='<div class="empty">暂无购买记录。可以粘贴号码或使用相机识别。</div>';$('renewalList').innerHTML='<div class="empty">暂无旧号码可评估。</div>';return}
 $('ticketList').innerHTML=list.map((t,i)=>{
  const a=Array.isArray(t?.a)?t.a:[],b=Array.isArray(t?.b)?t.b:[];
  let result='尚未关联开奖期号';
  if(t?.issue){const draw=data.find(x=>x?.issue===t.issue);if(draw){const da=Array.isArray(draw.a)?draw.a:[],db=Array.isArray(draw.b)?draw.b:[];const hf=a.filter(x=>da.includes(x)).length,hb=b.filter(x=>db.includes(x)).length;result=t.issue+'期对奖：'+SPEC[game].front+'命中 '+hf+' 个，'+SPEC[game].back+'命中 '+hb+' 个';}}
  const created=t?.createdAt&&!Number.isNaN(new Date(t.createdAt).getTime())?new Date(t.createdAt).toLocaleDateString():'日期未知';
  const malformed=a.length!==SPEC[game].k||b.length!==SPEC[game].l;
  return '<div class="ticket"><div class="ticket-head"><b>第 '+(list.length-i)+' 注 · '+(t?.issue?esc(t.issue)+'期':'未指定期号')+'</b><span class="badge">'+Number(t?.cost||2).toFixed(2)+' 元</span></div><div class="row wrapline" style="margin-top:8px">'+balls(a)+'<span class="plus">+</span>'+balls(b,true)+'</div><div class="resultline">'+(malformed?'这条旧记录的数据格式不完整，原记录已保留；请核对后重新录入。':result)+' · 保存于 '+created+'</div><div class="ticket-actions"><button class="btn small" data-ticket-fix="'+esc(t?.id)+'" '+(malformed?'disabled':'')+'>设为固号组合</button><button class="btn small danger" data-ticket-del="'+esc(t?.id)+'">删除</button></div></div>';
 }).join('');
 $('renewalList').innerHTML=list.map((t,i)=>{
  const a=Array.isArray(t?.a)?t.a:[],b=Array.isArray(t?.b)?t.b:[],valid=a.length===SPEC[game].k&&b.length===SPEC[game].l;
  const frontOK=pool.available&&valid&&a.every(x=>pool.front.includes(x)),backOK=pool.available&&valid&&b.every(x=>pool.back.includes(x)),all=frontOK&&backOK;
  const text=!valid?'记录格式不完整，暂不评估':!pool.available?'真实历史数据不足，暂不进行候选池评估':all?'整注号码都在当前候选池内，可纳入本期组合池':frontOK||backOK?'部分号码在候选池内，整注暂不自动纳入':'当前候选池覆盖较少，建议仅保留历史记录';
  const cls=all?'green':'gold';
  return '<div class="ticket"><div class="ticket-head"><b>旧票 '+(list.length-i)+' · '+(t?.issue?esc(t.issue)+'期':'历史号码')+'</b><span class="badge '+cls+'">'+(!pool.available?'待数据':all?'符合候选池':'重新评估')+'</span></div><div class="row wrapline" style="margin-top:7px">'+balls(a)+'<span class="plus">+</span>'+balls(b,true)+'</div><div class="resultline">'+text+'。这只是模型筛选规则，不代表该旧组合的中奖概率变高或变低。</div><div class="ticket-actions"><button class="btn small" data-ticket-fix="'+esc(t?.id)+'" '+(!valid?'disabled':'')+'>固定这注</button></div></div>';
 }).join('');
 document.querySelectorAll('[data-ticket-del]').forEach(b=>b.onclick=()=>{store.tickets[game]=store.tickets[game].filter(x=>x.id!==b.dataset.ticketDel);saveStore();renderTickets();renderHome();});
 document.querySelectorAll('[data-ticket-fix]').forEach(b=>b.onclick=()=>{const t=store.tickets[game].find(x=>x.id===b.dataset.ticketFix);if(!t||!Array.isArray(t.a)||!Array.isArray(t.b))return;t.a.forEach(x=>{if(!store.fixed[game].front.includes(x))store.fixed[game].front.push(x);});t.b.forEach(x=>{if(!store.fixed[game].back.includes(x))store.fixed[game].back.push(x);});saveStore();analysis=null;renderTickets();toast('这注号码已加入固号优先列表');});
}'''
s2, n = re.subn(pattern, replacement, s, count=1)
if n != 1: raise SystemExit("could not locate renderTickets function")
p.write_text(s2, encoding="utf-8")
print("patched", p)
