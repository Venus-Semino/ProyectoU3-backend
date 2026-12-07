"""Ejecutar desde la raíz contra un servidor recién iniciado en el puerto 8000."""
import json
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path.cwd() / "evidencias"
EXECUTABLE = Path("/home/venus/.cache/ms-playwright/chromium_headless_shell-1255/chrome-headless-shell-linux64/chrome-headless-shell")


def snapshot(page):
    return page.evaluate("""() => Object.fromEntries(
      ['period-label','opening','income','expense','closing','chart','points','status'].map(
        id => [id, document.getElementById(id).innerHTML]))""")


with sync_playwright() as p:
    options = {"executable_path": str(EXECUTABLE)} if EXECUTABLE.exists() else {}
    browser = p.chromium.launch(headless=True, **options)
    context = browser.new_context(viewport={"width":1280,"height":1000},
        record_video_dir=str(ROOT/"videos"), record_video_size={"width":1280,"height":1000})
    page = context.new_page()
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.goto("http://127.0.0.1:8000")
    page.wait_for_function("document.querySelector('#status').textContent.startsWith('Actualizado')")
    assert page.locator("#points tr").count() == 7
    assert page.locator("#opening").inner_text() == "$1,200.00"
    assert page.locator("#closing").inner_text() == "$1,450.00"
    page.screenshot(path=str(ROOT/"dashboard-final.png"), full_page=True)
    report = {"banco": snapshot(page)}

    # Respuesta exitosa antigua y error real antiguo; ambos deben ignorarse.
    for start, label in [("2026-11-01", "respuesta_antigua"), ("2026-11-08", "error_antiguo")]:
        page.fill("#from-date", start)
        page.select_option("#delay", "1200")
        with page.expect_request(lambda r: "1200" in (r.post_data or "")):
            page.click("#refresh")
        page.fill("#from-date", "2026-11-04")
        page.select_option("#delay", "0")
        with page.expect_response(lambda r: '"delayMs":0' in (r.request.post_data or "")):
            page.click("#refresh")
        page.wait_for_function("document.querySelector('#status').textContent === 'Actualizado: Banco.'")
        recent = snapshot(page)
        assert page.locator("#period-label").inner_text() == "2026-11-04 — 2026-11-07"
        assert page.locator("#points tr").count() == 4
        assert page.locator("#opening").inner_text() == "$1,400.00"
        page.wait_for_timeout(1600)
        assert snapshot(page) == recent
        report[label + "_ignorado"] = snapshot(page)
    page.screenshot(path=str(ROOT/"respuestas-fuera-de-orden.png"), full_page=True)

    page.select_option("#delay", "1200")
    with page.expect_request(lambda r: "1200" in (r.post_data or "")):
        page.click("#refresh")
    page.select_option("#delay", "0")
    page.select_option("#token", "admin-empresa-b")
    page.wait_for_function("document.querySelector('#status').textContent === 'Actualizado: Cuenta privada B.'")
    recent = snapshot(page)
    page.wait_for_timeout(1600)
    assert snapshot(page) == recent
    report["cambio_sesion"] = snapshot(page)

    page.select_option("#token", "sin-lectura-empresa-a")
    page.wait_for_function("document.querySelector('#status').textContent === 'Permiso insuficiente'")
    assert page.locator("#points tr").count() == 0
    page.screenshot(path=str(ROOT/"sin-permisos.png"), full_page=True)
    report["sin_permisos"] = snapshot(page)

    page.select_option("#token", "admin-empresa-a")
    page.wait_for_function("document.querySelector('#status').textContent === 'Actualizado: Banco.'")
    page.click("#duplicate-test")
    page.wait_for_function("document.querySelector('#mutation-result').textContent.includes('sameId')")
    duplicate = json.loads(page.locator("#mutation-result").inner_text())
    assert duplicate["sameId"] is True
    report["doble_envio"] = duplicate
    page.wait_for_function("document.querySelector('#closing').textContent === '$1,460.00'")
    page.screenshot(path=str(ROOT/"doble-envio.png"), full_page=True)
    assert errors == [], errors
    report["errores_javascript"] = errors
    video = page.video
    context.close()
    video.save_as(str(ROOT/"demostracion.webm"))
    video.delete()
    browser.close()
    (ROOT/"navegador-final.json").write_text(json.dumps(report, ensure_ascii=False, indent=2))
    print("Dashboard, carrera, error antiguo, cambio de sesión, permisos y doble envío correctos.")
