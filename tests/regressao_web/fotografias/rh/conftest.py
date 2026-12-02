"""Gerado pelo WebTestAI — configuração dos testes Playwright (pytest)."""
import os
from pathlib import Path
from urllib.parse import urlparse

import pytest
from playwright.sync_api import sync_playwright, expect

BROWSER = os.getenv("BROWSER", "chromium")
HEADLESS = os.getenv("HEADLESS", "true").lower() == "true"
SLOWMO = int(os.getenv("SLOWMO", "0") or 0)   # pausa em ms entre ações (para acompanhar no navegador)
BLOQUEAR_ANUNCIOS = True
AD_HOSTS = ['googlesyndication.com', 'doubleclick.net', 'googleadservices.com', 'adservice.google.com', 'googletagservices.com', 'fundingchoicesmessages.google.com', 'google-analytics.com', 'amazon-adsystem.com', 'adnxs.com', 'taboola.com', 'outbrain.com', 'criteo.com', 'criteo.net', 'pubmatic.com', 'rubiconproject.com', 'media.net', 'moatads.com']
SHOTS = Path(__file__).parent / "screenshots"

expect.set_options(timeout=10_000)


def _block_ads(route):
    host = urlparse(route.request.url).hostname or ""
    if any(host == h or host.endswith("." + h) for h in AD_HOSTS):
        return route.abort()
    return route.continue_()


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    outcome = yield
    rep = outcome.get_result()
    setattr(item, "rep_" + rep.when, rep)


@pytest.fixture
def page(request):
    with sync_playwright() as p:
        browser = getattr(p, BROWSER).launch(headless=HEADLESS, slow_mo=SLOWMO)
        context = browser.new_context(viewport={"width": 1366, "height": 768})
        if BLOQUEAR_ANUNCIOS:
            context.route("**/*", _block_ads)
        pg = context.new_page()
        pg.set_default_timeout(10_000)
        pg.goto(request.module.URL, wait_until="load")
        yield pg
        rep = getattr(request.node, "rep_call", None)
        if rep is not None and rep.failed:          # print da tela quando o teste falha
            SHOTS.mkdir(exist_ok=True)
            pg.screenshot(path=str(SHOTS / f"{request.node.name}.png"))
        browser.close()
