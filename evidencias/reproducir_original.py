import json
from pathlib import Path
from playwright.sync_api import sync_playwright
root = Path.cwd() / 'evidencias'
with sync_playwright() as p:
    browser=p.chromium.launch(executable_path='/home/venus/.cache/ms-playwright/chromium_headless_shell-1255/chrome-headless-shell-linux64/chrome-headless-shell', headless=True)
    page=browser.new_page(viewport={'width':1280,'height':1000})
    page.goto('http://127.0.0.1:8000')
    page.wait_for_function("document.querySelector('#status').textContent.startsWith('Actualizado')")
    initial=page.locator('#closing').inner_text()
    page.select_option('#delay','1200')
    with page.expect_request(lambda r: '1200' in (r.post_data or '')):
        page.click('#refresh')
    page.fill('#from-date','2026-11-04')
    page.select_option('#delay','0')
    with page.expect_response(lambda r: '2026-11-04' in (r.request.post_data or '')):
        page.click('#refresh')
    page.wait_for_timeout(1600)
    final=page.locator('#period-label').inner_text()
    assert final=='2026-11-01 — 2026-11-07',final
    page.screenshot(path=str(root/'dashboard-carrera-inicial.png'),full_page=True)
    (root/'navegador-inicial.json').write_text(json.dumps({'saldo_inicial_defectuoso':initial,'periodo_solicitado':'2026-11-04 — 2026-11-07','periodo_obsoleto_visible':final},ensure_ascii=False,indent=2))
    browser.close()
