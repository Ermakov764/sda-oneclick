"""Visual and behavioral checks against a local, self-contained HTML file."""
import argparse,json,math
from pathlib import Path
from playwright.sync_api import sync_playwright

def run(root):
 out=root/'offline_results/revised/verification';out.mkdir(parents=True,exist_ok=True);errors=[];requests=[]
 with sync_playwright() as pw:
  cached=sorted((Path.home()/'.cache/ms-playwright').glob('chromium_headless_shell-*/chrome-headless-shell-linux64/chrome-headless-shell'))
  options={'executable_path':str(cached[-1])} if cached else {}
  browser=pw.chromium.launch(headless=True,**options)
  ctx=browser.new_context(viewport={'width':1440,'height':1000},offline=True)
  ctx.route('http://**',lambda route:route.abort());ctx.route('https://**',lambda route:route.abort());page=ctx.new_page();page.on('pageerror',lambda e:errors.append(str(e)));page.on('request',lambda r:requests.append(r.url) if r.url.startswith(('http:','https:')) else None)
  page.goto((root/'demo.html').as_uri());page.wait_for_timeout(800)
  assert page.locator('#archive iframe').count()==1
  frame=page.frames[1];assert frame.locator('article').count()>0
  # Exercise the original real-case viewer and all four sections.
  for tab in range(4):
   frame.locator(f'button[data-k="tab"][data-id="{tab}"]').click()
  frame.locator('button[data-k="tab"][data-id="0"]').click()
  for family in range(2):
   frame.locator(f'button[data-k="f"][data-id="{family}"]').click()
   for stimulus in range(3):frame.locator(f'button[data-k="s"][data-id="{stimulus}"]').click()
  page.screenshot(path=str(out/'demo_archive_desktop.png'),full_page=False)
  page.locator('#tab-synthetic').click();n=page.locator('#example option').count();assert n>=12
  checked=page.evaluate('''() => D.examples.map(x=>({id:x.message.example_id,live:compute(x.message.message_text,x),saved:x.predictions}))''')
  for x in checked:
   for method,score in x['live']['scores'].items():assert math.isclose(score,x['saved'][method]['score'],abs_tol=1e-12),(x['id'],method,score,x['saved'][method])
  page.locator('#example').select_option(index=2);page.locator('#check').click();assert 'Локальная проверка правил' in page.locator('#live').inner_text()
  page.locator('#message').fill('A | annual_cost = 12');page.locator('#check').click();assert 'PARSE_ERROR' in page.locator('#live').inner_text()
  page.locator('#example').select_option(index=0);page.screenshot(path=str(out/'demo_synthetic_desktop.png'),full_page=False)
  for id in ['results','figures','verification']:page.locator('#tab-'+id).click()
  page.locator('#tab-results').click();page.locator('#errors').select_option(index=0);assert page.locator('#errorview').inner_text()
  page.screenshot(path=str(out/'demo_results_desktop.png'),full_page=False)
  page.set_viewport_size({'width':390,'height':844});page.locator('#tab-synthetic').click();page.screenshot(path=str(out/'demo_synthetic_mobile.png'),full_page=True)
  overflow=page.evaluate('document.documentElement.scrollWidth > innerWidth+2');assert not overflow,'Mobile horizontal overflow'
  assert not errors,errors;assert not requests,requests
  browser.close()
 result={'status':'PASS','external_requests':requests,'javascript_errors':errors,'examples_matched_python':len(checked),'real_case_switches':6,'screenshots':4,'offline':True,'desktop':[1440,1000],'mobile':[390,844]}
 (out/'browser_check.json').write_text(json.dumps(result,ensure_ascii=False,indent=2));print(result)
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('root',type=Path);args=p.parse_args();run(args.root.resolve())
