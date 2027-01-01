"""Verify public links, example selection, clipboard and native sharing on Pages."""
import functools
import http.server
import os
from pathlib import Path
import sys
import threading

from playwright.sync_api import expect, sync_playwright

BASE = "https://oopssec.github.io/splan2dxf/"


class Handler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def verify(tab, base, route, width):
    # Replace only browser sharing APIs. No calls to external apps or the OS clipboard.
    tab.add_init_script("""(() => {
      Object.defineProperty(navigator, 'share', {value: async data => { window.sent = data }});
      Object.defineProperty(navigator, 'clipboard', {value: {writeText: async value => {
        if (window.refuse) throw Error('blocked');
        window.copied = value;
      }}});
    })()""")
    tab.goto(base + route + "?local=private.spl8#compare")
    # This first view includes compilation of the WebAssembly converter.
    expect(tab.locator("#drawing.comparing[open]")).to_be_visible(timeout=25000)
    expect(tab.locator("#diff-text")).to_contain_text("330 Ω")
    expect(tab.locator("#diff-text")).to_contain_text("470 Ω")
    tab.select_option("#diff-b", index=2)
    expect(tab.locator("#diff-text")).to_contain_text("680 Ω")
    tab.click("#share-example")
    panel = tab.locator("#public-links")
    expect(panel).to_be_visible()
    assert panel.evaluate("d => d.scrollWidth <= d.clientWidth + 1")
    destination = BASE + route + "#compare"
    expect(tab.locator("#share-url")).to_have_value(destination)
    tab.click("#share")
    tab.wait_for_function("() => window.copied")
    assert tab.evaluate("window.copied") == destination
    tab.click("#share-native")
    expect(panel).not_to_be_visible()
    assert tab.evaluate("window.sent") == {"title": "splan2dxf", "url": destination}
    tab.click("#close")
    assert tab.locator(".languages a").evaluate_all("a => a.every(x=>x.hash === '#compare' && !x.search)")
    tab.click("#share-open")
    tab.evaluate("window.refuse = true")
    tab.select_option("#share-target", index=5)
    tab.click("#share")
    expect(tab.locator("#share-status")).not_to_be_empty()
    assert tab.locator("#share-url").input_value().endswith("/#search")
    tab.keyboard.press("Escape")
    expect(panel).not_to_be_visible()
    # A local file must not carry the earlier sample through to a new link.
    tab.set_input_files("#file", {"name": "личная.spl8", "mimeType": "application/octet-stream",
                                  "buffer": Path("examples/variants.spl8").read_bytes()})
    tab.wait_for_selector("#drawing[open]")
    expect(tab.locator("#share-example")).to_be_hidden()
    tab.click("#close")
    tab.click("#share-open")
    expect(tab.locator("#share-url")).to_have_value(BASE + route)
    if width < 600:
        tab.click("#share-close")
        tab.click("#demo")
        expect(tab.locator("#drawing.comparing[open]")).to_be_visible()
    print("PASS", route, width, "px, comparison, share targets, manual copying and local files")


def main():
    root = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("build/pages")
    handler = functools.partial(Handler, directory=root)
    with http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler) as server, sync_playwright() as pw:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM"))
        try:
            base = f"http://127.0.0.1:{server.server_port}/"
            for route, paper, width in [("ru/sravnit-shemy-splan/", "ru/splan-v-pdf/", 375),
                                        ("de/splan-vergleichen/", "de/splan-als-pdf/", 320),
                                        ("compare-splan/", "splan-to-pdf/", 1366)]:
                tab = browser.new_page(viewport={"width": width, "height": 812}, has_touch=width < 600)
                tab.set_default_timeout(12000)
                issues = []
                tab.on("pageerror", lambda err: issues.append(str(err)))
                tab.on("request", lambda r: issues.append(r.url) if r.method != "GET" or
                       not r.url.startswith((base, "blob:", "data:")) else None)
                verify(tab, base, route, width)
                for source in (route, paper):
                    tab.goto(base + source)
                    link = tab.locator('article a[href$="/#sheets"]')
                    expect(link).to_be_visible()
                    assert link.evaluate("a => [...a.getClientRects()].every(r => r.left >= 0 && r.right <= innerWidth)")
                    link.click()
                    expect(tab.locator("#drawing[open]")).to_be_visible(timeout=25000)
                    expect(tab.locator("#sheet option")).to_have_count(3)
                tab.close()
                assert not issues, issues
            tab = browser.new_page()
            for path, fragment in [("ru/splan-v-dxf/", "#inspect"), ("splan-to-pdf/", "#search"),
                                   ("ru/splan-v-kompas/", "#steps"), ("splan-to-kompas/", "#formats"),
                                   ("de/splan-in-kompas/", "#a4"), ("splan-to-kompas/", "#steps?file=test"),
                                   ("de/", "#unrecognised"), ("ru/otkryt-spl8/", "#sheets"), ("spl8-viewer/", "#a4")]:
                tab.goto(base + path + "?file=test" + fragment)
                tab.wait_for_selector("#share-open")
                if fragment in ("#sheets", "#a4"):
                    tab.wait_for_selector("#drawing[open]")
                    tab.click("#close")
                tab.click("#share-open")
                safe = "" if fragment in ("#unrecognised", "#steps?file=test") else fragment
                expect(tab.locator("#share-url")).to_have_value(BASE + path + safe)
                assert tab.locator(".languages a").evaluate_all("a => a.map(x => x.search + x.hash)") == [safe] * 3
            print("PASS  Support links, language changes and unknown URL fragments")
        finally:
            browser.close()
            server.shutdown()


if __name__ == "__main__":
    main()
