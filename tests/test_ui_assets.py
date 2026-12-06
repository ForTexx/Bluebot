"""Chromium component test using real CSS/JS and a mock speech engine, not PHP."""
from pathlib import Path
from playwright.sync_api import sync_playwright
root=Path(__file__).resolve().parents[1]
fixture='''<!doctype html><html lang="cs"><meta name="viewport" content="width=device-width, initial-scale=1"><header class="bar"><a class="brand">myBlueBot.</a><nav>CS SK EN PL DE UA</nav></header><main><article><h1>Vznik Země</h1><div class="voice" hidden data-unavailable="Hlas nedostupný"><button id="read">Přečíst článek</button><button id="pause">Pozastavit</button><button id="resume">Pokračovat</button><button id="stop">Ukončit</button><label>Rychlost <select id="speed"><option>1</option><option>1.2</option></select></label><p id="voice-status" role="status"></p></div><div id="body"><p>Země se postupně vytvořila z materiálu kolem Slunce.</p></div></article></main></html>'''
with sync_playwright() as p:
    browser=p.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox'])
    for w,h in [(390,844),(820,1180),(1440,900)]:
        page=browser.new_page(viewport={'width':w,'height':h});page.set_content(fixture);page.add_style_tag(path=root/'public/assets/style.css')
        page.evaluate('''() => {window.events=[];window.speechSynthesis.getVoices=()=>[{lang:'cs-CZ',name:'Zuzana'},{lang:'en-US',name:'Other'}];window.SpeechSynthesisUtterance=function(text){this.text=text};for(const k of ['cancel','pause','resume'])window.speechSynthesis[k]=()=>events.push(k);window.speechSynthesis.speak=u=>events.push([u.lang,u.rate,u.text]);}''')
        page.add_script_tag(path=root/'public/assets/voice.js')
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        page.locator('#speed').select_option('1.2');page.locator('#read').click();page.locator('#pause').click();page.locator('#resume').click();page.locator('#stop').click()
        assert page.evaluate('events')==['cancel',['cs-CZ',1.2,'Vznik Země. Země se postupně vytvořila z materiálu kolem Slunce.'],'pause','resume','cancel']
        page.evaluate('speechSynthesis.getVoices=()=>[]');page.locator('#read').click();assert page.locator('#voice-status').inner_text()=='Hlas nedostupný';page.close()
    browser.close()
print('PASS: Chromium CSS at 390/820/1440 px, voice controls and unavailable voice handling (mock audio, isolated fixture).')
