from pathlib import Path
from playwright.sync_api import sync_playwright
with sync_playwright() as runtime:
 browser=runtime.chromium.launch(args=['--no-sandbox'])
 page=browser.new_page(viewport={'width':393,'height':851},is_mobile=True)
 errors=[]
 page.on('pageerror',lambda e:errors.append(str(e)))
 page.on('dialog',lambda d:d.accept())
 page.set_default_timeout(15000)
 page.goto((Path(__file__).resolve().parents[1]/'app/src/main/assets/index.html').as_uri())
 click=page.click
 assert page.locator('body').evaluate("el => el.classList.contains('theme-dark')")
 assert page.locator('#themeToggle').is_visible()
 click('#themeToggle')
 assert page.locator('body').evaluate("el => el.classList.contains('theme-light')")
 click('#themeToggle')
 assert page.locator('body').evaluate("el => el.classList.contains('theme-dark')")
 for game,issue,total in [('dlt','26124','21,425,712'),('ssq','2026124','17,721,088')]:
  click('[data-game='+game+']')
  click('[data-view=pick]')
  page.fill('#targetIssue',issue)
  page.fill('#pickCount','7')
  page.fill('#budgetCap','10')
  click('#generateBtn')
  assert '超过预算' in page.inner_text('#pickStatus')
  page.fill('#budgetCap','14')
  click('#generateBtn')
  assert '7 注' in page.inner_text('#pickStatus'),page.inner_text('#pickStatus')
  click('#lockBtn')
  click('[data-view=records]')
  assert '待确认购买' in page.inner_text('#ledger')
  click('#ledger summary')
  click('[data-skip]')
  assert '未购买' in page.inner_text('#ledger')
  click('#ledger summary')
  original=page.input_value('#actualLines0')
  line=original.splitlines()[0]
  page.fill('#actualLines0',line+'\n'+line)
  click('[data-buy]')
  assert '已购买 1 注' in page.inner_text('#ledger'),errors
  assert '1 / '+total in page.inner_text('#actualOdds'),page.inner_text('#actualOdds')
  page.reload()
  click('[data-game='+game+']')
  click('[data-view=records]')
  assert '已购买 1 注' in page.inner_text('#ledger')
  click('#ledger summary')
  assert original in page.inner_text('#ledger')
  click("[data-view=research]")
  click("#computeOdds")
  page.wait_for_function("document.getElementById('unionOdds').innerText.includes('精确枚举')")
  assert "去重后 7 注" in page.inner_text("#unionOdds")
  click("[data-view=numbers]")
  page.fill("#fixedLimit","8")
  click("#saveCycle")
  page.reload()
  click("[data-game="+game+"]")
  click("[data-view=numbers]")
  assert page.input_value("#fixedLimit")=="8"
  # Real mobile-browser save flow: ordinary spaces, blank lines, and optional plus separators.
  click('[data-view=records]')
  if game=='ssq':
   purchase_text='1. 02 06 14 16 23 25 + 04\n\n2. 05,07,09,18,19,30,15\n\n3. 01 17 20 21 30 32 + 03'
  else:
   purchase_text='1. 01 08 13 22 31 + 03 09\n\n2. 02,09,11,17,22,06,12\n\n3. 03 10 15 20 25 04 08'
  page.fill('#ticketInput',purchase_text)
  click('#saveTickets')
  assert '已保存 3 注' in page.inner_text('#ticketStatus'),page.inner_text('#ticketStatus')
  print(game,'ticket entry/save PASS',flush=True)
  print(game,'PASS',flush=True)
 # Synthetic network responses. No external draws or purchases.
 page.evaluate("""() => {
    window.roundNo=0;
    Date.now=()=>Date.parse(roundNo?'2026-12-23T22:00:00+08:00':'2026-12-21T12:00:00+08:00');
    window.fetch=async url=>{
      const g=url.includes('name=ssq')?'ssq':'dlt';
      const draws=demoRows(g).slice(0,55);
      if(roundNo)draws.unshift({...draws[0],issue:g==='ssq'?'2026148':'26148',date:'2026-12-23'});
      return {ok:true,json:async()=>g==='ssq'?{result:draws.map(t=>({code:t.issue,date:t.date,red:t.a.join(','),blue:t.b.join(',')}))}:{value:{list:draws.map(t=>({lotteryDrawNum:t.issue,lotteryDrawTime:t.date,lotteryDrawResult:t.a.concat(t.b).join(' ')}))}}}
    }
 }""")
 click('[data-view=home]')
 for game in ['dlt','ssq']:
  page.evaluate('roundNo=0')
  click('[data-game='+game+']')
  click('#studyStart')
  page.wait_for_function("document.getElementById('studyBoard').innerText.includes('等待 1 期')")
  click('#studyStart')
  page.evaluate('roundNo=1')
  click('#syncBtn')
  page.wait_for_function("document.getElementById('studyBoard').innerText.includes('有效 1 期')")
  assert '有效 1 期' in page.inner_text('#studyBoard')
  print(game,'forward UI PASS',flush=True)
 assert not errors,errors
 browser.close()
