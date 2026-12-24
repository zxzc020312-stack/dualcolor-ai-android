from pathlib import Path
from playwright.sync_api import sync_playwright
with sync_playwright() as runtime:
 browser=runtime.chromium.launch(args=['--no-sandbox'])
 page=browser.new_page(viewport={'width':393,'height':851},is_mobile=True)
 errors=[]
 page.on('pageerror',lambda e:errors.append(str(e)))
 page.on('dialog',lambda d:d.accept())
 page.set_default_timeout(4000)
 page.goto((Path(__file__).resolve().parents[1]/'app/src/main/assets/index.html').as_uri())
 click=page.click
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
  print(game,'PASS',flush=True)
 assert not errors,errors
 browser.close()
