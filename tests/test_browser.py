import os,time
from playwright.sync_api import sync_playwright
url=os.environ.get('MYBLUEBOT_TEST_URL','http://127.0.0.1:8081')
with sync_playwright() as p:
 b=p.chromium.launch()
 for width,height in [(390,844),(820,1180),(1440,900)]:
  page=b.new_page(viewport={'width':width,'height':height});errors=[];page.on('pageerror',lambda e: errors.append(str(e)))
  for attempt in range(10):
   try: response=page.goto(url+'/cs/');break
   except Exception: time.sleep(1)
  assert response.status==200
  assert page.locator('h1').is_visible()
  assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
  if page.locator('#privacy-panel').is_visible(): page.locator('#privacy-ok').click()
  page.locator('input[name=q]').fill('vznik zeme');page.locator('form button').click();page.locator('.timeline .event').filter(has_text='Vznik Země').click()
  assert page.locator('h1').inner_text()=='Vznik Země'
  page.locator('header a[hreflang=uk]').click();assert page.locator('html').get_attribute('lang')=='uk';assert page.locator('h1').inner_text()=='Утворення Землі'
  assert page.locator('#read').is_visible();assert not errors,errors
  page.close()
 b.close()
print('PASS: Chromium responsive layout, search, article, translation, speech controls; not audio quality')
