"""Exercise the generated viewer and its actual downloads in Firefox or WebKit."""
import argparse
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

from text_roundtrip import check_languages
from xlsx import check_archive, serve


def check_width(tab, selector):
    # The drawing itself may scroll when zoomed. The controls must still fit.
    element = tab.locator(selector)
    expect(element).to_be_visible()
    content, available = element.evaluate("el => [el.scrollWidth, el.clientWidth]")
    assert 0 < content <= available + 1, (selector, content, available)


def check_viewer(tab, base):
    tab.goto(base + "ru/otkryt-spl8/#a4")
    expect(tab.locator("#drawing[open] #drawing-file")).to_have_text("indicator.spl8")
    expect(tab.locator("#dimensions")).to_contain_text("210 × 297")
    tab.fill("#find-label", "светодиод красный")
    expect(tab.locator("#match")).to_have_text("1 / 1")
    tab.locator("#drawing-image").evaluate("img => img.decode()")
    check_width(tab, "#drawing")
    tab.click("#close")
    check_width(tab, "html")

    # Exercise the link used in the three-sheet guide, including a fresh page load.
    tab.goto(base + "spl8-viewer/#sheets")
    expect(tab.locator("#drawing[open] #drawing-file")).to_have_text("variants.spl8")
    tab.fill("#find-label", "680")
    expect(tab.locator("#sheet")).to_have_value("2")
    tab.fill("#find-label", "R1")
    expect(tab.locator("#match")).to_have_text("1 / 3")
    check_width(tab, "#drawing")
    tab.click("#pick-sheets")
    check_width(tab, "#sheet-selector")
    tab.click("#pick-none")
    expect(tab.locator("#pick-apply")).to_be_disabled()
    for index in (2, 0):
        tab.locator("#pick-list label").nth(index).click()
    tab.click("#pick-apply")
    expect(tab.locator("#print-range")).to_have_value("3,1")
    # Shared with the Chromium suite. Verify ZIP integrity, order, ratings and geometry.
    check_archive(tab)
    check_width(tab, "#drawing")
    tab.click("#close")
    check_width(tab, "html")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("engine", choices=("firefox", "webkit"))
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1] / "build/pages"
    expect.set_options(timeout=25000)
    with serve(root.resolve(strict=True)) as base, sync_playwright() as pw:
        browser = getattr(pw, args.engine).launch()
        try:
            tab = browser.new_page(viewport={"width": 320, "height": 820}, accept_downloads=True)
            errors = []
            tab.on("pageerror", lambda error: errors.append(str(error)))
            check_viewer(tab, base)
            check_languages(tab, base)
            assert not errors, errors
            print(f"PASS  {args.engine} {browser.version}, 320 px, A4, Cyrillic search and DXF sheets 3,1")
        finally:
            browser.close()


if __name__ == "__main__":
    main()
