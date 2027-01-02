"""Exercise the generated viewer and its actual downloads in Firefox or WebKit."""
import argparse
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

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


def check_fonts(tab, base):
    tab.goto(base + "ru/splan-v-dxf/#inspect")
    tab.locator("#font-example").click()
    result = tab.locator("#dxf-content")
    expect(result).to_contain_text("arialbd.ttf → arial.ttf")
    expect(result).to_have_attribute("data-changes", "0")
    check_width(tab, "#dxf-content")
    tab.locator("#letters").click()
    expect(result).to_contain_text("U+041A → U+004B")
    expect(result).not_to_contain_text("arialbd.ttf")
    check_width(tab, "html")

    # Test the worker's actual Windows decoder, not a Unicode string fixture.
    def sample(name, version, codec):
        data = "\n".join(map(str, [
            0,"SECTION",2,"HEADER",9,"$ACADVER",1,version,9,"$DWGCODEPAGE",3,"ANSI_1251",
            9,"$INSUNITS",70,4,0,"ENDSEC",0,"SECTION",2,"ENTITIES",
            0,"TEXT",10,5,20,2,40,2.5,1,"Ключ",0,"ENDSEC",0,"EOF",""]))
        return {"name":name, "mimeType":"image/vnd.dxf", "buffer":data.encode(codec)}

    tab.set_input_files("#dxf-input", sample("old.dxf","AC1018","cp1251"))
    expect(tab.locator("#dxf-reading")).to_contain_text("Ключ")
    tab.set_input_files("#second-dxf", sample("new.dxf","AC1024","utf-8"))
    expect(tab.locator("#dxf-status")).to_have_text("old.dxf → new.dxf")
    expect(result).to_contain_text("Сопоставлено 1")
    expect(result).to_have_attribute("data-changes", "0")
    check_width(tab, "#dxf-reading")
    check_width(tab, "html")

    # Test both directions of an insertion-unit change at phone width.
    raw = (Path("build/pages") / "demo.dxf").read_bytes()
    marker = b"$INSUNITS\r\n 70\r\n4\r\n"
    assert raw.count(marker) == 1
    alt = raw.replace(marker, marker.replace(b"4", b"1"))
    for first, second, op in [(raw,alt,"×"),(alt,raw,"÷")]:
        tab.set_input_files("#dxf-input", {"name":"a.dxf","mimeType":"image/vnd.dxf","buffer":first})
        expect(tab.locator("#dxf-status")).to_have_text("a.dxf")
        tab.set_input_files("#second-dxf", {"name":"b.dxf","mimeType":"image/vnd.dxf","buffer":second})
        expect(tab.locator("#dxf-status")).to_have_text("a.dxf → b.dxf")
        scale = result.locator(".dxf-scale")
        expect(scale).to_have_attribute("data-scale","header")
        expect(scale).to_contain_text(op + " 25,4")
        check_width(tab, ".dxf-scale")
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
            check_fonts(tab, base)
            assert not errors, errors
            print(f"PASS  {args.engine} {browser.version}, 320 px, A4, Cyrillic search, DXF sheets 3,1, styles and MTEXT")
        finally:
            browser.close()


if __name__ == "__main__":
    main()
